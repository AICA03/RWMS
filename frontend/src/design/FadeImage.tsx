// 큰 비드 사진 (2026-11-09)
// - 크로스페이드: src 가 바뀌면 이전 사진은 0.25초 동안 옅어지고 새 사진은 진해진다.
// - 마우스 돋보기는 유지. 폰 가로의 본문 사진·확대 창에서 손가락을 누르고 움직이는 터치 돋보기를 지원한다.
// 스타일은 result.css 의 .rs-fade / .rs-lens 절. 롤백: 이 파일 삭제 + ResultPage 의 <img> 원복.
import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type MouseEvent,
  type PointerEvent,
} from 'react'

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

export function FadeImage({
  src,
  alt,
  touchZoom = false,
}: {
  src: string
  alt: string
  touchZoom?: boolean
}) {
  const [cur, setCur] = useState(src)
  const [prev, setPrev] = useState<string | null>(null)
  const [lens, setLens] = useState<LensState | null>(null)
  const [touchLens, setTouchLens] = useState<CSSProperties | null>(null)
  const touchId = useRef<number | null>(null)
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

  // PC 마우스 처리와 분리하고, touchZoom을 지정한 사진에서 실제 터치할 때만 켠다.
  const endTouch = () => {
    const id = touchId.current
    touchId.current = null
    setTouchLens(null)
    if (id !== null && box.current?.hasPointerCapture(id))
      box.current.releasePointerCapture(id)
  }
  const moveTouch = (e: PointerEvent<HTMLDivElement>) => {
    if (e.pointerId !== touchId.current) return
    const el = box.current,
      im = img.current
    if (!el || !im?.naturalWidth) return
    const r = el.getBoundingClientRect()
    const w = el.clientWidth,
      h = el.clientHeight
    if (!w || !h) return
    // 앱의 글자 확대(CSS zoom)가 켜져 있어도 손가락 위치는 CSS 좌표로 맞춘다.
    const x = ((e.clientX - r.left) * w) / r.width,
      y = ((e.clientY - r.top) * h) / r.height
    const scale = Math.min(w / im.naturalWidth, h / im.naturalHeight)
    const bw = im.naturalWidth * scale,
      bh = im.naturalHeight * scale,
      bx = (w - bw) / 2,
      by = (h - bh) / 2
    if (x < bx || y < by || x > bx + bw || y > by + bh) {
      setTouchLens(null)
      return
    }
    const gap = 24
    // 기존 터치 렌즈의 2/3. 아주 짧은 사진은 손가락 옆의 빈 공간 안으로 더 줄인다.
    const size = Math.min(
      (Math.min(120, bw, bh) * 2) / 3,
      Math.max(x, w - x, y, h - y) - gap,
    )
    if (size <= 0) return setTouchLens(null)
    let left = Math.max(0, Math.min(x - size / 2, w - size))
    let top = y - size - gap
    // 위쪽을 우선하고, 위가 막히면 옆이나 아래로 비켜 손가락 주변을 비운다.
    if (top < 0) {
      top = Math.max(0, Math.min(y - size / 2, h - size))
      if (x + gap + size <= w) left = x + gap
      else if (x - gap - size >= 0) left = x - gap - size
      else top = y + gap
    }
    setTouchLens({
      left,
      top,
      width: size,
      height: size,
      backgroundImage: `url("${cur}")`,
      backgroundSize: `${bw * ZOOM}px ${bh * ZOOM}px`,
      backgroundPosition: `${-((x - bx) * ZOOM - size / 2)}px ${-((y - by) * ZOOM - size / 2)}px`,
    })
  }
  const startTouch = (e: PointerEvent<HTMLDivElement>) => {
    if (
      !touchZoom ||
      e.pointerType !== 'touch' ||
      !matchMedia(
        '(pointer: coarse) and (hover: none) and (orientation: landscape)',
      ).matches
    )
      return
    if (!e.isPrimary) return endTouch()
    e.preventDefault()
    touchId.current = e.pointerId
    e.currentTarget.setPointerCapture(e.pointerId)
    moveTouch(e)
  }

  // 렌즈: object-fit: contain 으로 실제 그려진 사진 영역(bx,by,bw,bh)을 구해 그 안에서만 켠다
  const move = (e: MouseEvent<HTMLDivElement>) => {
    const el = box.current,
      im = img.current
    if (!el || !im || !im.naturalWidth || !matchMedia('(hover: hover)').matches)
      return
    const r = el.getBoundingClientRect()
    const w = el.clientWidth
    const h = el.clientHeight
    if (!w || !h) return
    const scale = Math.min(w / im.naturalWidth, h / im.naturalHeight)
    const bw = im.naturalWidth * scale,
      bh = im.naturalHeight * scale,
      bx = (w - bw) / 2,
      by = (h - bh) / 2
    const x = ((e.clientX - r.left) * w) / r.width,
      y = ((e.clientY - r.top) * h) / r.height
    if (x < bx || y < by || x > bx + bw || y > by + bh) return setLens(null)
    setLens({ x, y, bx, by, bw, bh })
  }
  let lensStyle: CSSProperties | undefined
  if (lens) {
    const w = lens.bw + lens.bx * 2
    const h = lens.bh + lens.by * 2
    const size = Math.min(LENS, w, h)
    const left = Math.min(Math.max(lens.x - size / 2, 0), w - size)
    const top = Math.min(Math.max(lens.y - size / 2, 0), h - size)
    lensStyle = {
      left,
      top,
      width: size,
      height: size,
      backgroundImage: `url("${cur}")`,
      backgroundSize: `${lens.bw * ZOOM}px ${lens.bh * ZOOM}px`,
      backgroundPosition: `${lens.x - left - (lens.x - lens.bx) * ZOOM}px ${lens.y - top - (lens.y - lens.by) * ZOOM}px`,
    }
  }
  return (
    <div
      ref={box}
      className={touchZoom ? 'rs-fade rs-fade-touch' : 'rs-fade'}
      onPointerDown={startTouch}
      onPointerMove={moveTouch}
      onPointerUp={endTouch}
      onPointerCancel={endTouch}
      onLostPointerCapture={endTouch}
      onContextMenu={(e) => {
        if (touchId.current !== null) e.preventDefault()
      }}
      onMouseMove={move}
      onMouseLeave={() => setLens(null)}
    >
      {prev && <img key={'p' + prev} className="out" src={prev} alt="" />}
      <img ref={img} key={cur} className="in" src={cur} alt={alt} />
      {lens && <div className="rs-lens" style={lensStyle} aria-hidden="true" />}
      {touchLens && (
        <div
          className="rs-lens rs-touch-lens"
          style={touchLens}
          aria-hidden="true"
        />
      )}
    </div>
  )
}
