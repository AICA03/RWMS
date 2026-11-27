export const DEFECT_THRESHOLD_CODES = ['C08', 'C09', 'C05', 'C01'] as const
export type DefectThresholdCode = (typeof DEFECT_THRESHOLD_CODES)[number]
export type DefectThresholds = Record<DefectThresholdCode, number>

export const DEFECT_THRESHOLD_NAMES: Record<DefectThresholdCode, string> = {
  C08: '용락',
  C09: '크레이터 균열',
  C05: '과볼록',
  C01: '기공',
}

export const DEFAULT_DEFECT_THRESHOLDS: DefectThresholds = Object.freeze({
  C08: 0.14,
  C09: 0.19,
  C05: 0.3,
  C01: 0.3,
})

export function isDefectThresholdCode(
  code: string,
): code is DefectThresholdCode {
  return Object.hasOwn(DEFAULT_DEFECT_THRESHOLDS, code)
}

/** 표시용 정수 퍼센트로 바꾸기 전의 점수를 서버와 같은 기준으로 비교한다. */
export function meetsDefectThreshold(
  probability: number,
  threshold: number,
): boolean {
  return probability >= threshold
}
