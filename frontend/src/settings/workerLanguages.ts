// 작업자별 허용·기본 언어. 백엔드 API 가 없어 이 브라우저(localStorage)에 임시 저장한다.
import type { Language } from './settings'

export type WorkerLanguage = {
  login_id: string
  name: string
  line: string
  proc: string
  allow: Language[]
  def: Language
}

const KEY = 'fp-worker-languages'

// 목 작업자 4명 (사번 형식은 v80 기준)
const SEED: WorkerLanguage[] = [
  {
    login_id: '20240001',
    name: '김길동',
    line: 'L1',
    proc: '용접1',
    allow: ['ko', 'en'],
    def: 'ko',
  },
  {
    login_id: '20240002',
    name: '크리스티나',
    line: 'L1',
    proc: '용접2',
    allow: ['id', 'ko', 'en'],
    def: 'id',
  },
  {
    login_id: '20240003',
    name: '박수진',
    line: 'L2',
    proc: '용접3',
    allow: ['th', 'ko', 'en'],
    def: 'th',
  },
  {
    login_id: '20240004',
    name: '독고수진',
    line: 'L2',
    proc: '용접4',
    allow: ['si', 'ko', 'en'],
    def: 'si',
  },
]

export function getWorkerLanguages(): WorkerLanguage[] {
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) return JSON.parse(raw) as WorkerLanguage[]
  } catch {
    // 저장소를 못 쓰면 시드로
  }
  return SEED
}

export function saveWorkerLanguage(next: WorkerLanguage): WorkerLanguage[] {
  const list = getWorkerLanguages().map((w) =>
    w.login_id === next.login_id ? next : w,
  )
  try {
    localStorage.setItem(KEY, JSON.stringify(list))
  } catch {
    // 저장 실패 — 화면 상태만 바뀐다
  }
  return list
}

// 목록에 없는 사번이면 null (= 제한 없음)
export function allowedLanguages(loginId: string): Language[] | null {
  return getWorkerLanguages().find((w) => w.login_id === loginId)?.allow ?? null
}
