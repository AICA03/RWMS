// 근무자 관리: 작업자별 허용·기본 화면 언어. 아직 API 가 없어 화면 안에서만 바뀌는 목 데이터다.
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
