import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import type { Notice } from './useNotice'
import { playAlert } from '../../settings/alertSound'
import './notice.css'

export function NoticeToast({
  notice,
  onClose,
}: {
  notice: Notice | null
  onClose: () => void
}) {
  const ref = useRef<HTMLDivElement>(null)
  const close = useRef(onClose)
  const sounded = useRef<number | null>(null)
  useEffect(() => {
    close.current = onClose
  }, [onClose])
  useEffect(() => {
    if (!notice) return
    const element = ref.current
    element?.showPopover?.()
    // 소리를 별도 폴링에 맡기지 않고 실제 팝업 표시와 함께 낸다.
    if (element && notice.sound && sounded.current !== notice.id) {
      sounded.current = notice.id
      playAlert(notice.sound)
    }
    // 누를 수 있는 알림(새 판정 도착)은 읽고 누를 시간을 더 준다
    const timer = window.setTimeout(
      () => close.current(),
      notice.action ? 6000 : 2000,
    )
    return () => {
      window.clearTimeout(timer)
      if (element?.matches(':popover-open')) element.hidePopover()
    }
  }, [notice])
  if (!notice) return null
  return createPortal(
    <div
      ref={ref}
      popover="manual"
      className="react-notice"
      data-tone={notice.tone}
      data-action={notice.action ? '' : undefined}
    >
      {notice.action ? (
        <button
          type="button"
          className="react-notice-go"
          onClick={() => {
            notice.action?.onClick()
            onClose()
          }}
        >
          <span role="status" aria-live="polite" aria-atomic="true">
            {notice.message}
          </span>
          <small>{notice.action.hint ?? '눌러서 보기'}</small>
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            aria-hidden="true"
          >
            <path d="m9 6 6 6-6 6" />
          </svg>
        </button>
      ) : (
        <div
          role={notice.tone === 'error' ? 'alert' : 'status'}
          aria-live={notice.tone === 'error' ? 'assertive' : 'polite'}
          aria-atomic="true"
        >
          {notice.message}
        </div>
      )}
      <button type="button" aria-label="알림 닫기" onClick={onClose}>
        <svg
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          aria-hidden="true"
        >
          <path d="m6 6 12 12M18 6 6 18" />
        </svg>
      </button>
    </div>,
    document.body,
  )
}
