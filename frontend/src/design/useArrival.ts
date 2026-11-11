// 판정 도착 시퀀스 (2026-11-09, 모션 시안 B)
// 분석 결과 화면에 새 판정이 "도착"했을 때(처음 열 때, 도착 팝업·TASK·이력에서 들어올 때)
// 작업 번호·판정은 즉시 표시하고, 비드 썸네일과 확률 막대에만 짧은 도착 효과를 준다.
// 화면 안 「다음 →」「← 이전」(keepTop) 이동은 짧은 크로스페이드만 쓰고 이 시퀀스는 돌리지 않는다.
// 스타일은 design/arrival.css. 롤백: 이 파일·arrival.css 삭제 + ResultPage 의 두 줄 + App.tsx import 한 줄 원복.
import { useEffect, useState } from 'react'

/** 시퀀스 전체 길이(ms). arrival.css 의 마지막 지연 + 길이보다 조금 길게 */
export const ARRIVAL_MS = 650

export function useArrival(id: number | undefined, enabled: boolean) {
  // 시퀀스를 다 돌린 판정 id. 지금 보는 id 와 다르면 도착 중으로 본다.
  const [done, setDone] = useState<number | null>(null)
  useEffect(() => {
    if (id == null || !enabled) return
    const t = window.setTimeout(() => setDone(id), ARRIVAL_MS)
    return () => window.clearTimeout(t)
  }, [id, enabled])
  if (id == null || !enabled || done === id) return false
  return !matchMedia('(prefers-reduced-motion: reduce)').matches
}
