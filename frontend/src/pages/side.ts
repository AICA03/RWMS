// 공정 RH/LH
// 11-11: 백엔드 전환(PR #153, API_REQUESTS 14절 R1~R9)에 맞춤 — 공정은 서버가 주는 2행
//   [{process_id: 1, code: 'RH'}, {process_id: 2, code: 'LH'}] 이고, 판정의 좌우는 응답의 `side` 다.
//   11-09 의 임시 매핑(A라인 = RH · B라인 = LH, 부품표로 좌우 추정)은 없앴다. line_code·process_no 는 서버에 없다.
import type { ProcessOut } from '../api/inspections'

export type Side = 'RH' | 'LH'
export const SIDES: Side[] = ['RH', 'LH']

/** 서버 값('RH'|'LH')만 Side 로 받는다. 그 밖은 null */
export const asSide = (v: string | null | undefined): Side | null =>
  v === 'RH' || v === 'LH' ? v : null
/** 공정의 좌우 = 서버가 주는 code */
export const sideOfProcess = (p: ProcessOut): Side => asSide(p.code) ?? 'RH'

/** 담당 공정 목록 → 'RH' | 'LH' | 'RH · LH' | '' */
export function sidesText(procs: ProcessOut[]): string {
  return SIDES.filter((s) => procs.some((p) => sideOfProcess(p) === s)).join(
    ' · ',
  )
}
