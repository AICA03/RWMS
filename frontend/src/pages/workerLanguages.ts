// 근무자 관리: 작업자별 허용·기본 화면 언어 (API_REQUESTS.md 10절, 10-28 복구).
// 서버 값(app_user.language·allowed_languages, PR #55)을 로그인 응답과 GET /api/users 에서 받아 여기 캐시해 두고,
// 작업자 설정 팝업·화면 언어(domI18n)·근무자 관리 표가 같은 값을 본다. 서버가 아직 두 필드를 안 주면(구 API·모의) 시드.
// 11-02: 전에는 이 브라우저 localStorage 에만 남아 다른 PC 에서 사라졌다 — 서버 저장으로 바꿈.
import { LANGUAGES } from '../settings/settings'
import type { Language } from '../settings/settings'

export type WorkerLanguage = { allow: Language[]; def: Language }

// 서버 시드(backend/scripts/seed.py, 10-30 광수)와 같다. 서버 응답에 언어 필드가 없을 때만 쓴다
const SEED: Record<string, WorkerLanguage> = {
  '20240001': { allow: ['ko', 'en'], def: 'ko' },
  '20240002': { allow: ['id', 'ko', 'en'], def: 'id' },
  '20240003': { allow: ['th', 'ko', 'en'], def: 'th' },
  '20240004': { allow: ['th', 'ko', 'en'], def: 'th' },
}
const FALLBACK: WorkerLanguage = { allow: ['ko', 'en'], def: 'ko' }

export const seedLanguage = (loginId: string) => SEED[loginId] ?? FALLBACK

const valid = (v: WorkerLanguage | undefined): v is WorkerLanguage =>
  !!v &&
  Array.isArray(v.allow) &&
  v.allow.length > 0 &&
  v.allow.every((k) => LANGUAGES.includes(k)) &&
  v.allow.includes(v.def)

/** 서버 사용자 응답의 language·allowed_languages → 화면용. 필드가 없거나 깨졌으면 null.
 *  관리자는 시스템 언어 4개 전부 허용(11-02 결정) — 서버 allowed_languages 와 무관하게 LANGUAGES, 기본은 서버 language */
export function languageOfUser(u: {
  role?: 'MANAGER' | 'WORKER'
  language?: string | null
  allowed_languages?: string[] | null
}): WorkerLanguage | null {
  if (u.role === 'MANAGER') {
    const def = LANGUAGES.includes(u.language as Language)
      ? (u.language as Language)
      : 'ko'
    return { allow: [...LANGUAGES], def }
  }
  if (!u.language || !u.allowed_languages) return null
  const v = {
    allow: u.allowed_languages as Language[],
    def: u.language as Language,
  }
  return valid(v) ? v : null
}

// 사번 → 서버에서 받은 값. 로그인(session.ts)·근무자 목록(WorkersPage)이 채운다
const cache = new Map<string, WorkerLanguage>()
export function rememberWorkerLanguage(
  loginId: string,
  v: WorkerLanguage | null,
) {
  if (v) cache.set(loginId, v)
}

/** 그 사번의 허용·기본 언어: 서버 값, 없으면 시드 */
export function getWorkerLanguage(loginId: string): WorkerLanguage {
  return cache.get(loginId) ?? seedLanguage(loginId)
}
