import { useCallback, useSyncExternalStore } from 'react'
import { ApiError, apiRequest } from './client'
import {
  DEFECT_THRESHOLD_CODES,
  type DefectThresholds,
} from './defectThresholdValues'

export * from './defectThresholdValues'

const PATH = '/api/settings/defect-thresholds/processes'
type ProcessThresholds = Readonly<Partial<Record<number, DefectThresholds>>>
type Change = {
  process_ids: number[]
  thresholds: Partial<DefectThresholds>
}
type Snapshot = {
  thresholds: ProcessThresholds | null
  status: 'idle' | 'loading' | 'ready' | 'error'
  error: string | null
}
const EMPTY: Snapshot = { thresholds: null, status: 'idle', error: null }
type Entry = {
  snapshot: Snapshot
  listeners: Set<() => void>
  pending?: {
    write: boolean
    controller: AbortController
    result: Promise<ProcessThresholds>
  }
}
const entries = new Map<number, Entry>()

function validRatio(value: unknown): value is number {
  return typeof value === 'number' && value >= 0 && value <= 1
}

function invalidResponse() {
  return new ApiError(
    502,
    '서버에서 받은 공정별 임계값을 확인할 수 없습니다. 다시 조회해 주세요.',
  )
}

function readProcesses(
  data: unknown,
  previous: ProcessThresholds | null,
): ProcessThresholds {
  const rows = (data as { processes?: unknown } | null)?.processes
  if (!Array.isArray(rows)) throw invalidResponse()
  const next: Record<number, DefectThresholds> = {}
  for (const row of rows) {
    const id = row?.process_id
    const values = row?.thresholds
    if (
      !Number.isSafeInteger(id) ||
      id < 1 ||
      next[id] ||
      !DEFECT_THRESHOLD_CODES.every((code) => validRatio(values?.[code]))
    )
      throw invalidResponse()
    const old = previous?.[id]
    next[id] =
      old && DEFECT_THRESHOLD_CODES.every((code) => old[code] === values[code])
        ? old
        : (Object.freeze(
            Object.fromEntries(
              DEFECT_THRESHOLD_CODES.map((code) => [code, values[code]]),
            ),
          ) as DefectThresholds)
  }
  return previous &&
    Object.keys(previous).length === rows.length &&
    Object.keys(next).every((id) => previous[Number(id)] === next[Number(id)])
    ? previous
    : Object.freeze(next)
}

function publish(entry: Entry, next: Snapshot) {
  entry.snapshot = next
  entry.listeners.forEach((listener) => listener())
}

function request(entry: Entry, change?: Change): Promise<ProcessThresholds> {
  if (entry.pending) {
    if (!change) return entry.pending.result
    if (entry.pending.write)
      return Promise.reject(
        new ApiError(409, '앞선 임계값 변경을 처리하고 있습니다.'),
      )
    entry.pending.controller.abort()
  }
  const controller = new AbortController()
  const result = apiRequest<unknown>(PATH, {
    method: change ? 'PATCH' : 'GET',
    body: change ? JSON.stringify(change) : undefined,
    signal: controller.signal,
  })
    .then((response) => {
      controller.signal.throwIfAborted()
      const previous = entry.snapshot.thresholds
      const thresholds = readProcesses(response, previous)
      if (
        change &&
        (Object.keys(previous ?? {}).some((id) => !thresholds[Number(id)]) ||
          change.process_ids.some((id) =>
            Object.entries(change.thresholds).some(
              ([code, expected]) =>
                thresholds[id]?.[code as keyof DefectThresholds] !== expected,
            ),
          ))
      )
        throw invalidResponse()
      publish(entry, { thresholds, status: 'ready', error: null })
      // 처음 읽을 때와 값이 같은 포커스 조회는 과거 판정을 다시 가져올 필요가 없다.
      if (change || (previous && previous !== thresholds)) {
        const ids = new Set(change?.process_ids)
        if (previous)
          for (const id of [
            ...Object.keys(previous),
            ...Object.keys(thresholds),
          ].map(Number))
            if (previous[id] !== thresholds[id]) ids.add(id)
        window.dispatchEvent(
          new CustomEvent('wd:defect-thresholds-applied', { detail: [...ids] }),
        )
      }
      return thresholds
    })
    .catch((cause: unknown) => {
      if (controller.signal.aborted) throw cause
      let error =
        cause instanceof Error
          ? cause
          : new Error('결함별 임계값 요청에 실패했습니다.')
      if (error instanceof ApiError) {
        if ([404, 405].includes(error.status))
          error = new ApiError(
            error.status,
            '서버에서 공정별 임계값 설정을 아직 지원하지 않습니다.',
          )
        else if (change && error.status === 0)
          error = new ApiError(
            0,
            '서버 응답을 받지 못했습니다. 다시 조회해 적용 여부를 확인해 주세요.',
          )
      }
      publish(entry, {
        ...entry.snapshot,
        status: 'error',
        error: error.message,
      })
      throw error
    })
    .finally(() => {
      if (entry.pending?.controller === controller) entry.pending = undefined
    })
  entry.pending = { write: !!change, controller, result }
  publish(entry, { ...entry.snapshot, status: 'loading', error: null })
  return result
}

async function read(entry: Entry) {
  // 오류는 구독 상태에 전달하므로 마운트·포커스 이벤트에서 예외가 새지 않게 한다.
  await request(entry).catch(() => {})
}

function subscribe(userId: number | null, listener: () => void) {
  if (userId === null) return () => {}
  let entry = entries.get(userId)
  if (!entry) {
    entry = { snapshot: EMPTY, listeners: new Set() }
    entries.set(userId, entry)
  }
  const current = entry
  current.listeners.add(listener)
  if (current.snapshot.status === 'idle') void read(current)
  const onFocus = () => {
    if (current.snapshot.status === 'ready') void read(current)
  }
  window.addEventListener('focus', onFocus)
  return () => {
    current.listeners.delete(listener)
    window.removeEventListener('focus', onFocus)
    // 같은 커밋에서 다른 화면이 이어서 구독하거나 StrictMode가 재구독하면 요청을 유지한다.
    queueMicrotask(() => {
      if (current.listeners.size || entries.get(userId) !== current) return
      current.pending?.controller.abort()
      entries.delete(userId)
    })
  }
}

/** 인증된 화면끼리 설정을 공유하고 마지막 구독이 해제되면 계정 캐시를 폐기한다. */
export function useDefectThresholds(userId: number | null) {
  const listen = useCallback(
    (fn: () => void) => subscribe(userId, fn),
    [userId],
  )
  const snapshot = useSyncExternalStore(
    listen,
    () => (userId === null ? EMPTY : (entries.get(userId)?.snapshot ?? EMPTY)),
    () => EMPTY,
  )
  const reload = useCallback(async () => {
    const entry = userId === null ? undefined : entries.get(userId)
    if (entry) await read(entry)
  }, [userId])
  return { ...snapshot, reload }
}

/** 서버에서 적용을 확인한 값만 공유한다. 쓰기 권한은 로그인 쿠키로 서버가 검증한다. */
export async function saveDefectThresholds(
  userId: number,
  ids: number[],
  values: Partial<DefectThresholds>,
): Promise<ProcessThresholds> {
  const entry = entries.get(userId)
  if (!entry?.listeners.size)
    throw new ApiError(401, '로그인 상태를 확인해 주세요.')
  if (entry.pending?.write)
    throw new ApiError(409, '앞선 임계값 변경을 처리하고 있습니다.')
  const current = entry.snapshot.thresholds
  if (
    !current ||
    entry.snapshot.status === 'error' ||
    !ids.length ||
    ids.some((id) => !Number.isSafeInteger(id) || !current[id])
  )
    throw new ApiError(409, '대상 공정의 임계값을 다시 조회해 주세요.')
  const fields = Object.entries(values)
  if (
    !fields.length ||
    fields.some(
      ([code, v]) =>
        !DEFECT_THRESHOLD_CODES.includes(code as keyof DefectThresholds) ||
        !validRatio(v),
    )
  )
    throw new ApiError(
      400,
      '네 가지 결함의 임계값을 각각 0~100%로 입력해 주세요.',
    )
  return request(entry, {
    process_ids: [...new Set(ids)],
    thresholds: { ...values },
  })
}
