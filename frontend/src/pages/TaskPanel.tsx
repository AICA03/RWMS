// 상단 TASK 종(알림) 패널. reference-v43.html 의 #notify 를 선언형 React 로 옮기고 실제 API 에 연결했다.
// 작업자: 담당 공정 TASK(결함·판단 보류) 목록 + 「확인」(PATCH /api/tasks/{id}/acknowledge, FR-25)
// 관리자: 관리자 호출 목록 + 「확인」(PATCH /api/calls/{id}/seen, FR-27)
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import type { CallOut } from '../api/inspections'
import { ApiError } from '../api/client'
import type { SessionUser } from '../auth/session'
import {
  callRequester,
  kst,
  md,
  MODEL_LABEL,
  type Record_,
} from './result-model'
import { taskState, type TaskFeed } from './taskFeed'
import './TaskPanel.css'

export function TaskPanel({
  user,
  feed,
  close,
}: {
  user: SessionUser
  feed: TaskFeed
  close: () => void
}) {
  const navigate = useNavigate()
  const [msg, setMsg] = useState('')
  useEffect(() => {
    const handle = (e: MouseEvent) => {
      if (e.target instanceof Element && !e.target.closest('#notify,#bell'))
        close()
    }
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
    }
    document.addEventListener('click', handle)
    document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('click', handle)
      document.removeEventListener('keydown', key)
    }
  }, [close])
  const go = (r: Record_, callId?: number) => {
    close()
    navigate(
      '/result?inspection_id=' +
        encodeURIComponent(r.code) +
        (callId ? '&call_id=' + callId : ''),
    )
  }
  const fail = (e: unknown, what: string) =>
    setMsg(
      `${what} 실패${e instanceof ApiError ? ` (${e.status})` : ''}: ${e instanceof Error ? e.message : String(e)}`,
    )
  const manager = user.role === 'MANAGER'

  let head = ''
  let body: React.ReactNode
  if (!manager) {
    const tasks = feed.records.filter((r) => r.model !== 'ok')
    const fresh = tasks.filter((r) => taskState(r) === '새 알림')
    const open = tasks.filter((r) => !r.memo).sort((a, b) => a.id - b.id)
    const done = tasks.filter((r) => r.memo)
    head = `미처리 ${open.length} · 새 알림 ${fresh.length}`
    const groups: [string, Record_[]][] = [
      ['미완료 작업', open],
      ['조치 완료', done],
    ]
    body = groups.some(([, g]) => g.length) ? (
      groups
        .filter(([, g]) => g.length)
        .map(([title, g]) => (
          <div key={title}>
            <div className={'tp-head' + (title === '미완료 작업' ? ' ng' : '')}>
              {title} {g.length}건
            </div>
            {g.map((r) => {
              const st = taskState(r)
              const top = r.probs[0]
              return (
                <div
                  key={r.id}
                  className={'tp-row ' + r.st + (r.memo ? ' dim' : ' live')}
                  role="button"
                  tabIndex={0}
                  onClick={() => go(r)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault()
                      go(r)
                    }
                  }}
                >
                  <span className="dot" />
                  <div className="body">
                    <div>
                      <strong>{MODEL_LABEL[r.st]}</strong>{' '}
                      <span className="mono code">{r.code}</span>
                    </div>
                    <div className="sub">
                      {r.where} ·{' '}
                      {r.st === 'hold'
                        ? `기준 초과 ${r.over}건`
                        : `${top[0]} ${top[1]}%`}
                    </div>
                    {!r.memo && <div className="origin">{st}</div>}
                  </div>
                  <span className="mono time">
                    {md(r.date)} {r.time}
                  </span>
                  {st === '새 알림' && r.task ? (
                    <button
                      type="button"
                      className="tp-ack"
                      title="확인 처리 (되돌릴 수 없음)"
                      onClick={(e) => {
                        e.stopPropagation()
                        feed
                          .acknowledge(r.task!)
                          .catch((err) => fail(err, '확인 처리'))
                      }}
                    >
                      확인
                    </button>
                  ) : (
                    <span className="state">
                      {r.memo
                        ? '조치 완료'
                        : '확인 ' +
                          (r.task?.acknowledged_by
                            ? (
                                feed.users[r.task.acknowledged_by] ||
                                `#${r.task.acknowledged_by}`
                              ).split(' ')[0]
                            : '')}
                    </span>
                  )}
                </div>
              )
            })}
          </div>
        ))
    ) : (
      <div className="tp-empty">담당 공정에 TASK 없음</div>
    )
  } else {
    const calls = [...feed.calls].sort((a, b) =>
      a.requested_at < b.requested_at ? 1 : -1,
    )
    const fresh = calls.filter((c) => !c.seen_at && !c.completed_at)
    const open = calls.filter((c) => !c.completed_at)
    head = `미처리 ${open.length} · 새 알림 ${fresh.length}`
    const groups: [string, CallOut[]][] = [
      ['요청됨', fresh],
      ['확인됨', open.filter((c) => !!c.seen_at)],
      ['호출 완료', calls.filter((c) => !!c.completed_at)],
    ]
    const recordOf = (c: CallOut) =>
      c.inspection_id === null
        ? undefined
        : feed.records.find((r) => r.id === c.inspection_id)
    body = groups.some(([, g]) => g.length) ? (
      groups
        .filter(([, g]) => g.length)
        .map(([title, g]) => (
          <div key={title}>
            <div className="call-notify-heading">
              {title} {g.length}건
            </div>
            {g.map((c) => {
              const r = recordOf(c)
              return (
                <div
                  key={c.call_id}
                  className={
                    'call-notify-row' + (title === '요청됨' ? ' is-new' : '')
                  }
                >
                  <button
                    type="button"
                    className="call-notify-link"
                    disabled={!r}
                    onClick={() => r && go(r, c.call_id)}
                  >
                    <span className="call-notify-dot" />
                    <span>
                      <strong>
                        관리자 호출 {r ? r.code : `#${c.call_id}`}
                      </strong>
                      <small>
                        {r ? r.where : `공정 ${c.process_id}`} ·{' '}
                        {callRequester(c, feed.users)}
                      </small>
                      {c.reason && <small>{c.reason}</small>}
                    </span>
                    <time>{kst(c.requested_at).join(' ').slice(5)}</time>
                  </button>
                  {title === '요청됨' ? (
                    <button
                      type="button"
                      className="call-ack"
                      onClick={() =>
                        feed.seen(c).catch((err) => fail(err, '호출 확인'))
                      }
                    >
                      확인
                    </button>
                  ) : (
                    <span className="call-notify-state">
                      {c.completed_at ? '호출 완료' : '확인됨'}
                    </span>
                  )}
                </div>
              )
            })}
          </div>
        ))
    ) : (
      <div className="admin-empty tp-empty">호출 요청이 없습니다.</div>
    )
  }

  return (
    <div id="notify" className="on">
      <div className="tp-title">
        <span>
          TASK <span className="tp-count">{head}</span>
        </span>
      </div>
      <div id="nfBody">
        {feed.error ? (
          <p className="tp-empty" role="alert">
            {feed.error}
          </p>
        ) : (
          body
        )}
        {msg && (
          <p className="tp-empty" role="alert">
            {msg}
          </p>
        )}
      </div>
      {!manager && (
        <button
          type="button"
          id="nfAll"
          className="tp-all"
          onClick={() => {
            close()
            navigate('/history')
          }}
        >
          판정 이력 전체 보기
        </button>
      )}
    </div>
  )
}
