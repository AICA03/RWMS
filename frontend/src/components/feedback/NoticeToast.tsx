import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import type { Notice } from './useNotice'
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
  useEffect(() => {
    close.current = onClose
  }, [onClose])
  useEffect(() => {
    if (!notice) return
    const element = ref.current
    element?.showPopover?.()
    const timer = window.setTimeout(() => close.current(), 2000)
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
    >
      <div
        role={notice.tone === 'error' ? 'alert' : 'status'}
        aria-live={notice.tone === 'error' ? 'assertive' : 'polite'}
        aria-atomic="true"
      >
        {notice.message}
      </div>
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
