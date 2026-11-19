// 상단 TASK 종(알림) 패널의 데이터. TaskPanel.tsx(화면)와 AppLayout(배지)이 함께 쓴다.
// 작업자: 담당 공정 TASK(결함·판단 보류) 목록 + 「확인」(PATCH /api/tasks/{id}/acknowledge, FR-25)
// 관리자: 관리자 호출 목록 + 「확인」(PATCH /api/calls/{id}/seen, FR-27)
// 배지 숫자도 같은 데이터를 쓰므로 AppLayout 에서 한 번 만들고 패널에 넘긴다.
import { sidesText } from './side'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  acknowledgeTask,
  getInspections,
  listCalls,
  listProcesses,
  listTasks,
  listUsers,
  markCallSeen,
  type CallOut,
  type InspectionOut,
  type ProcessOut,
  type TaskOut,
} from '../api/inspections'
import type { SessionUser } from '../auth/session'
import { playAlert } from '../settings/alertSound'
import { toRecord, type Lookup, type Record_ } from './result-model'

const POLL_MS = 5000

export type TaskFeed = {
  records: Record_[]
  tasks: TaskOut[]
  calls: CallOut[]
  users: Record<number, string>
  error: string
  /** 배지 숫자 — 작업자: 미처리 TASK, 관리자: 아직 확인하지 않은 호출 */
  badge: number
  /** 상단 담당 범위 칩 — 'RH' · 'LH' · 'RH · LH' (공정 목록을 읽기 전엔 '') */
  scopeText: string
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
export function useTaskFeed(user: SessionUser | null): TaskFeed {
  const manager = user?.role === 'MANAGER'
  const [base, setBase] = useState<{
    inspections: InspectionOut[]
    processes: ProcessOut[]
    users: Record<number, string>
  } | null>(null)
  const [tasks, setTasks] = useState<TaskOut[]>([])
  const [calls, setCalls] = useState<CallOut[]>([])
  const [error, setError] = useState('')
  const baseRef = useRef(base)
  baseRef.current = base
  const fetchingIds = useRef(new Set<number>())
  useEffect(() => {
    if (!user) return
    const c = new AbortController()
    ;(async () => {
      try {
        const [processes, t, cl] = await Promise.all([
          listProcesses(c.signal),
          listTasks(c.signal),
          listCalls(c.signal),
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
  // 시연 「도착」 버튼이 만든 판정은 즉시 넣고 TASK 도 바로 다시 읽는다 (DemoControls)
  const hasBase = !!base
  useEffect(() => {
    if (!hasBase) return
    const onNew = (e: Event) => {
      const insp = (e as CustomEvent<InspectionOut>).detail
      setBase((b) =>
        b && !b.inspections.some((x) => x.inspection_id === insp.inspection_id)
          ? { ...b, inspections: [insp, ...b.inspections] }
          : b,
      )
      listTasks()
        .then(setTasks)
        .catch(() => {})
    }
    window.addEventListener('wd:inspection', onNew)
    return () => window.removeEventListener('wd:inspection', onNew)
  }, [hasBase])
  useEffect(() => {
    if (!base) return
    const c = new AbortController()
    const timer = window.setInterval(async () => {
      try {
        const [t, cl] = await Promise.all([
          listTasks(c.signal),
          listCalls(c.signal),
        ])
        setTasks(t)
        setCalls(cl)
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
      }
    }, POLL_MS)
    return () => {
      window.clearInterval(timer)
      c.abort()
    }
  }, [base, ensure, manager])

  const records = useMemo(() => {
    if (!base) return []
    const look: Lookup = {
      processes: {},
      users: base.users,
      tasks: {},
      calls: {},
    }
    for (const p of base.processes) look.processes[p.process_id] = p
    for (const t of tasks) look.tasks[t.inspection_id] = t
    for (const x of calls) if (x.inspection_id) look.calls[x.inspection_id] = x
    return base.inspections.map((x) => toRecord(x, look))
  }, [base, tasks, calls])
  const badge = manager
    ? calls.filter((c) => !c.seen_at && !c.completed_at).length
    : records.filter((r) => r.model !== 'ok' && !r.memo).length
  // 새 결과 도착(작업자)·관리자 호출(관리자)로 배지가 늘면 알림음. 첫 로드와 설정 「알림 소리」 끔은 제외
  // 숫자가 아니라 처음 보는 id 로 판단 — 폴링 중 배지가 잠깐 줄었다 다시 늘어도 또 울리지 않게
  const pendingIds = manager
    ? calls.filter((c) => !c.seen_at && !c.completed_at).map((c) => c.call_id)
    : records.filter((r) => r.model !== 'ok' && !r.memo).map((r) => r.id)
  const okIds = manager
    ? []
    : records.filter((r) => r.model === 'ok').map((r) => r.id)
  const seenPending = useRef<Set<number> | null>(null)
  const seenOk = useRef<Set<number> | null>(null)
  const pendingKey = pendingIds.join(',')
  const okKey = okIds.join(',')
  useEffect(() => {
    if (!base) return
    const fresh = (seen: { current: Set<number> | null }, ids: number[]) => {
      const first = seen.current === null
      const set = seen.current ?? new Set<number>()
      const added = ids.filter((id) => !set.has(id))
      for (const id of added) set.add(id)
      seen.current = set
      return !first && added.length > 0
    }
    const newPending = fresh(seenPending, pendingIds)
    // 정상 결과는 배지를 안 올리므로 따로 본다 — 새로 오면 정상음(띵). 작업자만
    const newOk = fresh(seenOk, okIds)
    if (newPending) playAlert('alert')
    else if (newOk) playAlert('ok')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingKey, okKey, base])
  const acknowledge = useCallback(async (task: TaskOut) => {
    const next = await acknowledgeTask(task.task_id)
    setTasks((ts) => ts.map((t) => (t.task_id === next.task_id ? next : t)))
  }, [])
  const seen = useCallback(async (call: CallOut) => {
    const next = await markCallSeen(call.call_id)
    setCalls((cs) => cs.map((c) => (c.call_id === next.call_id ? next : c)))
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
    scopeText,
    users: base?.users ?? {},
    error,
    badge,
    acknowledge,
    seen,
  }
}
