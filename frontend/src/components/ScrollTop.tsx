// 「↑ 맨 위로」 — 페이지 맨 위의 1px 센티널이 화면에서 사라졌을 때만 오른쪽 아래에 보인다 (IntersectionObserver).
// 나타남·사라짐은 opacity·transform 만 180ms, prefers-reduced-motion 이면 즉시. 장식 애니메이션은 없다.
import { useEffect, useRef, useState } from 'react'
import './ScrollTop.css'

export function ScrollTop() {
  const sentinel = useRef<HTMLDivElement>(null)
  const [show, setShow] = useState(false)
  useEffect(() => {
    const el = sentinel.current
    if (!el || typeof IntersectionObserver === 'undefined') return
    const io = new IntersectionObserver(([e]) => setShow(!e.isIntersecting))
    io.observe(el)
    return () => io.disconnect()
  }, [])
  return (
    <>
      <div ref={sentinel} className="st-sentinel" aria-hidden="true" />
      <button
        type="button"
        className={'st-top' + (show ? ' show' : '')}
        tabIndex={show ? 0 : -1}
        aria-hidden={!show}
        onClick={() => window.scrollTo({ top: 0 })}
      >
        ↑ 맨 위로
      </button>
    </>
  )
}
