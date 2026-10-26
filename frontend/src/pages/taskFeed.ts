// 상단 TASK 종(알림) 패널의 데이터. TaskPanel.tsx(화면)와 AppLayout(배지)이 함께 쓴다.
// 작업자: 담당 공정 TASK(결함·판단 보류) 목록 + 「확인」(PATCH /api/tasks/{id}/acknowledge, FR-25)
// 관리자: 관리자 호출 목록 + 「확인」(PATCH /api/calls/{id}/seen, FR-27)
// 배지 숫자도 같은 데이터를 쓰므로 AppLayout 에서 한 번 만들고 패널에 넘긴다.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  acknowledgeTask,
  getInspection,
  listCalls,
  listInspections,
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
  /** 상단 담당 범위 칩 — 'A라인 1·2공정 / B라인 3공정' (공정 목록을 읽기 전엔 '') */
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
  useEffect(() => {
    if (!user) return
    const c = new AbortController()
    ;(async () => {
      try {
        const [inspections, processes, t, cl] = await Promise.all([
          listInspections(c.signal),
          listProcesses(c.signal),
          listTasks(c.signal),
          listCalls(c.signal),
        ])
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
  const ensure = useCallback(async (ids: number[]) => {
    const missing = [...new Set(ids)]
    setBase((b) => {
      if (!b) return b
      const known = new Set(b.inspections.map((x) => x.inspection_id))
      const fetchIds = missing.filter((id) => !known.has(id))
      if (fetchIds.length)
        Promise.all(fetchIds.map((id) => getInspection(id).catch(() => null)))
          .then((list) => {
            const found = list.filter((x): x is InspectionOut => !!x)
            if (found.length)
              setBase((b2) =>
                b2 ? { ...b2, inspections: [...found, ...b2.inspections] } : b2,
              )
          })
          .catch(() => {})
      return b
    })
  }, [])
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
        void ensure([
          ...t.map((x) => x.inspection_id),
          ...cl.flatMap((x) => (x.inspection_id ? [x.inspection_id] : [])),
        ])
      } catch {
        /* 다음 주기에 다시 */
      }
    }, POLL_MS)
    return () => {
      window.clearInterval(timer)
      c.abort()
    }
  }, [base, ensure])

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
  const lastBadge = useRef<number | null>(null)
  useEffect(() => {
    if (!base) return
    if (lastBadge.current !== null && badge > lastBadge.current)
      playAlert('alert')
    lastBadge.current = badge
  }, [badge, base])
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
    const byLine: Record<string, string[]> = {}
    for (const id of user.process_ids) {
      const p = base.processes.find((x) => x.process_id === id)
      if (p) (byLine[p.line_code] ??= []).push(String(p.process_no))
    }
    return Object.entries(byLine)
      .sort()
      .map(([l, ps]) => `${l}라인 ${ps.sort().join('·')}공정`)
      .join(' / ')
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
