// 판정 현황 원그래프 펼침 (2026-11-09, 애니메이션 3번) — 조각 각도가 12시부터 시계 방향으로 0.9초 동안 넓어진다.
// statusPie 는 건수 비율로 각을 계산하므로, 진행률 t 를 곱한 건수로 그리면 각이 자라는 것처럼 보인다.
// 펼치는 동안은 라벨·인출선을 숨기고(.is-sweeping) 끝나면 실제 건수로 다시 그린다. 반복 없음, 움직임 줄이기면 즉시 완성.
// 롤백: 이 파일 삭제 + DashboardPage·WorkerDashboardPage 에서 원래 Pie / statusPie 로 원복.
import { useEffect, useRef, useState } from 'react'
import { statusPie } from '../v82/statusPie.js'

type Counts = { total: number; ok: number; ng: number; hold: number }
const EASE = (t: number) => 1 - Math.pow(1 - t, 3)
const DURATION = 900
const TOUCH = '(pointer: coarse) and (hover: none)'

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
  const graph = useRef<HTMLDivElement>(null)
  const ready = t >= 1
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
  // 모바일 라벨의 글자·여백도 기존 조각에 포커스를 보내 같은 강조를 쓴다.
  useEffect(() => {
    if (!ready) return
    const mobile = matchMedia(TOUCH)
    let clear = () => {}
    const update = () => {
      clear()
      if (!mobile.matches) return
      const svg = graph.current?.querySelector('svg')
      if (!svg) return
      const labels = [...svg.querySelectorAll<SVGGElement>('.pie-tag')].map(
        (tag) => {
          const texts = [...tag.querySelectorAll<SVGTextElement>('text')]
          const hit = document.createElementNS(
            'http://www.w3.org/2000/svg',
            'rect',
          )
          hit.setAttribute('class', 'pie-label-hit')
          hit.setAttribute('fill', 'transparent')
          tag.prepend(hit)
          tag.setAttribute('role', 'button')
          tag.setAttribute('tabindex', '0')
          return { tag, texts, hit }
        },
      )
      const place = () => {
        labels.forEach(({ tag, texts, hit }) => {
          const boxes = texts.map((text) => text.getBBox())
          const left = Math.min(...boxes.map((box) => box.x))
          const top = Math.min(...boxes.map((box) => box.y))
          const right = Math.max(...boxes.map((box) => box.x + box.width))
          const bottom = Math.max(...boxes.map((box) => box.y + box.height))
          hit.setAttribute('x', String(left - 8))
          hit.setAttribute('y', String(top - 8))
          hit.setAttribute('width', String(right - left + 16))
          hit.setAttribute('height', String(bottom - top + 16))
          tag.setAttribute(
            'aria-label',
            texts.map((text) => text.textContent).join(' '),
          )
        })
      }
      // 언어·폰트가 바뀌어도 실제 글자 영역에 맞춰 터치 범위를 유지한다.
      const observer = new ResizeObserver(place)
      labels.forEach(({ texts }) =>
        texts.forEach((text) => observer.observe(text)),
      )
      place()
      svg.setAttribute('role', 'group')
      clear = () => {
        observer.disconnect()
        labels.forEach(({ tag, hit }) => {
          hit.remove()
          tag.removeAttribute('role')
          tag.removeAttribute('tabindex')
          tag.removeAttribute('aria-label')
        })
        svg.setAttribute('role', 'img')
      }
    }
    update()
    mobile.addEventListener('change', update)
    return () => {
      clear()
      mobile.removeEventListener('change', update)
    }
  }, [ready, key, admin])
  const selectSlice = (target: EventTarget | null) => {
    if (!ready || !matchMedia(TOUCH).matches || !(target instanceof Element))
      return false
    const mark = target.closest('.pie-tag, .pie-sector')
    const kind = ['ok', 'ng', 'hold'].find((value) =>
      mark?.classList.contains(`pie-${value}`),
    )
    if (!kind) return false
    graph.current
      ?.querySelector<SVGElement>(`.pie-sector.pie-${kind}`)
      ?.focus({ preventScroll: true })
    return true
  }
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
      ref={graph}
      id={id}
      onClick={(event) => selectSlice(event.target)}
      onKeyDown={(event) => {
        if (
          (event.key === 'Enter' || event.key === ' ') &&
          event.target instanceof Element &&
          event.target.closest('.pie-tag') &&
          selectSlice(event.target)
        )
          event.preventDefault()
      }}
      className={className + (t < 1 ? ' is-sweeping' : '')}
      // 각도는 펼치는 중인 건수(shown), 글자는 실제 건수(counts) — 소수 건수가 보이지 않게 (11-19 QA 6번)
      dangerouslySetInnerHTML={{ __html: statusPie(shown, admin, counts) }}
    />
  )
}
