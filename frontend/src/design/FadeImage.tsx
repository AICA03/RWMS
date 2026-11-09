// 큰 비드 사진 (2026-11-09)
// - 크로스페이드: src 가 바뀌면 이전 사진은 0.25초 동안 옅어지고 새 사진은 진해진다.
// - 돋보기: 마우스를 올린 자리를 2배로 보여 주는 렌즈(200px). 터치 기기(hover 없음)에서는 켜지 않는다.
// 스타일은 result.css 의 .rs-fade / .rs-lens 절. 롤백: 이 파일 삭제 + ResultPage 의 <img> 원복.
import { useEffect, useRef, useState, type MouseEvent } from 'react'

const MS = 250
const LENS = 200
const ZOOM = 2

type LensState = {
  x: number
  y: number
  bx: number
  by: number
  bw: number
  bh: number
}

export function FadeImage({ src, alt }: { src: string; alt: string }) {
  const [cur, setCur] = useState(src)
  const [prev, setPrev] = useState<string | null>(null)
  const [lens, setLens] = useState<LensState | null>(null)
  const timer = useRef(0)
  const box = useRef<HTMLDivElement>(null)
  const img = useRef<HTMLImageElement>(null)
  useEffect(() => {
    if (src === cur) return
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches
    const id = requestAnimationFrame(() => {
      setPrev(reduce ? null : cur)
      setCur(src)
    })
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setPrev(null), MS + 50)
    return () => cancelAnimationFrame(id)
  }, [src, cur])

  // 렌즈: object-fit: contain 으로 실제 그려진 사진 영역(bx,by,bw,bh)을 구해 그 안에서만 켠다
  const move = (e: MouseEvent<HTMLDivElement>) => {
    const el = box.current,
      im = img.current
    if (!el || !im || !im.naturalWidth || !matchMedia('(hover: hover)').matches)
      return
    const r = el.getBoundingClientRect()
    const scale = Math.min(
      r.width / im.naturalWidth,
      r.height / im.naturalHeight,
    )
    const bw = im.naturalWidth * scale,
      bh = im.naturalHeight * scale,
      bx = (r.width - bw) / 2,
      by = (r.height - bh) / 2
    const x = e.clientX - r.left,
      y = e.clientY - r.top
    if (x < bx || y < by || x > bx + bw || y > by + bh) return setLens(null)
    setLens({ x, y, bx, by, bw, bh })
  }
  const lensStyle = lens
    ? {
        left: Math.min(
          Math.max(lens.x - LENS / 2, 0),
          lens.bw + lens.bx * 2 - LENS,
        ),
        top: Math.min(
          Math.max(lens.y - LENS / 2, 0),
          lens.bh + lens.by * 2 - LENS,
        ),
        backgroundImage: `url("${cur}")`,
        backgroundSize: `${lens.bw * ZOOM}px ${lens.bh * ZOOM}px`,
        backgroundPosition: `${-((lens.x - lens.bx) * ZOOM - LENS / 2)}px ${-((lens.y - lens.by) * ZOOM - LENS / 2)}px`,
      }
    : undefined
  return (
    <div
      ref={box}
      className="rs-fade"
      onMouseMove={move}
      onMouseLeave={() => setLens(null)}
    >
      {prev && <img key={'p' + prev} className="out" src={prev} alt="" />}
      <img ref={img} key={cur} className="in" src={cur} alt={alt} />
      {lens && <div className="rs-lens" style={lensStyle} aria-hidden="true" />}
    </div>
  )
}
