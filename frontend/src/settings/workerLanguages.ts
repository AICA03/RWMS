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

// 목 작업자 4명 (사번 형식은 v80 기준). 담당은 근무자 관리·로그인 시연 계정과 같게
const SEED: WorkerLanguage[] = [
  {
    login_id: '20240001',
    name: '김길동',
    line: 'A라인',
    proc: '1·2공정',
    allow: ['ko', 'en'],
    def: 'ko',
  },
  {
    login_id: '20240002',
    name: '크리스티나',
    line: 'A라인',
    proc: '3공정',
    allow: ['id', 'ko', 'en'],
    def: 'id',
  },
  {
    login_id: '20240003',
    name: '박수진',
    line: 'B라인',
    proc: '1공정',
    allow: ['th', 'ko', 'en'],
    def: 'th',
  },
  {
    login_id: '20240004',
    name: '독고수진',
    line: 'B라인',
    proc: '2·3공정',
    allow: ['si', 'ko', 'en'],
    def: 'si',
  },
]

export function getWorkerLanguages(): WorkerLanguage[] {
  try {
    const raw = localStorage.getItem(KEY)
    // 담당은 이 화면에서 못 바꾸니 예전에 저장된 값 대신 시드 값을 쓴다
    if (raw)
      return (JSON.parse(raw) as WorkerLanguage[]).map((w) => {
        const s = SEED.find((x) => x.login_id === w.login_id)
        return s ? { ...w, line: s.line, proc: s.proc } : w
      })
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
