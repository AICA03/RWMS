// 판정 1건의 sample_id(field/<part_no>) → 부품 좌우 타입(LH/RH). 11-06 사용자 결정: 관리자 통계를 RH/LH 로 나눈다.
import { PART_SIDE, type Side } from './partSideTable'

export type { Side }
export const SIDES: Side[] = ['RH', 'LH']

/** 'field/iphone5-41a' → 'RH'. 표에 없는 부품(시연용 ID 등)은 null */
export function sideOf(sampleId: string): Side | null {
  const partNo = sampleId.replace(/^field\//, '')
  return PART_SIDE[partNo] ?? null
}
