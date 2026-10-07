import { useCallback, useRef, useState } from 'react'
export type NoticeTone = 'info' | 'success' | 'warning' | 'error'
export type Notice = { id: number; message: string; tone: NoticeTone }

export function useNotice() {
  const [notice, setNotice] = useState<Notice | null>(null)
  const sequence = useRef(0)
  const notify = useCallback((message: string, tone: NoticeTone = 'info') => {
    setNotice(message ? { id: ++sequence.current, message, tone } : null)
  }, [])
  return [notice, notify] as const
}
