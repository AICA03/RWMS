// 근무 시작 전 확인 팝업(작업자). 자동 표시를 꺼도 설정에서 다시 열 수 있다.
// 로그인 직후 자동 표시는 설정과 「오늘 하루 다시 보지 않기」를 따른다.
// 데이터는 상단 알림과 같은 useTaskFeed 의 판정 목록(담당 공정 범위)이다.
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import {
  getCurrentNotices,
  noticeAudienceLabel,
  type BoardNotice,
} from '../api/noticeAudience'
import type { SessionUser } from '../auth/session'
import { NoticeText } from './NoticeText'
import { kst, md, queueOf } from '../pages/result-model'
import { useSettings } from '../settings/settings'
import type { Record_ } from '../pages/result-model'
import './HandoffSummary.css'

const todayKst = () =>
  new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
const hideKey = (loginId: string) => `fp-handoff-hide-${loginId}`
/** 로그인 직후 한 번만 — session.login() 이 sessionStorage 에 표시를 남긴다 */
export const JUST_LOGGED_IN = 'fp-just-logged-in'
/** 반복 결함을 세는 구간. 마지막 판정 시각부터 거슬러 이만큼 —
 *  날짜로 자르면 22~06시 야간 근무가 자정에서 둘로 나뉘어 반복을 놓친다 (11-23). 로그인 기록은 쓰지 않는다 */
const REPEAT_HOURS = 12
const atKst = (r: Record_) => Date.parse(`${r.date}T${r.time}:00+09:00`)
const topName = (r: Record_) =>
  [...r.probs].sort((a, b) => b[1] - a[1])[0]?.[0] ?? '결함'

export function HandoffSummary({
  user,
  records,
  scopeText,
  ready,
  manualOpen,
  onClose,
}: {
  user: SessionUser
  records: Record_[]
  scopeText: string
  ready: boolean
  manualOpen: boolean
  onClose: () => void
}) {
  const { handoffPopup } = useSettings()
  const navigate = useNavigate()
  // 로그인 직후인지는 마운트 때 한 번만 본다 (표시는 아래 효과에서 지운다)
  const [open, setOpen] = useState(() => {
    let justIn = false
    let hiddenToday = false
    try {
      justIn = sessionStorage.getItem(JUST_LOGGED_IN) === '1'
      hiddenToday = localStorage.getItem(hideKey(user.login_id)) === todayKst()
    } catch {
      /* 저장소를 못 쓰면 띄우지 않는다 */
    }
    return justIn && handoffPopup && !hiddenToday
  })
  const [hide, setHide] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    try {
      sessionStorage.removeItem(JUST_LOGGED_IN)
    } catch {
      /* 무시 */
    }
  }, [])
  const show = (open || manualOpen) && ready
  const [notices, setNotices] = useState<BoardNotice[]>([])
  useEffect(() => {
    if (!show) return
    const c = new AbortController()
    getCurrentNotices(user.process_ids, c.signal)
      .then((rows) => {
        if (!c.signal.aborted) setNotices(rows)
      })
      .catch(() => {})
    return () => c.abort()
  }, [show, user.process_ids])

  useEffect(() => {
    const d = dialog.current
    if (!d) return
    if (show && !d.open) d.showModal()
    if (!show && d.open) d.close()
  }, [show])

  function close() {
    if (hide) {
      try {
        localStorage.setItem(hideKey(user.login_id), todayKst())
      } catch {
        /* 무시 */
      }
    }
    dialog.current?.close()
    setOpen(false)
    setHide(false)
    setExpanded(false)
    setNotices([])
    onClose()
  }
  if (!show) return null

  const lastRec = records.reduce<Record_ | null>(
    (a, r) => (!a || atKst(r) > atKst(a) ? r : a),
    null,
  )
  const lastAt = lastRec ? atKst(lastRec) : 0
  const recent = records.filter(
    (r) => atKst(r) > lastAt - REPEAT_HOURS * 3600_000,
  )
  const firstRec = recent.reduce<Record_ | null>(
    (a, r) => (!a || atKst(r) < atKst(a) ? r : a),
    null,
  )
  const stamp = (r: Record_) => `${md(r.date)} ${r.time}`
  const range =
    lastRec && firstRec ? `${stamp(firstRec)} ~ ${stamp(lastRec)}` : ''
  const remain = queueOf(records, false)
  const visible = expanded ? remain : remain.slice(0, 3)
  const calls = records.filter((r) => r.call && !r.call.completed_at)
  const cnt: Record<string, number> = {}
  recent
    .filter((r) => r.st !== 'ok')
    .forEach((r) => (cnt[topName(r)] = (cnt[topName(r)] || 0) + 1))
  const rep = Object.entries(cnt)
    .filter(([, n]) => n >= 2)
    .sort((a, b) => b[1] - a[1])
  const notes = records
    .filter((r) => r.memo && r.memo.text && r.memo.text !== '(메모 없음)')
    .sort((a, b) => (b.date + b.time).localeCompare(a.date + a.time))
    .slice(0, 2)

  return (
    <dialog
      ref={dialog}
      className="ho"
      aria-labelledby="handoffTitle"
      onClose={close}
      onCancel={close}
    >
      <div className="ho-body">
        {notices.map((notice) => (
          <section className="ho-notice" key={notice.notice_id}>
            <strong>
              {noticeAudienceLabel(notice.target_process_ids)}
              {notice.target_process_ids && (
                <>
                  {' '}
                  · <span>공정 공지</span>
                </>
              )}
            </strong>
            <NoticeText notice={notice} />
            <small>
              {notice.created_by_name ?? '관리자'} ·{' '}
              {kst(notice.created_at).join(' ')}
              {notice.ends_at ? ` · ${kst(notice.ends_at).join(' ')} 까지` : ''}
            </small>
          </section>
        ))}
        <header className="ho-head">
          <div>
            <h2 id="handoffTitle">근무 시작 전 확인</h2>
            <p>{scopeText || '담당 공정'}</p>
            <p>담당 공정의 미완료 작업과 최근 결함을 확인하세요.</p>
          </div>
          <button
            type="button"
            className="ho-close"
            aria-label="닫기"
            onClick={close}
          >
            <svg
              width="22"
              height="22"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              aria-hidden="true"
            >
              <path d="M5 5l14 14M19 5L5 19" />
            </svg>
          </button>
        </header>
        <div className="ho-metrics">
          <div className="ho-metric">
            <div className="ho-metric-top">
              <h3>처리 필요 작업</h3>
              <strong>{`${remain.length}건`}</strong>
            </div>
            <p>전체 미완료 기준</p>
          </div>
          <div className="ho-metric">
            <div className="ho-metric-top">
              <h3>반복된 결함 유형</h3>
              <strong>{`${rep.length}종`}</strong>
            </div>
            <p>{range ? `${range} 기록 기준` : '아직 판정 기록이 없습니다.'}</p>
            <p>
              {rep.length
                ? rep.map(([name]) => (
                    <span className="ho-type" key={name}>
                      {name}
                    </span>
                  ))
                : '반복된 유형 없음'}
            </p>
          </div>
        </div>
        <section className="ho-section">
          <div className="ho-section-head">
            <div>
              <h3>처리 필요 작업</h3>
              <p>오래된 작업부터 표시합니다.</p>
            </div>
            <span className="ho-count">{`전체 ${remain.length}건`}</span>
          </div>
          <div className="ho-list" id="handoffTasks">
            {remain.length ? (
              visible.map((r) => (
                <div key={r.id} className="ho-row">
                  <div>
                    <strong>
                      {r.code} · {r.model === 'hold' ? '판단 보류' : topName(r)}
                    </strong>
                    <p>
                      {r.where} · {r.date} {r.time}
                    </p>
                    <p>
                      {r.model === 'hold'
                        ? '판정을 확인하고 조치 결과를 남겨 주세요.'
                        : '결함 판정 뒤 조치가 기록되지 않았습니다.'}
                    </p>
                  </div>
                  <div className="ho-actions">
                    <span
                      className={
                        'ho-state' + (r.model === 'hold' ? ' hold' : '')
                      }
                    >
                      {r.model === 'hold' ? '확인 필요' : '조치 필요'}
                    </span>
                    <button
                      type="button"
                      className="mvp3-btn"
                      onClick={() => {
                        close()
                        navigate('/result?inspection_id=' + r.code)
                      }}
                    >
                      작업 열기
                    </button>
                  </div>
                </div>
              ))
            ) : (
              <div className="ho-row">
                <p>처리할 미완료 작업이 없습니다.</p>
              </div>
            )}
          </div>
          {remain.length > 3 && (
            <button
              type="button"
              className="mvp3-btn ho-more"
              aria-expanded={expanded}
              aria-controls="handoffTasks"
              onClick={() => setExpanded((value) => !value)}
            >
              {expanded ? '목록 접기' : `전체 ${remain.length}건 보기`}
            </button>
          )}
        </section>
        <section className="ho-section">
          <h3>반복된 결함 유형</h3>
          {rep.length ? (
            <>
              <p>마지막 기록부터 12시간 · 같은 유형 2건 이상</p>
              {rep.map(([name, n]) => (
                <div key={name} className="ho-issue">
                  <strong>{`${name} 반복 발생`}</strong>
                  <p>{`${range}에 ${n}건 확인`}</p>
                </div>
              ))}
            </>
          ) : (
            <p>
              {range
                ? '마지막 기록부터 12시간 안에 2건 이상 반복된 결함 유형이 없습니다.'
                : '아직 판정 기록이 없습니다.'}
            </p>
          )}
        </section>
        <section className="ho-section">
          <h3>관리자 확인·메모 전달</h3>
          <p>
            미처리 관리자 호출 {calls.length}건
            {calls.length ? ' · ' + calls.map((r) => r.code).join(', ') : ''}
          </p>
          {notes.length ? (
            notes.map((r) => (
              <p key={r.id}>
                <strong>{r.code}</strong> · {r.memo!.text}
              </p>
            ))
          ) : (
            <p>남겨진 조치 메모가 없습니다.</p>
          )}
        </section>
      </div>
      <footer className="ho-foot">
        <label>
          <input
            type="checkbox"
            checked={hide}
            onChange={(e) => setHide(e.target.checked)}
          />
          오늘 하루 다시 보지 않기
        </label>
        <button type="button" className="mvp3-btn" onClick={close}>
          닫기
        </button>
      </footer>
    </dialog>
  )
}
