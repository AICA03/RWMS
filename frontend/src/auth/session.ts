// 목 인증 세션. 계정은 상수, 세션은 sessionStorage. 프로토타입(v9) S-09 흐름과 동일.
// 실제 인증(NFR-12 비밀번호 해시 등)은 백엔드 담당이며, API 확정 후 이 파일만 교체한다.

export type SessionUser = { id: string; name: string }

type StoredSession = SessionUser & { exp: number }

const KEY = 'wd_session'
const SESSION_MS = 8 * 60 * 60 * 1000

/** 시연용 계정 · 사번 / 비밀번호 */
export const SEED_ACCOUNTS = [
  { id: '20240137', pw: '1234', name: '박수진' },
  { id: '20230052', pw: '1234', name: '김소민' },
]

export function getSession(): SessionUser | null {
  try {
    const raw = sessionStorage.getItem(KEY)
    if (!raw) return null
    const s = JSON.parse(raw) as StoredSession
    if (s.exp < Date.now()) {
      sessionStorage.removeItem(KEY)
      return null
    }
    return { id: s.id, name: s.name }
  } catch {
    return null
  }
}

export function login(id: string, pw: string): SessionUser | null {
  const user = SEED_ACCOUNTS.find((a) => a.id === id && a.pw === pw)
  if (!user) return null
  const s: StoredSession = {
    id: user.id,
    name: user.name,
    exp: Date.now() + SESSION_MS,
  }
  try {
    sessionStorage.setItem(KEY, JSON.stringify(s))
  } catch {
    /* 저장 불가 환경에서는 로그인 상태가 유지되지 않는다 */
  }
  return { id: user.id, name: user.name }
}

export function logout() {
  try {
    sessionStorage.removeItem(KEY)
  } catch {
    /* noop */
  }
}
