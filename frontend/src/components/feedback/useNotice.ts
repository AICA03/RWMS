import { useCallback, useRef, useState } from 'react'
export type NoticeTone = 'info' | 'success' | 'warning' | 'error'
/** action 이 있으면 내용을 누를 때 실행하고(예: 새 판정으로 이동), 더 오래 떠 있는다. X 는 닫기만 */
export type NoticeAction = { onClick: () => void; hint?: string }
export type Notice = {
  id: number
  message: string
  tone: NoticeTone
  action?: NoticeAction
  sound?: 'ok' | 'alert'
}

export function useNotice() {
  const [notice, setNotice] = useState<Notice | null>(null)
  const sequence = useRef(0)
  const notify = useCallback(
    (
      message: string,
      tone: NoticeTone = 'info',
      action?: NoticeAction,
      sound?: Notice['sound'],
    ) => {
      setNotice(
        message
          ? { id: ++sequence.current, message, tone, action, sound }
          : null,
      )
    },
    [],
  )
  return [notice, notify] as const
}
