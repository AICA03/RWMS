// 상단 바 톱니바퀴 → 설정 패널. 내 정보(읽기 전용) · 테마 · 언어 · 알림 소리 · 이전 근무 요약 팝업(작업자).
// 값은 settings.ts(localStorage)에 저장한다. 바깥 클릭·ESC 로 닫히고, Tab 은 패널 안에서 돈다.
import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { useNavigate } from 'react-router'
import { allowedLanguages } from '../settings/workerLanguages'
import { isUnsupported, updateMe } from '../api/inspections'
import type { SessionUser } from '../auth/session'
import {
  LANGUAGE_LABEL,
  languageName,
  updateSettings,
  useSettings,
  type FontSize,
  type Language,
  type Theme,
} from '../settings/settings'
import './SettingsPanel.css'

const FOCUSABLE =
  'button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex="0"]'

export function SettingsPanel({
  user,
  scopeText,
  onLogout,
  loggingOut,
}: {
  user: SessionUser
  /** '관리자 · 전체' 또는 'A라인 1·2공정' */
  scopeText: string
  onLogout: () => void
  loggingOut: boolean
}) {
  const settings = useSettings()
  const [open, setOpen] = useState(false)
  const [langNote, setLangNote] = useState('')
  const [askLogout, setAskLogout] = useState(false)
  const wrap = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLDivElement>(null)
  const id = useId()
  const manager = user.role === 'MANAGER'
  const navigate = useNavigate()

  // 바깥 클릭·ESC 로 닫기, 열릴 때 첫 조작 요소로 포커스
  useEffect(() => {
    if (!open) return
    const first = panel.current?.querySelector<HTMLElement>(FOCUSABLE)
    first?.focus()
    const onDown = (e: PointerEvent) => {
      if (!wrap.current?.contains(e.target as Node)) setOpen(false)
    }
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false)
        button.current?.focus()
      }
    }
    document.addEventListener('pointerdown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  // Tab 이 패널 밖으로 나가지 않게 돌린다
  function trapTab(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key !== 'Tab' || !panel.current) return
    const items = Array.from(
      panel.current.querySelectorAll<HTMLElement>(FOCUSABLE),
    )
    if (!items.length) return
    const first = items[0],
      last = items[items.length - 1]
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }

  async function changeLanguage(language: Language) {
    updateSettings({ language })
    setLangNote('')
    try {
      await updateMe({ language })
      setLangNote('계정에 저장했습니다. 화면 문구 번역은 준비 중입니다.')
    } catch (e) {
      setLangNote(
        isUnsupported(e)
          ? '이 브라우저에 저장했습니다. 계정 저장은 서버 반영 뒤에 됩니다. 화면 문구 번역은 준비 중입니다.'
          : '이 브라우저에만 저장했습니다. 화면 문구 번역은 준비 중입니다.',
      )
    }
  }

  return (
    <div className="sp" ref={wrap}>
      <button
        ref={button}
        type="button"
        className="sp-gear"
        aria-label="설정"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={id}
        // 관리자는 팝업 대신 설정 페이지로 간다
        onClick={() => (manager ? navigate('/settings') : setOpen((o) => !o))}
      >
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.7"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
        </svg>
      </button>
      {/* 터치 모니터 오조작 방지로 한 번 확인한다 */}
      <button
        type="button"
        className="sp-gear"
        aria-label="로그아웃"
        title="로그아웃"
        onClick={() => setAskLogout(true)}
        disabled={loggingOut}
      >
        <svg
          viewBox="0 0 24 24"
          width="22"
          height="22"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
          <path d="M16 17l5-5-5-5" />
          <path d="M21 12H9" />
        </svg>
      </button>
      {askLogout && (
        <div
          className="sp-confirm-backdrop"
          onClick={() => setAskLogout(false)}
          onKeyDown={(e) => e.key === 'Escape' && setAskLogout(false)}
        >
          <div
            className="sp-confirm"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby={id + '-lo'}
            onClick={(e) => e.stopPropagation()}
          >
            <h2 id={id + '-lo'}>로그아웃할까요?</h2>
            <p>로그인 화면으로 돌아갑니다.</p>
            <div className="sp-confirm-foot">
              <button
                type="button"
                autoFocus
                onClick={() => setAskLogout(false)}
              >
                취소
              </button>
              <button
                type="button"
                className="primary"
                disabled={loggingOut}
                onClick={onLogout}
              >
                로그아웃
              </button>
            </div>
          </div>
        </div>
      )}
      {open && (
        <div
          id={id}
          ref={panel}
          className="sp-panel"
          role="dialog"
          aria-label="설정"
          onKeyDown={trapTab}
        >
          <section className="sp-me" aria-label="내 정보">
            <strong>{user.name}</strong>
            <dl>
              <dt>사번</dt>
              <dd className="mono">{user.login_id}</dd>
              <dt>역할</dt>
              <dd>{manager ? '관리자' : '작업자'}</dd>
              <dt>담당</dt>
              <dd>
                {scopeText ||
                  (manager ? '전체 라인 · 전체 공정' : '담당 공정 없음')}
              </dd>
            </dl>
          </section>

          <Row title="테마" hint="다크가 기본입니다">
            <Choice<Theme>
              name="theme"
              value={settings.theme}
              options={[
                ['dark', '다크'],
                ['light', '라이트'],
              ]}
              onChange={(theme) => updateSettings({ theme })}
            />
          </Row>

          <Row title="언어" hint={langNote || '관리자가 허용한 언어만 보여요'}>
            <select
              aria-label="언어"
              value={settings.language}
              onChange={(e) => void changeLanguage(e.target.value as Language)}
            >
              {(
                (manager ? null : allowedLanguages(user.login_id)) ??
                (Object.keys(LANGUAGE_LABEL) as Language[])
              ).map((k) => (
                <option key={k} value={k}>
                  {languageName(k)}
                </option>
              ))}
            </select>
          </Row>

          <Row title="글자 크기" hint="모니터가 멀면 크게">
            <Choice<FontSize>
              name="fontSize"
              value={settings.fontSize}
              options={[
                ['small', '작게'],
                ['normal', '보통'],
                ['large', '크게'],
              ]}
              onChange={(fontSize) => updateSettings({ fontSize })}
            />
          </Row>

          <Row
            title="알림 소리"
            hint="새 결과 도착·관리자 호출 때 소리로 알립니다"
          >
            <Switch
              checked={settings.sound}
              label="알림 소리"
              onChange={(sound) => updateSettings({ sound })}
            />
          </Row>

          {!manager && (
            <Row
              title="이전 근무 요약 팝업"
              hint="로그인할 때 자동으로 띄웁니다. 팝업의 「오늘 하루 보지 않기」는 그날만 가립니다"
            >
              <Switch
                checked={settings.handoffPopup}
                label="이전 근무 요약 팝업"
                onChange={(handoffPopup) => updateSettings({ handoffPopup })}
              />
            </Row>
          )}
        </div>
      )}
    </div>
  )
}

function Row({
  title,
  hint,
  children,
}: {
  title: string
  hint: string
  children: React.ReactNode
}) {
  return (
    <section className="sp-row">
      <div className="sp-row-head">
        <h3>{title}</h3>
        {children}
      </div>
      <p>{hint}</p>
    </section>
  )
}

function Choice<T extends string>({
  name,
  value,
  options,
  onChange,
}: {
  name: string
  value: T
  options: [T, string][]
  onChange: (v: T) => void
}) {
  return (
    <div className="sp-choice" role="radiogroup" aria-label={name}>
      {options.map(([v, label]) => (
        <button
          key={v}
          type="button"
          role="radio"
          aria-checked={value === v}
          onClick={() => onChange(v)}
        >
          {label}
        </button>
      ))}
    </div>
  )
}

function Switch({
  checked,
  label,
  onChange,
}: {
  checked: boolean
  label: string
  onChange: (v: boolean) => void
}) {
  return (
    <button
      type="button"
      className="sp-switch"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={() => onChange(!checked)}
    >
      <span className="sp-knob" aria-hidden="true" />
      <span className="sp-switch-text">{checked ? '켬' : '끔'}</span>
    </button>
  )
}
