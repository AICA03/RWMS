import { useSyncExternalStore } from 'react'
import { ApiError, apiRequest, onSessionExpired } from '../api/client'
import { forgetWorkerLang, setLangUser } from '../i18n/domI18n'
import {
  languageOfUser,
  rememberWorkerLanguage,
} from '../pages/workerLanguages'
import { setFontUser, updateSettings } from '../settings/settings'

export type SessionUser = {
  user_id: number
  login_id: string
  name: string
  org: string | null
  role: 'MANAGER' | 'WORKER'
  process_ids: number[]
  /** 계정 언어·허용 언어 (PR #55). 없으면 workerLanguages 시드 */
  language?: string
  allowed_languages?: string[]
  /** 서버가 허용한 시연 권한. 구버전 서버에서 값이 없으면 사용하지 않는다. */
  demo_enabled?: boolean
  /** 읽기 전용 접속 링크로 들어온 세션 (11-17). 바꾸는 요청은 서버가 403 으로 막는다. */
  read_only?: boolean
}
type Session = {
  phase: 'checking' | 'ready' | 'error'
  user: SessionUser | null
  message: string
}
let session: Session = { phase: 'checking', user: null, message: '' }
let generation = 0
const listeners = new Set<() => void>()
function publish(next: Session) {
  session = next
  setFontUser(next.user?.login_id ?? null) // 글자 크기는 사번별
  if (next.user)
    rememberWorkerLanguage(next.user.login_id, languageOfUser(next.user)) // 서버가 정한 허용·기본 언어
  setLangUser(next.user?.login_id ?? null, next.user?.role === 'MANAGER') // 화면 언어도 사번별
  listeners.forEach((listener) => listener())
}
function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}
export function useSession() {
  return useSyncExternalStore(subscribe, () => session)
}
export function homePath(user: SessionUser) {
  return user.role === 'MANAGER' ? '/dashboard' : '/result'
}
export function canUseDemo(user: SessionUser | null | undefined) {
  return user?.role === 'MANAGER' && user.demo_enabled === true
}
function validateUser(user: SessionUser): SessionUser {
  if (user.role !== 'MANAGER' && user.role !== 'WORKER')
    throw new Error(
      '지원하지 않는 사용자 역할입니다. 관리자에게 문의해 주세요.',
    )
  return user
}
onSessionExpired(() => {
  generation++
  publish({
    phase: 'ready',
    user: null,
    message: session.user
      ? '로그인이 만료되었습니다. 다시 로그인해 주세요.'
      : '',
  })
})

/** 초기 진입·새로고침 때 서버 세션을 확인한다. StrictMode 중복 호출도 합친다. */
let pending: Promise<void> | null = null
export function refreshSession(): Promise<void> {
  if (pending) return pending
  const version = generation
  publish({ ...session, phase: 'checking' })
  pending = (async () => {
    try {
      const user = validateUser(await apiRequest<SessionUser>('/api/auth/me'))
      if (version === generation) publish({ phase: 'ready', user, message: '' })
    } catch (error) {
      if (version !== generation) return
      if (error instanceof ApiError && error.status === 401)
        publish({ phase: 'ready', user: null, message: '' })
      else
        publish({
          phase: 'error',
          user: null,
          message:
            error instanceof Error
              ? error.message
              : '로그인 상태를 확인하지 못했습니다.',
        })
    } finally {
      pending = null
    }
  })()
  return pending
}
export async function login(loginId: string, password: string) {
  const user = validateUser(
    await apiRequest<SessionUser>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ login_id: loginId, password }),
    }),
  )
  generation++
  if (user.role === 'WORKER') forgetWorkerLang(user.login_id) // 로그인할 때마다 관리자가 정한 기본 언어로
  try {
    sessionStorage.setItem('fp-just-logged-in', '1') // 이전 근무 요약 팝업이 한 번 읽고 지운다
  } catch {
    /* 무시 */
  }
  publish({ phase: 'ready', user, message: '' })
  return user
}
export async function logout() {
  await apiRequest<void>('/api/auth/logout', { method: 'POST' })
  generation++
  // 공용 단말기라 다음 사람은 라이트로 시작한다. 다크는 각자 로그인 후 다시 고른다
  updateSettings({ theme: 'light' })
  publish({ phase: 'ready', user: null, message: '' })
}
