// 상단 TASK 종(알림) 패널의 데이터. TaskPanel.tsx(화면)와 AppLayout(배지)이 함께 쓴다.
// 작업자: 담당 공정 TASK(결함·판단 보류) 목록 + 「확인」(PATCH /api/tasks/{id}/acknowledge, FR-25)
// 관리자: 관리자 호출 목록 + 「확인」(PATCH /api/calls/{id}/seen, FR-27)
// 배지 숫자도 같은 데이터를 쓰므로 AppLayout 에서 한 번 만들고 패널에 넘긴다.
import { sidesText } from './side'
import { useInspectionThresholdRefresh } from './useInspectionThresholdRefresh'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  acknowledgeTask,
  getInspections,
  listCalls,
  listNewInspections,
  listProcesses,
  listTasks,
  listUsers,
  markCallSeen,
  searchInspections,
  type CallOut,
  type InspectionOut,
  type ProcessOut,
  type TaskOut,
} from '../api/inspections'
import type { SessionUser } from '../auth/session'
import { playAlert } from '../settings/alertSound'
import {
  callsByInspection,
  toRecord,
  type Lookup,
  type Record_,
} from './result-model'
import {
  takeInspectionArrival,
  type InspectionArrival,
} from './inspectionArrival'

const POLL_MS = 5000
const ARRIVAL_POLL_MS = 2000

/** TASK가 없는 정상 판정도 포함해, 로그인 시점의 마지막 ID부터 새 판정을 받는다. */
async function latestInspectionId(signal: AbortSignal) {
  // since_id 목록은 ID 오름차순이다. 첫 조회의 건수를 기준으로 마지막 한 건만 읽는다.
  const query = { since_id: 0, limit: 1 }
  const first = await searchInspections(query, signal)
  const last =
    first.total > 1
      ? await searchInspections({ ...query, offset: first.total - 1 }, signal)
      : first
  return last.rows[0]?.inspection_id ?? 0
}

export type TaskFeed = {
  records: Record_[]
  tasks: TaskOut[]
  calls: CallOut[]
  popupCall: CallOut | null
  dismissCallPopup: (id: number) => void
  processes: ProcessOut[]
  users: Record<number, string>
  error: string
  /** 배지 숫자 — 작업자: 미처리 TASK, 관리자: 아직 확인하지 않은 호출 */
  badge: number
  /** 상단 담당 범위 칩 — 'RH' · 'LH' · 'RH · LH' (공정 목록을 읽기 전엔 '') */
  scopeText: string
  arrival: InspectionArrival | null
  arrivals: InspectionArrival[]
  acknowledge: (task: TaskOut) => Promise<void>
  seen: (call: CallOut) => Promise<void>
}
export const taskState = (r: Record_) =>
  r.memo
    ? '조치 완료'
    : r.task?.status === 'ACKNOWLEDGED'
      ? '확인됨'
      : '새 알림'

/** TASK·호출 목록을 읽고 5초마다 새로 받는다 (일반 모드 전용). */
export function useTaskFeed(
  user: SessionUser | null,
  announceInspectionSound = true,
): TaskFeed {
  const manager = user?.role === 'MANAGER'
  const [base, setBase] = useState<{
    inspections: InspectionOut[]
    processes: ProcessOut[]
    users: Record<number, string>
  } | null>(null)
  useInspectionThresholdRefresh(base, setBase, user?.user_id)
  const [tasks, setTasks] = useState<TaskOut[]>([])
  const [calls, setCalls] = useState<CallOut[]>([])
  const knownCalls = useRef(new Set<number>())
  const [popupIds, setPopupIds] = useState<number[]>([])
  const [error, setError] = useState('')
  const baseRef = useRef(base)
  baseRef.current = base
  const fetchingIds = useRef(new Set<number>())
  const [arrivals, setArrivals] = useState<InspectionArrival[]>([])
  const arrival = arrivals.at(-1) ?? null
  const arrivalIds = useRef(new Set<number>())
  const arrivalSequence = useRef(0)
  const cursor = useRef({ initial: 0, latest: 0 })
  useEffect(() => {
    if (!user) return
    const c = new AbortController()
    ;(async () => {
      try {
        const [processes, t, cl, initialId] = await Promise.all([
          listProcesses(c.signal),
          listTasks(c.signal),
          listCalls(c.signal),
          latestInspectionId(c.signal),
        ])
        // 관리자는 TASK 판정을 읽지 않는다(PR 194). 호출에 필요한 판정만 묶어서 조회한다.
        const inspections = await getInspections(
          [
            ...(manager ? [] : t.map((x) => x.inspection_id)),
            ...cl.flatMap((x) => (x.inspection_id ? [x.inspection_id] : [])),
          ],
          c.signal,
        )
        const users: Record<number, string> = {
          [user.user_id]: `${user.login_id} ${user.name}`,
        }
        if (manager)
          for (const u of await listUsers(c.signal))
            users[u.user_id] = `${u.login_id} ${u.name}`
        if (c.signal.aborted) return
        knownCalls.current = new Set(cl.map((call) => call.call_id))
        setPopupIds([])
        arrivalIds.current.clear()
        cursor.current = { initial: initialId, latest: initialId }
        setArrivals([])
        setBase({ inspections, processes, users })
        setTasks(t)
        setCalls(cl)
      } catch (e) {
        if (!c.signal.aborted)
          setError(
            e instanceof Error ? e.message : '알림을 불러오지 못했습니다.',
          )
      }
    })()
    return () => c.abort()
  }, [user, manager])
  // 새 TASK·호출이 모르는 판정을 가리키면 그 건만 더 읽는다
  const ensure = useCallback(async (ids: number[], signal: AbortSignal) => {
    const b = baseRef.current
    if (!b) return
    const known = new Set(b.inspections.map((x) => x.inspection_id))
    const missing = [...new Set(ids)].filter(
      (id) => !known.has(id) && !fetchingIds.current.has(id),
    )
    if (!missing.length) return
    missing.forEach((id) => fetchingIds.current.add(id))
    try {
      const found = await getInspections(missing, signal)
      if (signal.aborted) return
      setBase((current) => {
        if (!current) return current
        const have = new Set(current.inspections.map((x) => x.inspection_id))
        const add = found.filter((x) => !have.has(x.inspection_id))
        return add.length
          ? { ...current, inspections: [...add, ...current.inspections] }
          : current
      })
    } finally {
      missing.forEach((id) => fetchingIds.current.delete(id))
    }
  }, [])
  const receiveInspections = useCallback((inspections: InspectionOut[]) => {
    const next = takeInspectionArrival(
      inspections,
      arrivalIds.current,
      arrivalSequence.current + 1,
    )
    if (!next) return
    arrivalSequence.current = next.id
    setBase((b) => {
      if (!b) return b
      const known = new Set(b.inspections.map((x) => x.inspection_id))
      const added = next.inspections.filter((x) => !known.has(x.inspection_id))
      return added.length
        ? { ...b, inspections: [...added, ...b.inspections] }
        : b
    })
    // 화면의 초기 조회가 늦거나 React가 갱신을 묶어도 중간 도착이 사라지지 않게 한다.
    setArrivals((previous) => [...previous, next])
  }, [])
  // 시연 「도착」 버튼이 만든 판정은 즉시 넣고 TASK 도 바로 다시 읽는다 (DemoControls)
  const hasBase = !!base
  useEffect(() => {
    if (!hasBase) return
    const onNew = (e: Event) => {
      const insp = (e as CustomEvent<InspectionOut>).detail
      if (insp.inspection_id > cursor.current.initial)
        receiveInspections([insp])
      listTasks()
        .then(setTasks)
        .catch(() => {})
    }
    window.addEventListener('wd:inspection', onNew)
    return () => window.removeEventListener('wd:inspection', onNew)
  }, [hasBase, receiveInspections])
  // 팝업과 소리는 이 도착 정보를 함께 쓴다. 정상에는 TASK가 없으므로 판정 자체를 조회한다.
  useEffect(() => {
    if (!hasBase) return
    const c = new AbortController()
    let running = false
    const timer = window.setInterval(async () => {
      if (running) return
      running = true
      try {
        const inspections = await listNewInspections(
          cursor.current.latest,
          c.signal,
        )
        if (c.signal.aborted || !inspections.length) return
        cursor.current.latest = inspections.reduce(
          (max, x) => Math.max(max, x.inspection_id),
          cursor.current.latest,
        )
        receiveInspections(inspections)
      } catch {
        /* 다음 주기에 다시 */
      } finally {
        running = false
      }
    }, ARRIVAL_POLL_MS)
    return () => {
      window.clearInterval(timer)
      c.abort()
    }
  }, [hasBase, receiveInspections])
  const soundedArrival = useRef(0)
  useEffect(() => {
    if (!arrival || soundedArrival.current === arrival.id) return
    soundedArrival.current = arrival.id
    // 분석 결과 화면은 NoticeToast가 팝업을 여는 순간 재생한다.
    if (!manager && announceInspectionSound) playAlert(arrival.sound)
  }, [arrival, manager, announceInspectionSound])
  useEffect(() => {
    if (!hasBase) return
    const c = new AbortController()
    let readingCalls = false
    const timer = window.setInterval(async () => {
      if (readingCalls) return
      readingCalls = true
      try {
        const [t, cl] = await Promise.all([
          listTasks(c.signal),
          listCalls(c.signal),
        ])
        if (c.signal.aborted) return
        setTasks(t)
        setCalls(cl)
        if (manager) {
          const pending = cl.filter(
            (call) => !call.seen_at && !call.completed_at,
          )
          const incoming = pending
            .filter((call) => !knownCalls.current.has(call.call_id))
            .map((call) => call.call_id)
            .sort((a, b) => a - b)
          for (const call of cl) knownCalls.current.add(call.call_id)
          const pendingIds = new Set(pending.map((call) => call.call_id))
          setPopupIds((ids) => {
            const remaining = ids.filter((id) => pendingIds.has(id))
            return incoming.length || remaining.length !== ids.length
              ? [...remaining, ...incoming]
              : ids
          })
          if (incoming.length) playAlert('alert')
        }
        // 관리자 패널은 호출만 보여 준다(TaskPanel) — 전 기간 TASK 의 판정을 한 건씩 읽지 않는다 (11-19, 약 250건 동시 조회)
        await ensure(
          [
            ...(manager ? [] : t.map((x) => x.inspection_id)),
            ...cl.flatMap((x) => (x.inspection_id ? [x.inspection_id] : [])),
          ],
          c.signal,
        )
      } catch {
        /* 다음 주기에 다시 */
      } finally {
        readingCalls = false
      }
    }, POLL_MS)
    return () => {
      window.clearInterval(timer)
      c.abort()
    }
  }, [hasBase, ensure, manager])

  const records = useMemo(() => {
    if (!base) return []
    const look: Lookup = {
      processes: {},
      users: base.users,
      tasks: {},
      calls: callsByInspection(calls),
    }
    for (const p of base.processes) look.processes[p.process_id] = p
    for (const t of tasks) look.tasks[t.inspection_id] = t
    return base.inspections.map((x) => toRecord(x, look))
  }, [base, tasks, calls])
  const badge = manager
    ? calls.filter((c) => !c.seen_at && !c.completed_at).length
    : records.filter((r) => r.model !== 'ok' && !r.memo).length
  const acknowledge = useCallback(async (task: TaskOut) => {
    const next = await acknowledgeTask(task.task_id)
    setTasks((ts) => ts.map((t) => (t.task_id === next.task_id ? next : t)))
  }, [])
  const seen = useCallback(async (call: CallOut) => {
    const next = await markCallSeen(call.call_id)
    setCalls((cs) => cs.map((c) => (c.call_id === next.call_id ? next : c)))
    setPopupIds((ids) => ids.filter((id) => id !== next.call_id))
  }, [])
  const scopeText = useMemo(() => {
    if (!base || !user || manager) return ''
    // 11-09: 담당 공정은 RH/LH 로 표기 (side.ts)
    return sidesText(
      user.process_ids
        .map((id) => base.processes.find((x) => x.process_id === id))
        .filter((p): p is NonNullable<typeof p> => !!p),
    )
  }, [base, user, manager])
  return {
    records,
    tasks,
    calls,
    popupCall: calls.find((c) => c.call_id === popupIds[0]) ?? null,
    dismissCallPopup: (id) =>
      setPopupIds((ids) => ids.filter((value) => value !== id)),
    processes: base?.processes ?? [],
    scopeText,
    users: base?.users ?? {},
    error,
    badge,
    arrival,
    arrivals,
    acknowledge,
    seen,
  }
}
