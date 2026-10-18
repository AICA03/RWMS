// 대시보드 추세용 일별 집계 목 데이터. 프로토타입(v9)의 60일 생성식을 옮긴 것.
// 실제 집계는 백엔드가 담당하며, 계약 확정 후 API 응답으로 대체한다.

export type DailyStat = {
  /** YYYY-MM-DD */
  date: string
  ok: number
  ng: number
  hold: number
}

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

export function makeDailyStats(today = new Date(), length = 60): DailyStat[] {
  return Array.from({ length }, (_, i) => {
    const d = new Date(today)
    d.setDate(d.getDate() + i - (length - 1))
    const last = i === length - 1
    const total = last ? 142 : 112 + ((i * 17) % 53)
    const ng = last ? 19 : 8 + ((i * 7) % 15)
    const hold = last ? 5 : 2 + (i % 6)
    return { date: iso(d), ok: total - ng - hold, ng, hold }
  })
}
