// 판정 현황 원그래프 펼침 (2026-11-09, 애니메이션 3번) — 조각 각도가 12시부터 시계 방향으로 0.9초 동안 넓어진다.
// statusPie 는 건수 비율로 각을 계산하므로, 진행률 t 를 곱한 건수로 그리면 각이 자라는 것처럼 보인다.
// 펼치는 동안은 라벨·인출선을 숨기고(.is-sweeping) 끝나면 실제 건수로 다시 그린다. 반복 없음, 움직임 줄이기면 즉시 완성.
// 롤백: 이 파일 삭제 + DashboardPage·WorkerDashboardPage 에서 원래 Pie / statusPie 로 원복.
import { useEffect, useState } from 'react'
import { statusPie } from '../v82/statusPie.js'

type Counts = { total: number; ok: number; ng: number; hold: number }
const EASE = (t: number) => 1 - Math.pow(1 - t, 3)
const DURATION = 900

export function SweepPie({
  counts,
  admin,
  id,
  className,
}: {
  counts: Counts
  admin: boolean
  id: string
  className: string
}) {
  const [t, setT] = useState(0)
  // 값이 바뀔 때마다(의존성 key) 처음부터 다시 펼친다. StrictMode 의 2회 실행에도 안전하도록 별도 가드는 두지 않는다
  const key = `${counts.total}:${counts.ok}:${counts.ng}:${counts.hold}`
  useEffect(() => {
    let raf = 0
    if (
      !counts.total ||
      matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      raf = requestAnimationFrame(() => setT(1))
      return () => cancelAnimationFrame(raf)
    }
    const t0 = performance.now()
    const tick = (now: number) => {
      const p = Math.min(1, (now - t0) / DURATION)
      setT(EASE(p))
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    // 탭이 가려져 rAF 가 멈춰도 완성된 그래프는 반드시 보이게
    const safety = window.setTimeout(() => setT(1), DURATION + 100)
    return () => {
      cancelAnimationFrame(raf)
      window.clearTimeout(safety)
    }
  }, [key, counts.total])
  const shown: Counts =
    t >= 1
      ? counts
      : {
          total: counts.total,
          ok: counts.ok * t,
          ng: counts.ng * t,
          hold: counts.hold * t,
        }
  return (
    <div
      id={id}
      className={className + (t < 1 ? ' is-sweeping' : '')}
      dangerouslySetInnerHTML={{ __html: statusPie(shown, admin) }}
    />
  )
}
