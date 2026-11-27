import type { InspectionOut } from '../api/inspections'
import type { DefectThresholdCode } from '../api/defectThresholdValues'

export const BEAD_DEFECT_CODES = [
  'C01',
  'C09',
  'C08',
  'C05',
] as const satisfies readonly DefectThresholdCode[]

/** 상단 조회 범위에 포함된 검사를 비드 1~5 순서로 집계한다. n은 정상·결함 판정 수다. */
export function summarizeBeadDefects(
  inspections: readonly InspectionOut[],
  processId: number,
) {
  const summary = Array.from({ length: 5 }, () => ({
    n: 0,
    counts: BEAD_DEFECT_CODES.map(() => 0),
  }))
  for (const row of inspections) {
    if (row.process_id !== processId || row.image_missing) continue
    // 단일 사진의 image_no는 0부터 시작한다. 세트 최대 확률은 개별 비드에 배분할 수 없다.
    const beads = row.beads?.length
      ? row.beads
      : typeof row.image_no === 'number'
        ? [
            {
              bead_no: row.image_no + 1,
              status: row.status,
              defects: row.defects,
            },
          ]
        : []
    for (const bead of beads) {
      const bucket = summary[bead.bead_no - 1]
      if (
        !Number.isInteger(bead.bead_no) ||
        !bucket ||
        (bead.status !== 'NORMAL' && bead.status !== 'DEFECT') ||
        !Array.isArray(bead.defects)
      )
        continue
      bucket.n++
      BEAD_DEFECT_CODES.forEach((code, index) => {
        if (
          bead.defects.some(
            (d) => d.defect_code === code && d.is_over_threshold === true,
          )
        ) {
          bucket.counts[index]++
        }
      })
    }
  }
  return summary
}
