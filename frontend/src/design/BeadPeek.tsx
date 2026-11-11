// 판정 이력 행 hover 비드 미리보기 (2026-11-10, 모션 시안 D 의 네 번째 요소)
// 행에 마우스를 0.25초 올리면 그 판정의 비드 5장을 커서 아래·오른쪽에 띄운다(11-10 요청: 행 오른쪽 → 커서 밑, 더 크게). 들어가기 전에 어떤 건인지 보는 용도.
// 스타일은 design/history.css (.hs-peek). 롤백: 이 파일 삭제 + HistoryPage.tsx 의 11-10 표시 줄 원복.
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import type { Record_ } from '../pages/result-model'

const DELAY = 250
/** 썸네일 한 장의 너비(px). history.css 의 .hs-peek-bead 와 같게 */
const THUMB = 96

export function useBeadPeek() {
  const [peek, setPeek] = useState<{
    r: Record_
    x: number
    y: number
  } | null>(null)
  const timer = useRef(0)
  const pos = useRef({ x: 0, y: 0 })
  const enter = (r: Record_) => (e: React.MouseEvent<HTMLElement>) => {
    pos.current = { x: e.clientX, y: e.clientY }
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(
      () => setPeek({ r, ...pos.current }),
      DELAY,
    )
  }
  // 커서를 따라간다 (뜨기 전엔 마지막 위치만 기억). 11-10: 프레임당 한 번만 상태를 바꿔 표 전체가 mousemove 마다 다시 그려지지 않게
  const raf = useRef(0)
  const move = (e: React.MouseEvent<HTMLElement>) => {
    pos.current = { x: e.clientX, y: e.clientY }
    if (raf.current) return
    raf.current = requestAnimationFrame(() => {
      raf.current = 0
      setPeek((p) => (p ? { ...p, ...pos.current } : p))
    })
  }
  const leave = () => {
    window.clearTimeout(timer.current)
    setPeek(null)
  }
  useEffect(
    () => () => {
      window.clearTimeout(timer.current)
      cancelAnimationFrame(raf.current)
    },
    [],
  )
  // 스크롤하면 위치가 어긋나므로 닫는다
  useEffect(() => {
    if (!peek) return
    const close = () => setPeek(null)
    window.addEventListener('scroll', close, true)
    return () => window.removeEventListener('scroll', close, true)
  }, [peek])
  return { peek, enter, move, leave }
}

export function BeadPeek({
  peek,
}: {
  peek: { r: Record_; x: number; y: number } | null
}) {
  if (!peek || !peek.r.beads.length) return null
  const { r, x, y } = peek
  // 커서 아래·오른쪽. 화면 밖으로 나가면 왼쪽/위쪽으로 뒤집는다
  // 글자 크기 「크게」는 <html> 에 zoom 을 건다(settings.applyFontSize, --pz). 마우스 좌표·창 크기는 화면 픽셀인데
  // fixed 요소의 left/top 은 zoom 이 한 번 더 곱해지므로 CSS 값으로 쓸 때 pz 로 나눈다 (11-11: 크게에서 커서와 어긋남)
  const pz =
    parseFloat(
      getComputedStyle(document.documentElement).getPropertyValue('--pz'),
    ) || 1
  const W = (r.beads.length * (THUMB + 8) + 12) * pz
  const H = (THUMB * 0.75 + 12) * pz
  const vx = x + 16 + W > window.innerWidth - 8 ? x - 16 - W : x + 16
  const vy = y + 20 + H > window.innerHeight - 8 ? y - 12 - H : y + 20
  const left = vx / pz
  const top = vy / pz
  return createPortal(
    <div
      className="hs-peek"
      style={{ top, left }}
      role="presentation"
      aria-hidden="true"
    >
      {r.beads.map((b) => (
        <figure key={b.no} className={'hs-peek-bead ' + b.model}>
          {b.image ? (
            <img src={b.image} alt="" loading="eager" decoding="async" />
          ) : (
            <span className="hs-peek-none" />
          )}
        </figure>
      ))}
    </div>,
    document.body,
  )
}
