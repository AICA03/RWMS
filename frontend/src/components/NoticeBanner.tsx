// 새 전체 공지 띠(작업자). 이미 로그인해 있는 작업자도 관리자가 올린 공지를 놓치지 않게,
// 게시 중인 공지(GET /api/notices/current)를 30초마다 읽어 아직 확인하지 않은 공지면 화면 위에 띄우고 알림음을 낸다.
// 「확인」은 이 브라우저(localStorage)에만 기억한다 — 서버 읽음 처리는 두지 않았다 (API_REQUESTS.md 8절).
import { useEffect, useRef, useState } from 'react'
import { getCurrentNotice, type NoticeOut } from '../api/inspections'
import { kst } from '../pages/result-model'
import { NoticeText } from './NoticeText'
import { playAlert } from '../settings/alertSound'
import './NoticeBanner.css'

const POLL_MS = 30_000
const SEEN_KEY = 'fp-notice-seen'
const seenId = () => {
  try {
    return Number(localStorage.getItem(SEEN_KEY) || 0)
  } catch {
    return 0
  }
}

export function NoticeBanner() {
  const [notice, setNotice] = useState<NoticeOut | null>(null)
  const [dismissed, setDismissed] = useState(seenId)
  const announced = useRef(0)

  useEffect(() => {
    const c = new AbortController()
    const tick = () =>
      getCurrentNotice(c.signal)
        .then((n) => {
          if (!c.signal.aborted) setNotice(n)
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
  }, [])

  const show = notice && notice.notice_id > dismissed
  // 새 공지를 처음 띄울 때 한 번 소리 (설정 「알림 소리」를 따른다)
  useEffect(() => {
    if (show && notice && announced.current !== notice.notice_id) {
      announced.current = notice.notice_id
      playAlert('alert')
    }
  }, [show, notice])

  if (!show || !notice) return null
  function confirm() {
    try {
      localStorage.setItem(SEEN_KEY, String(notice!.notice_id))
    } catch {
      /* 무시 */
    }
    setDismissed(notice!.notice_id)
  }
  return (
    <div className="nb" role="status" aria-live="polite">
      <div className="nb-body">
        <strong>새 전체 공지</strong>
        <NoticeText notice={notice} />
        <small>
          {notice.created_by_name ?? '관리자'} ·{' '}
          {kst(notice.created_at).join(' ')}
          {notice.ends_at ? ` · ${kst(notice.ends_at).join(' ')} 까지` : ''}
        </small>
      </div>
      <button type="button" onClick={confirm}>
        확인
      </button>
    </div>
  )
}
