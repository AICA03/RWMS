// 이미 로그인한 작업자도 새 공지를 받도록 30초마다 담당 공지와 전체 공지를 함께 읽는다.
import { useEffect, useRef, useState } from 'react'
import {
  getCurrentNotices,
  isActiveNotice,
  noticeAudienceLabel,
  type BoardNotice,
} from '../api/noticeAudience'
import type { SessionUser } from '../auth/session'
import { kst } from '../pages/result-model'
import { NoticeText } from './NoticeText'
import { playAlert } from '../settings/alertSound'
import './NoticeBanner.css'

const POLL_MS = 30_000
const seenKey = (loginId: string, id: number) =>
  `fp-notice-seen:${loginId}:${id}`
const wasSeen = (loginId: string, id: number) => {
  try {
    return localStorage.getItem(seenKey(loginId, id)) === '1'
  } catch {
    return false
  }
}

export function NoticeBanner({ user }: { user: SessionUser }) {
  const [notices, setNotices] = useState<BoardNotice[]>([])
  const [dismissed, setDismissed] = useState<Set<number>>(() => new Set())
  const announced = useRef(new Set<number>())

  useEffect(() => {
    const c = new AbortController()
    const tick = () =>
      getCurrentNotices(user.process_ids, c.signal)
        .then((rows) => {
          if (!c.signal.aborted) setNotices(rows)
        })
        .catch(() => {
          /* 서버에 없거나 잠시 실패 — 다음 주기에 다시 */
        })
    void tick()
    const timer = window.setInterval(tick, POLL_MS)
    return () => {
      window.clearInterval(timer)
      c.abort()
    }
  }, [user.process_ids])

  const visible = notices.filter(
    (n) =>
      isActiveNotice(n) &&
      !dismissed.has(n.notice_id) &&
      !wasSeen(user.login_id, n.notice_id),
  )
  useEffect(() => {
    if (visible.some((n) => !announced.current.has(n.notice_id))) {
      visible.forEach((n) => announced.current.add(n.notice_id))
      playAlert('alert')
    }
  }, [visible])

  function confirm(id: number) {
    try {
      localStorage.setItem(seenKey(user.login_id, id), '1')
    } catch {
      /* 무시 */
    }
    setDismissed((previous) => new Set(previous).add(id))
  }
  return visible.map((notice) => (
    <div className="nb" role="status" aria-live="polite" key={notice.notice_id}>
      <div className="nb-body">
        <strong>
          {notice.target_process_ids === null ? (
            '새 전체 공지'
          ) : (
            <>
              {noticeAudienceLabel(notice.target_process_ids)} ·{' '}
              <span>공정 공지</span>
            </>
          )}
        </strong>
        <NoticeText notice={notice} />
        <small>
          {notice.created_by_name ?? '관리자'} ·{' '}
          {kst(notice.created_at).join(' ')}
          {notice.ends_at ? ` · ${kst(notice.ends_at).join(' ')} 까지` : ''}
        </small>
      </div>
      <button type="button" onClick={() => confirm(notice.notice_id)}>
        확인
      </button>
    </div>
  ))
}
