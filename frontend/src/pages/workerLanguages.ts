// 근무자 관리: 작업자별 허용·기본 화면 언어 (API_REQUESTS.md 10절, 10-28 복구).
// 아직 API 가 없어 이 브라우저(localStorage fp-worker-languages)에만 남는다. 작업자 설정 팝업은 이 허용 목록만 보여 준다.
import { LANGUAGES } from '../settings/settings'
import type { Language } from '../settings/settings'

export type WorkerLanguage = { allow: Language[]; def: Language }

// 예전 설정 화면 '작업자 언어' 탭(4f8d33f 에서 삭제)의 시드를 사번 기준으로 옮겼다
const SEED: Record<string, WorkerLanguage> = {
  '20240001': { allow: ['ko', 'en'], def: 'ko' },
  '20240002': { allow: ['id', 'ko', 'en'], def: 'id' },
  '20240003': { allow: ['th', 'ko', 'en'], def: 'th' },
  '20240004': { allow: ['si', 'ko', 'en'], def: 'si' },
}
const FALLBACK: WorkerLanguage = { allow: ['ko', 'en'], def: 'ko' }

export const seedLanguage = (loginId: string) => SEED[loginId] ?? FALLBACK

const KEY = 'fp-worker-languages'
function readAll(): Record<string, WorkerLanguage> {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || '{}')
    return v && typeof v === 'object' ? v : {}
  } catch {
    return {}
  }
}
const valid = (v: WorkerLanguage | undefined): v is WorkerLanguage =>
  !!v &&
  Array.isArray(v.allow) &&
  v.allow.length > 0 &&
  v.allow.every((k) => LANGUAGES.includes(k)) &&
  v.allow.includes(v.def)

/** 그 사번의 허용·기본 언어: 관리자가 저장한 값, 없으면 시드 */
export function getWorkerLanguage(loginId: string): WorkerLanguage {
  const v = readAll()[loginId]
  return valid(v) ? v : seedLanguage(loginId)
}
export function setWorkerLanguage(loginId: string, v: WorkerLanguage) {
  try {
    localStorage.setItem(KEY, JSON.stringify({ ...readAll(), [loginId]: v }))
  } catch {
    /* 저장 불가 브라우저면 화면 안에서만 */
  }
}
