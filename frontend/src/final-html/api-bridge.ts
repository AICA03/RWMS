// 최종 HTML 런타임과 백엔드 사이의 어댑터 (2026-10-13, 김광수).
// 프로토타입 v80/v82 에 넣었던 window.__API 를 React 쪽으로 옮긴 것이다.
// 백엔드 응답(InspectionOut 등)을 HTML 이 쓰는 레코드 모양({id:'W-…', line:'A라인', p:{…}})으로 바꾸고,
// HTML 의 저장·호출·확인·도착 동작을 API 호출로 잇는다. 생성기(scripts/sync-final-html.cjs)가
// 이 객체를 `environment.api` 로 HTML 스크립트에 건넨다.
import { ApiError, apiRequest } from '../api/client'
import { DEMO_NG, DEMO_OK } from '../api/demoSamples'
import type { ShiftOut } from '../api/inspections'
import { canUseDemo, type SessionUser } from '../auth/session'

// ── 백엔드 응답 모양 (backend/app/schemas) ──────────────────────────────
type DefectOut = { defect_code: string; name: string; probability: number }
type ActionOut = {
  action_id: number
  content: string
  result_status: string | null
  performed_by: number
  performed_at: string
}
export type InspectionOut = {
  inspection_id: number
  process_id: number
  status: 'NORMAL' | 'DEFECT' | 'HOLD'
  inspected_at: string
  image_score: number | null
  image_urls: string[]
  stub_note: string | null
  defects: DefectOut[]
  actions: ActionOut[]
}
type TaskOut = {
  task_id: number
  inspection_id: number
  status: string
  acknowledged_by: number | null
  acknowledged_at: string | null
}
type CallOut = {
  call_id: number
  requested_by: number | null
  inspection_id: number | null
  process_id: number
  requested_at: string
  seen_at: string | null
  completed_by: number | null
  completed_at: string | null
}
type ProcessOut = { process_id: number; code: 'RH' | 'LH'; name: string | null }
type UserOut = {
  user_id: number
  login_id: string
  name: string
  role: 'MANAGER' | 'WORKER'
  process_ids: number[]
}

// ── HTML 쪽 모양 ─────────────────────────────────────────────────────────
export type Account = {
  no: string
  name: string
  role: 'admin' | 'worker'
  scope: Record<string, string[]> | null
}
export type CallInfo = {
  by: string
  at: string
  acknowledged?: { by: string; at: string }
  completed?: { by: string; at: string }
  _id?: number
}
export type Row = {
  id: string
  date: string
  time: string
  line: string
  proc: string
  st: 'ok' | 'ng' | 'hold'
  model?: 'ok' | 'ng' | 'hold'
  conf: number
  score: number
  bead: null
  convex: null
  p: { [defect: string]: number }
  notify: boolean
  read: boolean
  memo: {
    judge: string
    at: string
    by: string
    text: string
    reason?: string
  } | null
  confirmed?: { by: string; at: string }
  callAdmin?: CallInfo
  _api: {
    id: number
    task_id: number | null
    image_urls: string[]
    stub: string | null
  }
}

// HTML 의 DEFECTS 순서·코드와 같아야 한다 (reference-v43.html 의 DEFECTS · DCODE)
const DEFECTS = [
  '스패터',
  '기공',
  '과용입',
  '언더컷',
  '과볼록',
  '오버랩',
  '융합 불량',
  '용락',
  '크레이터 균열',
]
const CODE2KO: { [code: string]: string } = {
  C01: '기공',
  C02: '스패터',
  C03: '언더컷',
  C04: '오버랩',
  C05: '과볼록',
  C06: '과용입',
  C07: '융합 불량',
  C08: '용락',
  C09: '크레이터 균열',
  C11: '편용접',
}
const ST_MAP = { NORMAL: 'ok', DEFECT: 'ng', HOLD: 'hold' } as const

// 촬영·시연용 단건 도착 샘플 목록은 api/demoSamples.ts 에 있다 (React 상단 바 DemoControls 와 공용)

const pad = (n: number) => (n < 10 ? '0' : '') + n
/** ISO 시각 → ['2026-09-28', '15:09'] (KST) */
export function kst(iso: string): [string, string] {
  const t = new Date(new Date(iso).getTime() + 9 * 3600 * 1000)
  return [
    `${t.getUTCFullYear()}-${pad(t.getUTCMonth() + 1)}-${pad(t.getUTCDate())}`,
    `${pad(t.getUTCHours())}:${pad(t.getUTCMinutes())}`,
  ]
}
/** 조치 내용 '[판정:결함] 메모' → ['결함', '메모'] */
function parseJudge(content: string): [string | null, string] {
  const m = /^\[판정:([^\]]+)\]\s*/.exec(content || '')
  return m ? [m[1], content.slice(m[0].length)] : [null, content]
}

export type Bridge = {
  account: Account
  accounts: Account[]
  records: Row[]
  maxId: number
  toRecord: (x: InspectionOut) => Row
  /** 새 판정 폴링 — 1초마다. 한 번에 10건 넘게 오면 DB 가 바뀐 것이라 새로고침한다 */
  pollNew: (onRecord: (r: Row) => void) => () => void
  /** 관리자 호출 폴링 — 3초마다 (관리자만) */
  pollCalls: (onCall: (r: Row) => void) => () => void
  saveAction: (
    r: Row,
    judge: string,
    text: string,
    reason: string,
  ) => Promise<void>
  ack: (r: Row) => Promise<void>
  callAction: (r: Row, action: 'request' | 'ack' | 'complete') => Promise<void>
  demoSelect: (value: string) => Promise<void>
  streamStatus: () => Promise<string>
  imageUrl: (r: Row, n: number) => string | null
  /** 작업자 계정 발급 — 화면의 scope {A:['1','2']} 를 process_ids 로 바꿔 보낸다 */
  createAccount: (input: {
    no: string
    name: string
    password: string
    scope: { [line: string]: string[] }
  }) => Promise<Account>
  /** 근무 예정 — 관리자는 전체, 작업자는 본인 것만 온다 */
  listShifts: () => Promise<Shift[]>
  /** 근무 예정 등록 (관리자만) */
  createShift: (s: Omit<Shift, 'id' | 'scope' | 'example'>) => Promise<Shift>
}

export type Shift = {
  id: number
  no: string
  date: string
  start: string
  end: string
  overnight: boolean
  task: string
  scope: { [line: string]: string[] }
  example: false
}

async function pageAll(): Promise<InspectionOut[]> {
  const rows: InspectionOut[] = []
  for (let off = 0; off < 2000; off += 200) {
    const page = await apiRequest<InspectionOut[]>(
      `/api/inspections?limit=200&offset=${off}`,
    )
    rows.push(...page)
    if (page.length < 200) break
  }
  return rows
}

/** 세션 사용자로 어댑터를 만든다. 공정·사용자·TASK·호출·판정을 한 번에 읽는다. */
export async function createBridge(me: SessionUser): Promise<Bridge> {
  const procs: { [id: number]: { line: string; no: string } } = {}
  const users: { [id: number]: string } = {}
  const taskBy: { [inspectionId: number]: TaskOut } = {}
  const callBy: { [inspectionId: number]: CallOut } = {}

  const scopeOf = (pids: number[]) => {
    const sc: { [line: string]: string[] } = {}
    for (const id of pids) {
      const pr = procs[id]
      if (pr) (sc[pr.line] ??= []).push(pr.no)
    }
    for (const l of Object.keys(sc)) sc[l].sort()
    return sc
  }
  const accountOf = (u: UserOut): Account => ({
    no: u.login_id,
    name: u.name,
    role: u.role === 'MANAGER' ? 'admin' : 'worker',
    scope: u.role === 'MANAGER' ? null : scopeOf(u.process_ids),
  })
  const toRecord = (x: InspectionOut): Row => {
    const pr = procs[x.process_id] || { line: '?', no: '?' }
    const [date, time] = kst(x.inspected_at)
    const p: { [d: string]: number } = {}
    for (const d of DEFECTS) p[d] = 0
    let maxp = 0
    for (const d of x.defects || []) {
      const ko = CODE2KO[d.defect_code]
      if (ko) {
        p[ko] = Math.round(d.probability * 100)
        maxp = Math.max(maxp, d.probability)
      }
    }
    const st = ST_MAP[x.status] || 'hold'
    const task = taskBy[x.inspection_id],
      call = callBy[x.inspection_id]
    const last = x.actions?.length ? x.actions[x.actions.length - 1] : null
    let memo: Row['memo'] = null
    if (last) {
      const [judge, text] = parseJudge(last.content)
      memo = {
        judge: judge || (last.result_status === 'NORMAL' ? '정상' : '결함'),
        at: kst(last.performed_at).join(' '),
        by: users[last.performed_by] || `#${last.performed_by}`,
        text: text || '(메모 없음)',
      }
    }
    const r: Row = {
      id: `W-${x.inspection_id}`,
      date,
      time,
      line: `${pr.line}라인`,
      proc: pr.no,
      st,
      model: st,
      conf:
        st === 'ok'
          ? Math.round((1 - (x.image_score || 0)) * 100)
          : Math.round(maxp * 100),
      score: x.image_score ?? 0,
      bead: null,
      convex: null,
      p,
      notify: !!(task && task.status === 'NEW'),
      read: !(task && task.status === 'NEW'),
      memo,
      _api: {
        id: x.inspection_id,
        task_id: task ? task.task_id : null,
        image_urls: x.image_urls || [],
        stub: x.stub_note,
      },
    }
    if (task && task.status === 'ACKNOWLEDGED')
      r.confirmed = {
        by: users[task.acknowledged_by!] || '',
        at: task.acknowledged_at ? kst(task.acknowledged_at).join(' ') : '',
      }
    if (call) r.callAdmin = callInfo(call)
    return r
  }
  const callInfo = (c: CallOut): CallInfo => ({
    by:
      c.requested_by === null
        ? '자동 호출'
        : users[c.requested_by] || `#${c.requested_by}`,
    at: kst(c.requested_at).join(' '),
    ...(c.seen_at
      ? { acknowledged: { by: '관리자', at: kst(c.seen_at).join(' ') } }
      : {}),
    ...(c.completed_at
      ? {
          completed: {
            by: users[c.completed_by!] || '관리자',
            at: kst(c.completed_at).join(' '),
          },
        }
      : {}),
    _id: c.call_id,
  })
  const processIdOf = (r: Row) => {
    for (const [id, pr] of Object.entries(procs))
      if (`${pr.line}라인` === r.line && pr.no === r.proc) return +id
    return null
  }
  const myPids = () =>
    me.role === 'MANAGER' ? Object.keys(procs).map(Number) : me.process_ids

  // ── 초기 읽기 ──
  for (const p of await apiRequest<ProcessOut[]>('/api/processes'))
    // 11-11: 서버 공정은 RH·LH 2행(11-10 전환). 옛 HTML 화면은 「A/B라인 · 공정 번호」로 그리므로 RH → A·1, LH → B·1
    procs[p.process_id] = { line: p.code === 'LH' ? 'B' : 'A', no: '1' }
  const account = accountOf(me)
  let accounts: Account[] = [account]
  users[me.user_id] = `${me.login_id} ${me.name}`
  if (me.role === 'MANAGER') {
    const ul = await apiRequest<UserOut[]>('/api/users')
    for (const u of ul) users[u.user_id] = `${u.login_id} ${u.name}`
    accounts = ul.map(accountOf)
  }
  for (const t of await apiRequest<TaskOut[]>('/api/tasks'))
    taskBy[t.inspection_id] = t
  for (const c of await apiRequest<CallOut[]>('/api/calls'))
    if (c.inspection_id) callBy[c.inspection_id] = c
  const rows = await pageAll()
  const records = rows.map(toRecord)
  let maxId = rows.reduce((m, x) => Math.max(m, x.inspection_id), 0)
  const knownCalls = new Set(Object.values(callBy).map((c) => c.call_id))

  const refreshTasks = async () => {
    for (const t of await apiRequest<TaskOut[]>('/api/tasks'))
      if (!taskBy[t.inspection_id]) taskBy[t.inspection_id] = t
  }
  const fail = (what: string, e: unknown) =>
    new Error(
      `${what} 실패${e instanceof ApiError ? ` (${e.status})` : ''}: ${e instanceof Error ? e.message : String(e)}`,
    )

  return {
    account,
    accounts,
    records,
    maxId,
    toRecord,
    pollNew(onRecord) {
      let busy = false
      const id = window.setInterval(async () => {
        if (busy) return
        busy = true
        try {
          const list = await apiRequest<InspectionOut[]>(
            `/api/inspections?since_id=${maxId}`,
          )
          if (list.length >= 10) {
            // 한 번에 10건 넘게 오면 새 도착이 아니라 DB 가 바뀐 것(시연 이력 재생성 등) — 팝업을 퍼붓지 말고 새로 읽는다
            console.log(
              `[api-bridge] 판정 ${list.length}건이 한꺼번에 — DB 가 바뀌어 새로고침`,
            )
            window.location.reload()
            return
          }
          list.sort((a, b) => a.inspection_id - b.inspection_id)
          // 도착 건의 TASK 는 로드 때 받은 taskBy 에 없다 — 확인 처리가 task_id 를 써야 하니 채운다
          if (list.some((it) => it.status !== 'NORMAL')) await refreshTasks()
          list.forEach((it, i) => {
            maxId = Math.max(maxId, it.inspection_id)
            const rec = toRecord(it)
            window.setTimeout(() => onRecord(rec), i * 500) // 여러 건이면 0.5초씩 띄워 소리가 겹치지 않게
          })
        } catch (e) {
          console.warn('[api-bridge] 폴링 실패', e)
        } finally {
          busy = false
        }
      }, 1000)
      return () => window.clearInterval(id)
    },
    pollCalls(onCall) {
      if (me.role !== 'MANAGER') return () => {}
      const id = window.setInterval(async () => {
        try {
          for (const c of await apiRequest<CallOut[]>('/api/calls')) {
            if (knownCalls.has(c.call_id) || !c.inspection_id) continue
            knownCalls.add(c.call_id)
            callBy[c.inspection_id] = c
            const wid = `W-${c.inspection_id}`
            let r = records.find((x) => x.id === wid)
            if (!r) {
              r = toRecord(
                await apiRequest<InspectionOut>(
                  `/api/inspections/${c.inspection_id}`,
                ),
              )
              records.unshift(r)
            }
            r.callAdmin = callInfo(c)
            onCall(r)
          }
        } catch (e) {
          console.warn('[api-bridge] 호출 폴링 실패', e)
        }
      }, 3000)
      return () => window.clearInterval(id)
    },
    async saveAction(r, judge, text, reason) {
      // 조치 기록(FR-06). 판정은 content 머리에, 재검사 결과는 result_status 에
      const rs =
        judge === '정상' ? 'NORMAL' : judge === '추가 검사 필요' ? 'SAME' : null
      const body: { content: string; result_status?: string } = {
        content: `[판정:${judge}] ${(text || '').trim() || '(메모 없음)'}${reason ? `\n[변경 사유] ${reason}` : ''}`,
      }
      if (rs) body.result_status = rs
      try {
        await apiRequest(`/api/inspections/${r._api.id}/actions`, {
          method: 'POST',
          body: JSON.stringify(body),
        })
      } catch (e) {
        throw fail('조치 기록 저장', e)
      }
    },
    async ack(r) {
      if (!r._api.task_id) await refreshTasks()
      const task = taskBy[r._api.id]
      if (!task)
        throw new Error('확인 처리 실패: 이 판정의 TASK 를 찾지 못했습니다')
      try {
        await apiRequest(`/api/tasks/${task.task_id}/acknowledge`, {
          method: 'PATCH',
        })
      } catch (e) {
        throw fail('확인 처리', e)
      }
    },
    async callAction(r, action) {
      try {
        if (action === 'request') {
          const c = await apiRequest<CallOut>('/api/calls', {
            method: 'POST',
            body: JSON.stringify({
              process_id: processIdOf(r),
              inspection_id: r._api.id,
            }),
          })
          callBy[r._api.id] = c
          knownCalls.add(c.call_id)
        } else if (action === 'ack') {
          const id = r.callAdmin?._id ?? callBy[r._api.id]?.call_id
          if (!id) throw new Error('호출 번호를 찾지 못했습니다')
          await apiRequest(`/api/calls/${id}/seen`, { method: 'PATCH' })
        } else if (action === 'complete') {
          const id = r.callAdmin?._id ?? callBy[r._api.id]?.call_id
          if (!id) throw new Error('호출 번호를 찾지 못했습니다')
          await apiRequest(`/api/calls/${id}/complete`, { method: 'PATCH' })
        }
      } catch (e) {
        throw fail(
          { request: '관리자 호출', ack: '호출 확인', complete: '호출 완료' }[
            action
          ],
          e,
        )
      }
    },
    async demoSelect(value) {
      if (!canUseDemo(me))
        throw new Error('시연 모드의 관리자만 사용할 수 있습니다.')
      const post = (path: string, body?: unknown) =>
        apiRequest(path, {
          method: 'POST',
          body: body === undefined ? undefined : JSON.stringify(body),
        })
      try {
        if (value === 'arrive_ok' || value === 'arrive_ng') {
          const list = value === 'arrive_ok' ? DEMO_OK : DEMO_NG,
            key = 'wd_demo_' + value
          let n = 0
          try {
            n = +(sessionStorage.getItem(key) || 0)
            sessionStorage.setItem(key, String(n + 1))
          } catch {
            /* 저장 못 해도 진행 */
          }
          const pids = myPids()
          await post('/api/inspections', {
            sample_id: list[n % list.length],
            process_id: pids[n % pids.length],
          })
        } else if (
          value === 'start10' ||
          value === 'start30' ||
          value === 'start5'
        ) {
          const [interval, limit] = {
            start10: [10, 30],
            start30: [30, 20],
            start5: [5, 12],
          }[value]
          const body: {
            interval_sec: number
            limit: number
            process_ids?: number[]
          } = { interval_sec: interval, limit }
          if (me.role !== 'MANAGER') body.process_ids = me.process_ids
          await post('/api/stream/start', body)
        } else if (value === 'stop') await post('/api/stream/stop')
      } catch (e) {
        if (e instanceof ApiError && e.status === 409)
          throw new Error(
            '이미 도착 시뮬레이션이 돌고 있습니다. 먼저 정지하세요.',
          )
        throw fail('시연 동작', e)
      }
    },
    async streamStatus() {
      if (!canUseDemo(me))
        throw new Error('시연 모드의 관리자만 사용할 수 있습니다.')
      const st = await apiRequest<{
        running: boolean
        judged: number
        limit: number | null
        interval_sec: number
      }>('/api/stream/status')
      if (st.running)
        return `● 판정 중 ${st.judged}/${st.limit || '∞'} · ${st.interval_sec}초마다`
      return st.judged ? `○ 정지됨 · ${st.judged}건 판정` : '○ 대기'
    },
    imageUrl: (r, n) => r._api.image_urls[n - 1] || null,
    async createAccount(input) {
      const process_ids = Object.entries(input.scope).flatMap(([line, nos]) =>
        nos.map((no) =>
          Number(
            Object.entries(procs).find(
              ([, pr]) => pr.line === line && pr.no === no,
            )?.[0],
          ),
        ),
      )
      if (process_ids.some((id) => !id))
        throw new Error('담당 공정을 찾지 못했습니다')
      try {
        const u = await apiRequest<UserOut>('/api/users', {
          method: 'POST',
          body: JSON.stringify({
            login_id: input.no,
            name: input.name,
            password: input.password,
            process_ids,
          }),
        })
        users[u.user_id] = `${u.login_id} ${u.name}`
        const account = accountOf(u)
        accounts.push(account)
        return account
      } catch (e) {
        if (e instanceof ApiError && e.status === 409)
          throw new Error('이미 등록된 사번입니다')
        throw fail('계정 추가', e)
      }
    },
    async listShifts() {
      try {
        const rows = await apiRequest<ShiftOut[]>('/api/shifts')
        return rows.map(toShift)
      } catch (e) {
        throw fail('근무 예정 조회', e)
      }
    },
    async createShift(s) {
      const user_id = Number(
        Object.keys(users).find((id) => users[+id].startsWith(s.no + ' ')),
      )
      if (!user_id) throw new Error('작업자를 찾지 못했습니다')
      try {
        const out = await apiRequest<ShiftOut>('/api/shifts', {
          method: 'POST',
          body: JSON.stringify({
            user_id,
            date: s.date,
            start: s.start,
            end: s.end,
            overnight: s.overnight,
            task: s.task,
          }),
        })
        return toShift(out)
      } catch (e) {
        throw fail('근무 예정 저장', e)
      }
    },
  }

  function toShift(s: ShiftOut): Shift {
    const no = (users[s.user_id] || '').split(' ')[0]
    return {
      id: s.shift_id,
      no,
      date: s.date,
      start: s.start.slice(0, 5),
      end: s.end.slice(0, 5),
      overnight: s.overnight,
      task: s.task,
      scope: accounts.find((a) => a.no === no)?.scope || {},
      example: false,
    }
  }
}
