// 사용자 설정(상단 바 톱니바퀴). 이 브라우저(localStorage)에 저장하고, 화면은 useSettings() 로 읽는다.
// 서버에 저장하는 값은 아직 없다 — 언어만 PATCH /api/users/me 로 보내 본다(frontend/API_REQUESTS.md 7절 요청).
import { useSyncExternalStore } from 'react'

export type Theme = 'dark' | 'light'
export type Language = 'ko' | 'en' | 'id' | 'th' | 'km' | 'si'
export type FontSize = 'small' | 'normal' | 'large'
export type Settings = {
  /** 화면 테마. 다크가 기본 */
  theme: Theme
  /** 화면 언어. 문구 전환은 i18n/domI18n.ts 가 한다 */
  language: Language
  /** 새 결과 도착·관리자 호출 알림음 */
  sound: boolean
  /** 로그인할 때 이전 근무 요약 팝업 자동 표시 */
  handoffPopup: boolean
  /** 화면 전체 글자 크기 (html font-size) */
  fontSize: FontSize
}
export const DEFAULT_SETTINGS: Settings = {
  theme: 'dark',
  language: 'ko',
  sound: true,
  handoffPopup: true,
  fontSize: 'normal',
}
// 현장 작업자 구성에 맞춘 목록 (10-22 사용자 확정): 영어·인도네시아·태국·캄보디아(크메르)·스리랑카(싱할라)
export const LANGUAGE_LABEL: Record<Language, string> = {
  ko: '한국어',
  en: 'English',
  id: 'Bahasa Indonesia',
  th: 'ไทย',
  km: 'ខ្មែរ',
  si: 'සිංහල',
}
export const LANGUAGES = Object.keys(LANGUAGE_LABEL) as Language[]
// 현지어를 못 읽는 관리자용 영어 이름 (English 는 그대로)
export const LANGUAGE_EN: Record<Language, string> = {
  ko: 'Korean',
  en: '',
  id: 'Indonesian',
  th: 'Thai',
  km: 'Khmer',
  si: 'Sinhala',
}
// <option> 처럼 글자만 넣을 수 있는 곳용: 'ไทย (Thai)'
export function languageName(k: Language) {
  return LANGUAGE_EN[k]
    ? `${LANGUAGE_LABEL[k]} (${LANGUAGE_EN[k]})`
    : LANGUAGE_LABEL[k]
}
const KEY = 'fp-settings'
// 글자 크기는 사번마다 따로 기억한다 (fp-font.<사번>). 로그인 전엔 fp-font
let fontUser = ''
const fontKey = () => (fontUser ? `fp-font.${fontUser}` : 'fp-font')
function readFont(): FontSize {
  try {
    const v = localStorage.getItem(fontKey())
    return v === 'small' || v === 'large' ? v : 'normal'
  } catch {
    return 'normal'
  }
}

function read(): Settings {
  try {
    const raw = localStorage.getItem(KEY)
    if (!raw) return { ...DEFAULT_SETTINGS, fontSize: readFont() }
    const v = JSON.parse(raw) as Partial<Settings>
    return {
      theme: v.theme === 'light' ? 'light' : 'dark',
      language: LANGUAGES.includes(v.language as Language)
        ? (v.language as Language)
        : 'ko',
      sound: v.sound !== false,
      handoffPopup: v.handoffPopup !== false,
      fontSize: readFont(),
    }
  } catch {
    return { ...DEFAULT_SETTINGS, fontSize: readFont() }
  }
}

let current: Settings = read()
const listeners = new Set<() => void>()
const subscribe = (fn: () => void) => {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}
export const getSettings = () => current
export function useSettings(): Settings {
  return useSyncExternalStore(subscribe, getSettings, () => DEFAULT_SETTINGS)
}
export function updateSettings(patch: Partial<Settings>) {
  current = { ...current, ...patch }
  try {
    localStorage.setItem(KEY, JSON.stringify(current))
    if (patch.fontSize) localStorage.setItem(fontKey(), patch.fontSize)
  } catch {
    /* 비공개 창 등 저장이 막혀도 이번 세션 동안은 적용된다 */
  }
  applyTheme(current.theme)
  applyFontSize(current.fontSize)
  listeners.forEach((fn) => fn())
}
/** <html data-theme> 로 테마를 건다. index.html 의 인라인 스크립트가 첫 그리기 전에 같은 일을 한다 */
export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme
}
// 작게 87.5% · 보통 · 크게 112.5%. px 로 박힌 글자도 같이 커지도록 <html> 전체를 zoom 한다.
// zoom 이 걸리면 100vh·100vw 도 같이 커지므로 CSS 에서는 calc(100vh / var(--pz, 1)) 로 나눠 쓴다
const FONT_ZOOM: Record<FontSize, string> = {
  small: '0.875',
  normal: '',
  large: '1.125',
}
export function applyFontSize(size: FontSize) {
  const root = document.documentElement
  root.style.zoom = FONT_ZOOM[size]
  root.style.setProperty('--pz', FONT_ZOOM[size] || '1')
}
/** 로그인·로그아웃 때 session.ts 가 부른다 — 그 사번의 글자 크기로 바꾼다 */
export function setFontUser(loginId: string | null) {
  if ((loginId ?? '') === fontUser) return
  fontUser = loginId ?? ''
  current = { ...current, fontSize: readFont() }
  applyFontSize(current.fontSize)
  listeners.forEach((fn) => fn())
}
applyTheme(current.theme)
applyFontSize(current.fontSize)

// 다른 탭에서 바꾼 설정도 따라간다
window.addEventListener('storage', (e) => {
  if (e.key !== KEY && e.key !== fontKey()) return
  // 언어는 사번별(i18n/domI18n.ts)이라 다른 탭 사번의 언어를 따라가지 않는다
  current = { ...read(), language: current.language }
  applyTheme(current.theme)
  applyFontSize(current.fontSize)
  listeners.forEach((fn) => fn())
})
