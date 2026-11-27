import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import type { CallOut } from '../api/inspections'
import { callDefect, kst } from '../pages/result-model'
import './AdminCallPopup.css'

export function AdminCallPopup({
  call,
  processName,
  requester,
  dismiss,
}: {
  call: CallOut
  processName: string
  requester: string
  dismiss: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = dialog.current
    el?.showModal()
    return () => el?.close()
  }, [])
  return (
    <dialog
      ref={dialog}
      id="ovArrive"
      className="call"
      role="alertdialog"
      aria-labelledby="arTitle"
      aria-describedby={call.reason ? 'arReason' : 'arNote'}
      onCancel={(e) => {
        e.preventDefault()
        dismiss()
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) dismiss()
      }}
    >
      <div className="box">
        <div className="hz-head">
          <i aria-hidden="true">⚠</i>
          <b id="arTitle">관리자 호출</b>
          <span id="arTime">{kst(call.requested_at)[1]} 호출</span>
          <button
            type="button"
            className="ar-close"
            aria-label="닫기"
            onClick={dismiss}
          >
            ×
          </button>
        </div>
        <div className="hz-body">
          <div className="hz-row">
            <span>작업</span>
            <span className="mono">
              {call.inspection_id === null
                ? '작업 없음'
                : `W-${call.inspection_id}`}
            </span>
          </div>
          <div className="hz-row">
            <span>공정</span>
            <strong>
              {processName}
              {call.bead_no != null && (
                <>
                  {' '}
                  · 비드 {call.bead_no} · {callDefect(call)}
                </>
              )}
            </strong>
          </div>
          <div className="hz-row">
            <span>호출자</span>
            <span>{requester}</span>
          </div>
          {call.reason && (
            <div className="hz-row">
              <span>호출 사유</span>
              <strong id="arReason">{call.reason}</strong>
            </div>
          )}
          <div id="arNote">
            호출 목록에 추가됨 · 종 알림에서 「확인」으로 접수합니다
          </div>
        </div>
        <div className="hz-foot">
          <button type="button" onClick={dismiss}>
            나중에
          </button>
          {call.inspection_id !== null && (
            <Link
              className="go"
              to={`/result?inspection_id=W-${call.inspection_id}&call_id=${call.call_id}`}
              onClick={dismiss}
            >
              분석 결과 →
            </Link>
          )}
        </div>
      </div>
    </dialog>
  )
}
