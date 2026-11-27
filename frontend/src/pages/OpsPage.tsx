// 운영 관리(관리자). reference-v43.html 의 #viewOperations 를 선언형 React 로 옮기고 API 에 연결했다.
// 원본은 브라우저(localStorage)의 호출·감사 기록을 보여 줬다. 서버에 있는 것만 실제 데이터로 채운다:
//   - 미처리 호출: GET /api/calls 중 completed_at 없는 것. 확인 = PATCH …/seen, 처리 완료 = PATCH …/complete (확인 전 완료는 409)
//   - 판정 변경 이력: GET /api/inspections 의 actions 에서 '[판정:…]' 이 모델 판정과 다른 조치 (원본의 '판정 저장 완료' 감사 기록 대신)
//   - 저장·API 오류 / 사용 기록: 서버에 감사 로그 API 가 없다 → 안내만 [확인 필요]. 원본도 "실제 API 오류는 서버 연결 후 수집" 이라 적었다
//   - 대응 담당·알림 범위: 원본과 같은 고정 표 (시연용 가정 · 팀 확정 필요)
// 원본의 '검증 도구와 시연 범위'(다음 저장 1회 실패시키기)는 로컬 시연 전용이라 옮기지 않았다.
import { sideOfProcess } from './side'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { ApiError } from '../api/client'
import { useSession } from '../auth/session'
import {
  getNoticeBoard,
  isActiveNotice,
  noticeAudienceLabel,
  postBoardNotice,
  sameNoticeAudience,
  type BoardNotice,
  type NoticeAudience,
  type NoticeBoard,
} from '../api/noticeAudience'
import {
  closeNotice,
  isUnsupported,
  listCalls,
  listInspections,
  listProcesses,
  listUsers,
  markCallCompleted,
  markCallSeen,
  type CallOut,
  type InspectionOut,
  type ProcessOut,
  type UserOut,
} from '../api/inspections'
import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import { callRequester, kst, parseContent, type Lookup } from './result-model'
import './mvp3.css'
import './OpsPage.css'

type Tab = 'calls' | 'history' | 'errors' | 'events' | 'duty'
const TABS: [Tab, string][] = [
  ['calls', '미처리 호출'],
  ['history', '판정 변경 이력'],
  ['errors', '저장·API 오류'],
  ['events', '사용 기록'],
  ['duty', '대응 담당·알림 범위'],
]
const MODEL_KO: Record<InspectionOut['status'], string> = {
  NORMAL: '정상',
  DEFECT: '결함',
  HOLD: '판단 보류',
}
const elapsed = (iso: string) => {
  const mins = Math.max(
    0,
    Math.floor((Date.now() - new Date(iso).getTime()) / 60000),
  )
  if (!Number.isFinite(mins)) return '시각 확인 필요'
  if (mins < 60) return mins + '분'
  if (mins < 1440) return Math.floor(mins / 60) + '시간'
  return Math.floor(mins / 1440) + '일'
}

type Data = {
  calls: CallOut[]
  inspections: InspectionOut[]
  processes: ProcessOut[]
  users: UserOut[]
}

export default function OpsPage() {
  const navigate = useNavigate()
  const [data, setData] = useState<Data | null>(null)
  const [noticeProcesses, setNoticeProcesses] = useState<ProcessOut[]>()
  const [loadError, setLoadError] = useState('')
  const [tab, setTab] = useState<Tab>('calls')
  const [notice, setNotice] = useNotice()
  const [busyId, setBusyId] = useState<number | null>(null)

  useEffect(() => {
    const c = new AbortController()
    // 공지 대상 선택은 호출·판정 이력 조회의 성공 여부와 독립적이다.
    const processes = listProcesses(c.signal)
    processes.then(
      (rows) => {
        if (!c.signal.aborted) setNoticeProcesses(rows)
      },
      () => {
        if (!c.signal.aborted) setNoticeProcesses([])
      },
    )
    Promise.all([
      listCalls(c.signal),
      listInspections(c.signal),
      processes,
      listUsers(c.signal),
    ])
      .then(([calls, inspections, processes, users]) =>
        setData({ calls, inspections, processes, users }),
      )
      .catch((e) => {
        if (!c.signal.aborted)
          setLoadError(
            e instanceof Error ? e.message : '운영 정보를 불러오지 못했습니다.',
          )
      })
    return () => c.abort()
  }, [])

  const look = useMemo(() => {
    const l: Lookup = { processes: {}, users: {}, tasks: {}, calls: {} }
    for (const p of data?.processes ?? []) l.processes[p.process_id] = p
    for (const u of data?.users ?? [])
      l.users[u.user_id] = `${u.login_id} ${u.name}`
    return l
  }, [data])
  const placeOf = (processId: number) => {
    const p = look.processes[processId]
    return p ? sideOfProcess(p) : `공정 ${processId}`
  }
  const nameOf = (userId: number) => look.users[userId] ?? `#${userId}`

  const pendingCalls = (data?.calls ?? [])
    .filter((c) => !c.completed_at)
    .sort((a, b) => (a.requested_at < b.requested_at ? -1 : 1))

  // 판정 변경 이력: 조치의 '[판정:X]' 가 모델 판정과 다르면 변경으로 본다. 최신이 위.
  const changes = (data?.inspections ?? [])
    .flatMap((x) =>
      (x.actions || []).map((a) => {
        const c = parseContent(a.content)
        return { x, a, judge: c.judge, text: c.text, reason: c.reason }
      }),
    )
    .filter((e) => e.judge && e.judge !== MODEL_KO[e.x.status])
    .sort((p, q) => (p.a.performed_at < q.a.performed_at ? 1 : -1))

  async function act(c: CallOut, action: 'ack' | 'complete') {
    setBusyId(c.call_id)
    try {
      const next =
        action === 'ack'
          ? await markCallSeen(c.call_id)
          : await markCallCompleted(c.call_id)
      setData((d) =>
        d
          ? {
              ...d,
              calls: d.calls.map((x) =>
                x.call_id === next.call_id ? next : x,
              ),
            }
          : d,
      )
      setNotice(
        action === 'ack' ? '호출을 확인했습니다.' : '호출을 완료 처리했습니다.',
        'success',
      )
    } catch (e) {
      setNotice(
        e instanceof ApiError && e.status === 409
          ? '호출을 먼저 확인해 주세요.'
          : e instanceof Error
            ? e.message
            : '호출 상태를 저장하지 못했습니다.',
        'error',
      )
    } finally {
      setBusyId(null)
    }
  }

  const open = (inspectionId: number) =>
    navigate('/result?inspection_id=W-' + inspectionId)

  let body: React.ReactNode
  if (loadError)
    body = (
      <p className="mentor-muted" role="alert">
        {loadError}
      </p>
    )
  else if (!data)
    body = (
      <p className="mentor-muted" role="status">
        운영 정보를 불러오고 있습니다.
      </p>
    )
  else if (tab === 'calls')
    body = (
      <Table
        kind="calls"
        head={['작업 / 공정', '요청자 / 시각', '경과', '상태', '처리']}
        empty="미처리 호출이 없습니다."
      >
        {pendingCalls.map((c) => (
          <tr key={c.call_id}>
            <td>
              <div className="ops-cell">
                {c.inspection_id !== null ? (
                  <button
                    type="button"
                    onClick={() =>
                      navigate(
                        `/result?inspection_id=W-${c.inspection_id}&call_id=${c.call_id}`,
                      )
                    }
                  >
                    W-{c.inspection_id}
                  </button>
                ) : (
                  '작업 없음'
                )}
                <span className="ops-cell-sub">{placeOf(c.process_id)}</span>
                {c.reason && <span>{c.reason}</span>}
              </div>
            </td>
            <td>
              {callRequester(c, look.users)}
              <br />
              {kst(c.requested_at).join(' ')}
            </td>
            <td>{elapsed(c.requested_at)}</td>
            <td>{c.seen_at ? '확인됨' : '요청됨'}</td>
            <td>
              <button
                type="button"
                disabled={busyId === c.call_id}
                onClick={() => act(c, c.seen_at ? 'complete' : 'ack')}
              >
                {c.seen_at ? '처리 완료' : '확인'}
              </button>
            </td>
          </tr>
        ))}
      </Table>
    )
  else if (tab === 'history')
    body = (
      <Table
        kind="history"
        head={['시각 / 사용자', '작업', '변경 전 → 후', '사유 / 조치']}
        empty="판정 변경 기록이 없습니다."
      >
        {changes.map(({ x, a, judge, text, reason }) => (
          <tr key={a.action_id}>
            <td>
              {kst(a.performed_at).join(' ')}
              <br />
              {nameOf(a.performed_by)}
            </td>
            <td>
              <div className="ops-cell">
                <button type="button" onClick={() => open(x.inspection_id)}>
                  W-{x.inspection_id}
                </button>
                <span className="ops-cell-sub">{placeOf(x.process_id)}</span>
              </div>
            </td>
            <td>
              {MODEL_KO[x.status]} → {judge}
            </td>
            <td>
              {reason || '동일 판정'}
              <br />
              {text}
            </td>
          </tr>
        ))}
      </Table>
    )
  else if (tab === 'errors')
    body = (
      <p className="mentor-muted">
        저장·API 오류는 아직 서버에서 모으지 않습니다. 화면의 저장 실패는 각
        화면의 안내로만 보이고 여기에 모이지 않습니다.
      </p>
    )
  else if (tab === 'events')
    body = (
      <p className="mentor-muted">
        사용 기록(감사 로그)은 아직 서버에서 모으지 않습니다. 로그인·화면 조회
        기록은 서버 쪽 수집이 필요합니다.
      </p>
    )
  else
    body = (
      <>
        <p className="mentor-muted">
          계정·권한은 근무자 관리에서, 호출 확인·완료는 미처리 호출 탭·알림
          종·작업물 화면에서 처리합니다.
        </p>
        <Table kind="duty" head={['항목', '내용']} empty="">
          {[
            [
              '호출·저장 오류 1차 대응',
              '관리자 (' +
                data.users
                  .filter((u) => u.role === 'MANAGER')
                  .map((u) => `${u.name} ${u.login_id}`)
                  .join(', ') +
                ')',
            ],
            ['서버·API 장애', '백엔드 담당'],
            ['모델 판정 이상', 'AI 담당'],
            ['알림 — 이 화면 보는 중', '알림 배지 + 알림음'],
            ['알림 — 다른 탭·창 보는 중', '알림음'],
            ['알림 — 브라우저 닫힘', '알림 없음 · 웹푸시는 서버 연결 후'],
            ['알림 받는 사람', '관리자만'],
          ].map(([k, v]) => (
            <tr key={k}>
              <td>{k}</td>
              <td>{v}</td>
            </tr>
          ))}
        </Table>
        <p className="mentor-muted">대응 담당은 시연용 예시입니다.</p>
      </>
    )

  return (
    <section id="viewOperations" className="mvp3-view is-on ops">
      <h1>운영 관리</h1>
      <NoticeEditor processes={noticeProcesses} />
      <p className="mentor-muted">
        미처리 호출과 판정 변경 이력은 서버 기록입니다. 오류·사용 기록 수집과
        외부 푸시는 아직 지원하지 않습니다.
      </p>
      <div className="mentor-tabs" role="tablist">
        {TABS.map(([key, name]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-pressed={tab === key}
            onClick={() => setTab(key)}
          >
            {name}
            {key === 'calls' && pendingCalls.length
              ? ` ${pendingCalls.length}`
              : ''}
          </button>
        ))}
      </div>
      <div id="mentor-ops-content">{body}</div>
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </section>
  )
}

function Table({
  kind,
  head,
  empty,
  children,
}: {
  kind: 'calls' | 'history' | 'duty'
  head: string[]
  empty: string
  children: React.ReactNode
}) {
  const rows = Array.isArray(children)
    ? children.filter(Boolean)
    : children
      ? [children]
      : []
  return (
    <div className="mentor-table-wrap">
      <table className="mentor-table" data-kind={kind}>
        <thead>
          <tr>
            {head.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length ? (
            rows
          ) : (
            <tr>
              <td colSpan={head.length} className="mentor-muted">
                {empty}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

/** datetime-local 입력값(현지 시각) → ISO */
const localToIso = (v: string) => (v ? new Date(v).toISOString() : null)
/** 기본 종료: 7일 뒤 18:00 (현지) */
const defaultEnd = () => {
  const d = new Date()
  d.setDate(d.getDate() + 7)
  d.setHours(18, 0, 0, 0)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}
function NoticeEditor({ processes }: { processes?: ProcessOut[] }) {
  const { user } = useSession()
  const [board, setBoard] = useState<NoticeBoard | null | undefined>(undefined)
  const [audience, setAudience] = useState<NoticeAudience>(null)
  const [revision, setRevision] = useState(0)
  const [text, setText] = useState('')
  const [endsAt, setEndsAt] = useState(defaultEnd)
  const [noEnd, setNoEnd] = useState(false)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')
  const [unsupported, setUnsupported] = useState(false)
  const [showPast, setShowPast] = useState(false)
  useEffect(() => {
    const c = new AbortController()
    getNoticeBoard(c.signal)
      .then((next) => {
        if (!c.signal.aborted) setBoard(next)
      })
      .catch((e) => {
        if (c.signal.aborted) return
        setBoard(null)
        if (isUnsupported(e)) setUnsupported(true)
        else
          setMsg(e instanceof Error ? e.message : '공지를 불러오지 못했습니다.')
      })
    return () => c.abort()
  }, [revision])
  const active = board?.notices.filter(isActiveNotice) ?? []
  const past = board?.notices.filter((n) => !isActiveNotice(n)) ?? []
  const canWrite = user?.role === 'MANAGER' && !user.read_only
  const targetReady =
    audience === null ||
    (board?.scoped &&
      audience.length > 0 &&
      audience.every((id) => processes?.some((p) => p.process_id === id)))
  const canPost = Boolean(
    board &&
    canWrite &&
    targetReady &&
    text.trim() &&
    (noEnd || endsAt) &&
    !busy,
  )
  function retry() {
    setBoard(undefined)
    setUnsupported(false)
    setMsg('')
    setRevision((v) => v + 1)
  }
  async function post() {
    if (!board || !canPost) return
    setBusy(true)
    setMsg('')
    try {
      const n = await postBoardNotice(board.scoped, audience, {
        content: text.trim(),
        ends_at: noEnd ? null : localToIso(endsAt),
      })
      setBoard({
        ...board,
        notices: [
          n,
          ...board.notices.map((x) =>
            isActiveNotice(x) &&
            sameNoticeAudience(x.target_process_ids, n.target_process_ids)
              ? { ...x, closed_at: n.created_at }
              : x,
          ),
        ],
      })
      setRevision((v) => v + 1)
      setText('')
      setMsg(
        n.ends_at
          ? `공지를 올렸습니다. ${kst(n.ends_at).join(' ')} 까지 게시되고 그 뒤 자동으로 내려갑니다.`
          : '공지를 올렸습니다. 내리기 전까지 게시됩니다.',
      )
    } catch (e) {
      setMsg(
        audience !== null && isUnsupported(e)
          ? '공정별 공지 게시 기능은 서버 반영 전입니다.'
          : isUnsupported(e)
            ? '서버에 아직 없는 기능입니다 (전체 공지 API 요청 중).'
            : e instanceof Error
              ? e.message
              : '공지를 올리지 못했습니다.',
      )
    } finally {
      setBusy(false)
    }
  }
  async function close(n: BoardNotice) {
    if (!canWrite || busy) return
    setBusy(true)
    setMsg('')
    try {
      const next = await closeNotice(n.notice_id)
      setBoard(
        (b) =>
          b && {
            ...b,
            notices: b.notices.map((x) =>
              x.notice_id === next.notice_id
                ? { ...x, closed_at: next.closed_at }
                : x,
            ),
          },
      )
      setMsg('공지를 내렸습니다. 지난 공지 목록에 남습니다.')
    } catch (e) {
      setMsg(e instanceof Error ? e.message : '공지를 내리지 못했습니다.')
    } finally {
      setBusy(false)
    }
  }
  const period = (n: BoardNotice) =>
    `${kst(n.created_at).join(' ')} ~ ${
      n.closed_at
        ? kst(n.closed_at).join(' ') + ' (내림)'
        : n.ends_at
          ? kst(n.ends_at).join(' ')
          : '무기한'
    }`
  return (
    <section className="ops-notice" aria-labelledby="opsNoticeTitle">
      <div className="ops-notice-head">
        <h2 id="opsNoticeTitle">공지사항</h2>
        <span className="mentor-muted">
          {board === undefined
            ? '불러오는 중'
            : unsupported
              ? '서버 반영 전 (API 요청 중)'
              : board === null
                ? '조회 실패'
                : active.length
                  ? '게시 중'
                  : '게시 중인 공지 없음'}
        </span>
      </div>
      <p className="mentor-muted">
        작업자는 근무 시작 전 확인과 화면 위 알림에서 전체 공지와 담당 공정
        공지를 함께 확인합니다.
      </p>
      <p className="mentor-muted">
        작업자 언어로 자동 번역됩니다{' '}
        <small>
          (영어·인도네시아어·태국어 — 서버가 외부 번역 API 로 만들고, 실패하면
          원문만 보입니다)
        </small>
      </p>
      {active.map((current) => (
        <div className="ops-notice-current" key={current.notice_id}>
          <div>
            <strong>{noticeAudienceLabel(current.target_process_ids)}</strong> ·{' '}
            {current.created_by_name ?? '#' + current.created_by} ·{' '}
            {period(current)}
            <p translate="no">{current.content}</p>
          </div>
          <button
            type="button"
            disabled={busy || !canWrite}
            onClick={() => void close(current)}
          >
            지금 내리기
          </button>
        </div>
      ))}
      <fieldset
        className="ops-notice-audience"
        disabled={busy || !canWrite || board === undefined}
      >
        <legend>공지 대상</legend>
        <div className="ops-audience-options">
          <button
            type="button"
            aria-pressed={audience === null}
            onClick={() => setAudience(null)}
          >
            전체 작업자
          </button>
          <div
            className="ops-process-options"
            role="group"
            aria-label="대상 공정"
          >
            {processes?.map((p) => (
              <label key={p.process_id}>
                <input
                  type="checkbox"
                  checked={audience?.includes(p.process_id) ?? false}
                  onChange={(e) => {
                    const checked = e.currentTarget.checked
                    setAudience((ids) =>
                      checked
                        ? [...(ids ?? []), p.process_id]
                        : (ids ?? []).filter((id) => id !== p.process_id),
                    )
                  }}
                />
                <span>{`${p.code} 담당`}</span>
              </label>
            ))}
            {!processes?.length && (
              <span className="mentor-muted">
                {processes ? '공정 목록을 불러오지 못했습니다.' : '불러오는 중'}
              </span>
            )}
          </div>
        </div>
        {audience?.length === 0 && (
          <p className="ops-audience-hint" role="status">
            공지를 받을 공정을 선택해 주세요.
          </p>
        )}
      </fieldset>
      {board?.scoped === false && (
        <p className="mentor-muted">
          공정별 공지 게시 기능은 서버 반영 전입니다.
        </p>
      )}
      {board === null && (
        <button type="button" disabled={busy} onClick={retry}>
          다시 조회
        </button>
      )}
      {user?.read_only && (
        <p className="mentor-muted">
          읽기 전용 접속입니다. 내용을 바꿀 수 없습니다.
        </p>
      )}
      <textarea
        aria-label="공지 내용"
        value={text}
        maxLength={500}
        rows={3}
        placeholder="예) 10/23 RH 공정 와이어 교체 예정 — 오전 작업 전 토치 점검 바랍니다."
        onChange={(e) => setText(e.target.value)}
        disabled={busy || !canWrite || !board}
      />
      <div className="ops-notice-foot">
        <div className="ops-notice-period">
          <label>
            기한
            <input
              type="datetime-local"
              aria-label="게시 종료 일시"
              value={endsAt}
              disabled={noEnd || busy || !canWrite || !board}
              onChange={(e) => setEndsAt(e.target.value)}
            />
          </label>
          <label className="ops-notice-noend">
            <input
              type="checkbox"
              checked={noEnd}
              disabled={busy || !canWrite || !board}
              onChange={(e) => setNoEnd(e.target.checked)}
            />
            내리기 전까지(무기한)
          </label>
          <span className="mentor-muted">{text.length} / 500</span>
        </div>
        <button
          type="button"
          className="primary"
          disabled={!canPost}
          onClick={() => void post()}
        >
          {active.some((n) =>
            sameNoticeAudience(n.target_process_ids, audience),
          )
            ? '새 공지로 바꾸기'
            : '공지 올리기'}
        </button>
      </div>
      {msg && (
        <p className="mentor-muted" role="status">
          {msg}
        </p>
      )}
      {past.length > 0 && (
        <div className="ops-notice-past">
          <button
            type="button"
            aria-expanded={showPast}
            onClick={() => setShowPast((v) => !v)}
          >
            지난 공지 {past.length}건 {showPast ? '접기' : '보기'}
          </button>
          {showPast && (
            <ul>
              {past.map((n) => (
                <li key={n.notice_id}>
                  <span className="mentor-muted">
                    {noticeAudienceLabel(n.target_process_ids)} ·{' '}
                    {n.created_by_name ?? '#' + n.created_by} · {period(n)}
                  </span>
                  <p translate="no">{n.content}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  )
}
