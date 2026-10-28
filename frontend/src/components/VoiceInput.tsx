// 조치 메모 음성 입력(STT). 버튼을 누르고 있는 동안 녹음하고, 떼면 서버(POST /api/stt)로 보내 글로 바꾼 뒤 onText 로 돌려준다.
// 결과는 메모 칸에 받아쓰기만 하고 저장은 기존 「저장하기」가 한다 — 오인식이 그대로 저장되지 않게.
// 서버 계약은 frontend/API_REQUESTS.md 6절. 서버에 아직 없으면(404/405) 브라우저 내장 음성 인식(Web Speech API)으로 대신하고,
// 그것도 없으면 안내만 띄운다.
import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../api/client'
import { isSttUnavailable, transcribeAudio } from '../api/inspections'
import './VoiceInput.css'

type Phase = 'idle' | 'recording' | 'transcribing' | 'done' | 'error'
const LABEL: Record<Phase, string> = {
  idle: '누르고 있는 동안 말하면 조치 메모에 받아 적습니다',
  recording: '기록 중입니다… 버튼을 떼면 끝납니다',
  transcribing: '변환 중입니다…',
  done: '받아 적었습니다. 내용을 확인한 뒤 저장하세요',
  error: '',
}
const MIN_MS = 1500 // 이보다 짧게 누르면 말이 거의 안 담겨 모델이 용어 힌트를 되울린다 (10-22 실측) — 보내지 않는다
const MAX_MS = 60_000
const now = () => Date.now()

type SpeechRecognitionLike = {
  lang: string
  interimResults: boolean
  onresult:
    | ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void)
    | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}
const speechApi = (): (new () => SpeechRecognitionLike) | null => {
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike
    webkitSpeechRecognition?: new () => SpeechRecognitionLike
  }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null
}

export function VoiceInput({
  disabled,
  hint,
  onText,
}: {
  disabled?: boolean
  /** 대기 중 안내 문구. 없으면 조치 메모용 기본 문구 */
  hint?: string
  /** 변환된 글. 호출한 쪽이 메모 뒤에 이어 붙인다 */
  onText: (text: string) => void
}) {
  const [phase, setPhase] = useState<Phase>('idle')
  const [message, setMessage] = useState('')
  const [seconds, setSeconds] = useState(0)
  const recorder = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const startedAt = useRef(0)
  const browserRec = useRef<SpeechRecognitionLike | null>(null)
  const browserText = useRef('')
  const timer = useRef<number>(0)
  const doneTimer = useRef<number>(0)

  useEffect(
    () => () => {
      window.clearInterval(timer.current)
      window.clearTimeout(doneTimer.current)
      recorder.current?.stream.getTracks().forEach((t) => t.stop())
      browserRec.current?.stop()
    },
    [],
  )
  const fail = (text: string) => {
    setPhase('error')
    setMessage(text)
  }
  const finish = (text: string) => {
    const t = text.trim()
    if (!t) {
      fail('들리는 말이 없었습니다. 다시 시도해 주세요.')
      return
    }
    onText(t)
    setPhase('done')
    window.clearTimeout(doneTimer.current)
    doneTimer.current = window.setTimeout(() => setPhase('idle'), 2500)
  }

  // ── 브라우저 내장 인식 (서버 STT 가 없을 때) ──
  const startBrowser = () => {
    const Api = speechApi()
    if (!Api) {
      fail(
        '이 브라우저는 음성 입력을 지원하지 않습니다. 크롬에서 열거나 STT 서버 연결이 필요합니다.',
      )
      return false
    }
    const rec = new Api()
    rec.lang = 'ko-KR'
    rec.interimResults = false
    browserText.current = ''
    rec.onresult = (e) => {
      browserText.current = Array.from(e.results)
        .map((r) => r[0]?.transcript ?? '')
        .join(' ')
    }
    rec.onerror = (e) =>
      fail(
        e.error === 'not-allowed'
          ? '마이크 사용이 차단되어 있습니다. 브라우저 주소창의 마이크 권한을 허용해 주세요.'
          : `음성 인식 실패 (${e.error})`,
      )
    rec.onend = () => {
      browserRec.current = null
      if (phaseRef.current === 'transcribing') finish(browserText.current)
    }
    browserRec.current = rec
    rec.start()
    return true
  }
  const phaseRef = useRef<Phase>('idle')
  useEffect(() => {
    phaseRef.current = phase
  }, [phase])

  async function start() {
    if (disabled || phase === 'recording' || phase === 'transcribing') return
    setMessage('')
    setSeconds(0)
    startedAt.current = now()
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mime = MediaRecorder.isTypeSupported('audio/webm')
        ? 'audio/webm'
        : ''
      const rec = new MediaRecorder(
        stream,
        mime ? { mimeType: mime } : undefined,
      )
      chunks.current = []
      rec.ondataavailable = (e) => {
        if (e.data.size) chunks.current.push(e.data)
      }
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop())
        const blob = new Blob(chunks.current, {
          type: rec.mimeType || 'audio/webm',
        })
        if (now() - startedAt.current < MIN_MS) {
          setPhase('idle')
          setMessage(
            '너무 짧게 눌렀습니다. 버튼을 1.5초 이상 누른 채로 한 문장을 말한 뒤 떼 주세요.',
          )
          return
        }
        setPhase('transcribing')
        try {
          const out = await transcribeAudio(blob)
          finish(out.text)
        } catch (e) {
          if (isSttUnavailable(e)) {
            // 서버 STT 가 없거나(404) 인식 키가 없다(503) — 다음부터는 브라우저 인식을 쓴다. 이번 녹음은 버린다
            fail(
              e instanceof ApiError && e.status === 503
                ? '서버 음성 인식이 설정되지 않았습니다. 다시 누르면 브라우저 내장 음성 인식을 사용합니다.'
                : 'STT 서버가 아직 없습니다. 다시 누르면 브라우저 내장 음성 인식을 사용합니다.',
            )
            useBrowser.current = true
          } else if (e instanceof ApiError && e.status === 413)
            fail('녹음이 너무 깁니다(5MB 초과). 짧게 나눠 말해 주세요.')
          else if (e instanceof ApiError && e.status === 415)
            fail(
              '이 브라우저의 녹음 형식을 서버가 받지 못합니다. 크롬에서 다시 시도해 주세요.',
            )
          else
            fail(
              `변환 실패${e instanceof ApiError ? ` (${e.status})` : ''}: ${e instanceof Error ? e.message : String(e)}`,
            )
        }
      }
      recorder.current = rec
      rec.start()
      setPhase('recording')
      timer.current = window.setInterval(() => {
        const s = Math.floor((now() - startedAt.current) / 1000)
        setSeconds(s)
        if (s * 1000 >= MAX_MS) stop()
      }, 250)
    } catch (e) {
      fail(
        e instanceof DOMException && e.name === 'NotAllowedError'
          ? '마이크 사용이 차단되어 있습니다. 브라우저 주소창의 마이크 권한을 허용해 주세요.'
          : '마이크를 열 수 없습니다. 연결 상태를 확인해 주세요.',
      )
    }
  }
  const useBrowser = useRef(false)
  async function startAny() {
    if (useBrowser.current) {
      if (startBrowser()) {
        setPhase('recording')
        startedAt.current = now()
        setSeconds(0)
        timer.current = window.setInterval(() => {
          const s = Math.floor((now() - startedAt.current) / 1000)
          setSeconds(s)
          if (s * 1000 >= MAX_MS) stop()
        }, 250)
      }
      return
    }
    await start()
  }
  function stop() {
    window.clearInterval(timer.current)
    if (phaseRef.current !== 'recording') return
    if (browserRec.current) {
      setPhase('transcribing')
      browserRec.current.stop()
      return
    }
    const rec = recorder.current
    if (rec && rec.state !== 'inactive') rec.stop()
  }

  const busy = phase === 'recording' || phase === 'transcribing'
  return (
    <div className={'vi vi-' + phase}>
      <button
        type="button"
        className="vi-btn"
        disabled={disabled || phase === 'transcribing'}
        aria-pressed={phase === 'recording'}
        aria-label={
          phase === 'recording' ? '녹음 중, 떼면 변환합니다' : '누르고 말하기'
        }
        onPointerDown={(e) => {
          e.preventDefault()
          e.currentTarget.setPointerCapture(e.pointerId)
          void startAny()
        }}
        onPointerUp={stop}
        onPointerCancel={stop}
        onKeyDown={(e) => {
          if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) {
            e.preventDefault()
            void startAny()
          }
        }}
        onKeyUp={(e) => {
          if (e.key === ' ' || e.key === 'Enter') stop()
        }}
      >
        {phase === 'transcribing' ? (
          <span className="vi-spin" aria-hidden="true" />
        ) : (
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            aria-hidden="true"
          >
            <rect x="9" y="3" width="6" height="11" rx="3" />
            <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
          </svg>
        )}
        {phase === 'recording'
          ? `기록 중 ${seconds}s`
          : phase === 'transcribing'
            ? '변환 중'
            : '누르고 말하기'}
      </button>
      <span className="vi-msg" role="status" aria-live="polite">
        {phase === 'error'
          ? message
          : message || (phase === 'idle' && hint) || LABEL[phase]}
        {busy && <span className="vi-dot" aria-hidden="true" />}
      </span>
    </div>
  )
}
