// 숫자 카운트업 (2026-11-09, 애니메이션 2번) — 값이 바뀌면 이전 값에서 새 값까지 0.8초 동안 올라간다.
// 반복 없음. 움직임 줄이기(prefers-reduced-motion) 설정이면 바로 최종값. 롤백: 이 파일 삭제 + 쓰는 곳 2군데 원복.
import { useEffect, useRef, useState } from 'react'

const EASE = (t: number) => 1 - Math.pow(1 - t, 3) // ease-out cubic

export function CountUp({
  value,
  decimals = 0,
  duration = 800,
}: {
  value: number
  decimals?: number
  duration?: number
}) {
  // 처음 그릴 때는 0 에서 올라온다
  const [shown, setShown] = useState(0)
  const from = useRef(0)
  useEffect(() => {
    const start = from.current
    if (
      start === value ||
      !Number.isFinite(value) ||
      matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      from.current = value
      const r = requestAnimationFrame(() => setShown(value))
      return () => cancelAnimationFrame(r)
    }
    let raf = 0
    const t0 = performance.now()
    const tick = (now: number) => {
      const p = Math.min(1, (now - t0) / duration)
      setShown(start + (value - start) * EASE(p))
      if (p < 1) raf = requestAnimationFrame(tick)
      else from.current = value
    }
    raf = requestAnimationFrame(tick)
    // 탭이 가려져 rAF 가 멈춰도 최종값은 반드시 보이게
    const safety = window.setTimeout(() => {
      setShown(value)
      from.current = value
    }, duration + 100)
    return () => {
      cancelAnimationFrame(raf)
      window.clearTimeout(safety)
    }
  }, [value, duration])
  return (
    <>
      {decimals
        ? shown.toFixed(decimals)
        : Math.round(shown).toLocaleString('ko-KR')}
    </>
  )
}
