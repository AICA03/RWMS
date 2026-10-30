// 상단 바 「시연 ▾」 — 최종 HTML 런타임에만 있던 「시연 · 새 결과 도착」 조작판을 React 로 옮겼다 (10-28 가시연 촬영용).
// 단건 도착은 POST /api/inspections(작업자는 자기 담당 공정 중 하나, 관리자는 전 공정), 연속은 /api/stream/start·stop.
// 도착 표시·TASK 배지·알림음은 기존 taskFeed 폴링이 하므로 여기서는 요청만 보낸다.
// 서버에 스트림 API 가 없거나(404/405) 권한이 없으면(403) 항목을 비활성으로 두고 한 줄 안내한다.
// 상단 바 폭(관리자 메뉴 7개 + 사용자 칩)에 맞추려고 버튼 + 펼침 메뉴로 만들고, 안내는 버튼 아래 말풍선으로 띄운다.
import { useEffect, useId, useRef, useState } from 'react'
import { ApiError } from '../api/client'
import { demoLists } from '../api/demoSamples'
import {
  createInspection,
  getStreamStatus,
  isUnsupported,
  listProcesses,
  listSamples,
  startStream,
  stopStream,
  type StreamStatusOut,
} from '../api/inspections'
import type { SessionUser } from '../auth/session'
import './DemoControls.css'

const STATUS_POLL_MS = 2000
const NOTE_MS = 4000
const ITEMS: [string, string][] = [
  ['arrive_ok', '▶ 정상 1건 도착'],
  ['arrive_ng', '▶ 결함 1건 도착'],
  ['start10', '▶ 시작(10초 간격)'],
  ['start30', '▶ 시작(30초)'],
  ['start5', '▶ 시작(5초)'],
  ['stop', '■ 정지'],
]
const START: Record<string, [number, number]> = {
  start10: [10, 30],
  start30: [30, 20],
  start5: [5, 12],
}
const nextIndex = (key: string) => {
  // 브리지와 같은 키(wd_demo_arrive_ok / _ng) — 같은 탭에서 HTML·React 를 오가도 샘플이 이어진다
  let n = 0
  try {
    n = +(sessionStorage.getItem(key) || 0)
    sessionStorage.setItem(key, String(n + 1))
  } catch {
    /* 저장 못 해도 진행 */
  }
  return n
}
const statusText = (st: StreamStatusOut | null) => {
  if (!st) return ''
  if (st.running) return `● 판정 중 ${st.judged}/${st.limit || '∞'}`
  return st.judged ? `○ 정지됨 · ${st.judged}건` : ''
}

export function DemoControls({ user }: { user: SessionUser }) {
  const [open, setOpen] = useState(false)
  const [status, setStatus] = useState<StreamStatusOut | null>(null)
  const [blocked, setBlocked] = useState<'' | 'unsupported' | 'forbidden'>('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const pids = useRef<number[]>(user.process_ids)
  const wrap = useRef<HTMLDivElement>(null)
  const noteTimer = useRef(0)
  const menuId = useId()
  const manager = user.role === 'MANAGER'

  // 관리자는 전 공정 중에서 돌린다 — 공정 목록을 한 번 읽는다
  useEffect(() => {
    if (!manager) return
    const c = new AbortController()
    listProcesses(c.signal)
      .then((ps) => {
        pids.current = ps.map((p) => p.process_id)
      })
      .catch(() => {})
    return () => c.abort()
  }, [manager])

  // 상태: 처음 한 번, 스트림이 도는 동안 2초마다
  useEffect(() => {
    const c = new AbortController()
    let timer = 0
    const tick = async () => {
      try {
        const st = await getStreamStatus(c.signal)
        if (c.signal.aborted) return
        setStatus(st)
        setBlocked('')
        if (st.running) timer = window.setTimeout(tick, STATUS_POLL_MS)
      } catch (e) {
        if (c.signal.aborted) return
        if (isUnsupported(e)) setBlocked('unsupported')
        else if (e instanceof ApiError && e.status === 403)
          setBlocked('forbidden')
      }
    }
    void tick()
    return () => {
      c.abort()
      window.clearTimeout(timer)
    }
    // status.running 이 켜지면 다시 폴링을 건다
  }, [status?.running])

  // 바깥 클릭·ESC 로 메뉴 닫기
  useEffect(() => {
    if (!open) return
    const onDown = (e: PointerEvent) => {
      if (!wrap.current?.contains(e.target as Node)) setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('pointerdown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])
  useEffect(() => () => window.clearTimeout(noteTimer.current), [])

  function note(text: string) {
    setMsg(text)
    window.clearTimeout(noteTimer.current)
    noteTimer.current = window.setTimeout(() => setMsg(''), NOTE_MS)
  }

  async function run(value: string) {
    setOpen(false)
    if (!value || busy) return
    setBusy(true)
    try {
      if (value === 'arrive_ok' || value === 'arrive_ng') {
        // 서버에 어느 데이터(현장/Intel)가 실려 있는지 첫 샘플 ID 로 판단 (10-30). 조회 실패면 현장 체인
        const first = await listSamples(1)
          .then((s) => s[0]?.sample_id ?? null)
          .catch(() => null)
        const lists = demoLists(first)
        const list = value === 'arrive_ok' ? lists.ok : lists.ng
        const n = nextIndex('wd_demo_' + value)
        const ids = pids.current.length ? pids.current : user.process_ids
        await createInspection({
          sample_id: list[n % list.length],
          image_no: n % 5,
          process_id: ids[n % ids.length],
        })
        note(
          value === 'arrive_ok'
            ? '정상 1건 도착 요청을 보냈습니다'
            : '결함 1건 도착 요청을 보냈습니다',
        )
      } else if (value in START) {
        const [interval_sec, limit] = START[value]
        const body: {
          interval_sec: number
          limit: number
          process_ids?: number[]
        } = { interval_sec, limit }
        if (!manager) body.process_ids = user.process_ids
        setStatus(await startStream(body))
      } else if (value === 'stop') {
        setStatus(await stopStream())
      }
    } catch (e) {
      if (isUnsupported(e)) setBlocked('unsupported')
      else if (e instanceof ApiError && e.status === 403)
        setBlocked('forbidden')
      else if (e instanceof ApiError && e.status === 409)
        note('이미 도착 시뮬레이션이 돌고 있습니다. 먼저 정지하세요.')
      else
        note('시연 동작 실패: ' + (e instanceof Error ? e.message : String(e)))
    } finally {
      setBusy(false)
    }
  }

  const disabled = busy || blocked !== ''
  const bubble =
    blocked === 'unsupported'
      ? '서버에 시연 조작 API 가 없습니다'
      : blocked === 'forbidden'
        ? '시연 조작 권한이 없습니다'
        : msg
  return (
    <div className="dc" ref={wrap} aria-label="시연 조작">
      <button
        id="demoSelect"
        type="button"
        className="dc-btn"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        aria-label="새 결과 도착 미리보기"
        disabled={disabled}
        onClick={() => setOpen((o) => !o)}
      >
        시연 ▾
      </button>
      {status && !blocked && statusText(status) && (
        <span
          className={'dc-status' + (status.running ? ' on' : '')}
          role="status"
          aria-live="polite"
        >
          {statusText(status)}
        </span>
      )}
      {open && (
        <div id={menuId} className="dc-menu" role="menu">
          <div className="dc-menu-title">시연 · 새 결과 도착</div>
          {ITEMS.map(([value, label]) => (
            <button
              key={value}
              type="button"
              role="menuitem"
              onClick={() => void run(value)}
            >
              {label}
            </button>
          ))}
        </div>
      )}
      {bubble && (
        <span className="dc-note" role="status">
          {bubble}
        </span>
      )}
    </div>
  )
}
