// 공정 RH/LH (2026-11-09, 소민 결정)
// - 판정 1건의 좌우는 **부품표(partSide.ts, v7 part_groups)** 가 기준이다. 표에 없는 부품만 공정 라인으로 추정한다.
// - 백엔드가 아직 「A/B라인 × 1~3공정」 6개를 주므로 담당·필터용 공정은 **A라인 = RH, B라인 = LH** 로 맞춘다.
//   실서버 DB 의 판정도 이 기준에 맞춰 넣는다(LH 부품 → B 공정). 백엔드가 공정 code(R1)·side(R3)를 주면 이 파일만 바꾼다.
import type { ProcessOut } from '../api/inspections'
import { sideOf } from './partSide'

export type Side = 'RH' | 'LH'
export const SIDES: Side[] = ['RH', 'LH']

export const sideOfLine = (lineCode: string): Side =>
  lineCode === 'B' ? 'LH' : 'RH'
export const lineOfSide = (side: Side): string => (side === 'LH' ? 'B' : 'A')
export const sideOfProcess = (p: ProcessOut): Side => sideOfLine(p.line_code)
/** 판정의 좌우 — 부품표 우선, 없으면 공정 라인 */
export const sideOfRecord = (sampleId: string, lineCode: string): Side =>
  sideOf(sampleId) ?? sideOfLine(lineCode)

/** 담당 공정 목록 → 'RH' | 'LH' | 'RH · LH' | '' */
export function sidesText(procs: ProcessOut[]): string {
  return SIDES.filter((s) => procs.some((p) => sideOfProcess(p) === s)).join(
    ' · ',
  )
}
