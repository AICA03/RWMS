import type { InspectionOut } from '../api/inspections'

export type InspectionArrival = {
  id: number
  inspections: InspectionOut[]
  representativeId: number
  sound: 'ok' | 'alert'
}

/** 데모 이벤트와 폴링이 겹쳐도 새 판정만 한 번 알린다. */
export function takeInspectionArrival(
  inspections: InspectionOut[],
  seen: Set<number>,
  id: number,
): InspectionArrival | null {
  const fresh = inspections.filter((inspection) => {
    if (seen.has(inspection.inspection_id)) return false
    seen.add(inspection.inspection_id)
    return true
  })
  if (!fresh.length) return null
  fresh.sort((a, b) => b.inspection_id - a.inspection_id)
  // 여러 건이 함께 오면 주의가 필요한 건을 열어, 표시 대상과 알림음이 맞게 한다.
  const representative =
    fresh.find((item) => item.status !== 'NORMAL') ?? fresh[0]
  return {
    id,
    inspections: fresh,
    representativeId: representative.inspection_id,
    sound: representative.status === 'NORMAL' ? 'ok' : 'alert',
  }
}
