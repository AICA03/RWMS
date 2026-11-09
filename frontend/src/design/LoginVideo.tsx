// 로그인 배경 영상 (2026-11-09, 사용자 제공 robot-welding-seamless-loop.webm)
// - 소리 없음. 영상을 두 겹으로 두고 끝나기 FADE 초 전에 다음 바퀴를 겹쳐 서서히 바꿔 이음새를 없앤다.
// - 영상이 없거나 못 읽거나 자동재생이 막히면 아무것도 그리지 않아 패널의 정지 사진이 그대로 보인다.
// - 첫 프레임이 실제로 재생되기 전에는 투명하게 두어 사진 → 영상으로 자연스럽게 바뀐다.
// - 움직임 줄이기(prefers-reduced-motion) 설정이면 영상을 넣지 않는다.
// 롤백: 이 파일 + result.css 의 .lv 절 + LoginPage.tsx 의 <LoginVideo /> 한 줄 삭제.
import { useEffect, useRef, useState } from 'react'

// 겹침은 이음새만 가릴 정도로 짧게. 길면 끝부분과 시작부분이 반투명으로 겹쳐 같은 동작이 두 번 보인다(11-09 덜컹 보고)
const FADE = 0.25 // 초 (result.css 의 .lv-video transition 과 같게)
const RATE = 0.85 // 재생 속도 (1 = 원래, 11-09 요청으로 조금 느리게)

export function LoginVideo({ src }: { src: string }) {
  const a = useRef<HTMLVideoElement>(null)
  const b = useRef<HTMLVideoElement>(null)
  const [front, setFront] = useState<0 | 1>(0)
  const [ready, setReady] = useState(false)
  const [dead, setDead] = useState(
    () =>
      typeof matchMedia !== 'undefined' &&
      matchMedia('(prefers-reduced-motion: reduce)').matches,
  )

  useEffect(() => {
    if (dead) return
    const vids = [a.current, b.current]
    if (!vids[0] || !vids[1]) return
    let cur: 0 | 1 = 0
    let swapping = false
    const fail = () => setDead(true)
    const start = (v: HTMLVideoElement) => {
      v.muted = true
      v.defaultMuted = true
      v.playbackRate = RATE
      return v.play()
    }
    let raf = 0
    const tick = () => {
      raf = requestAnimationFrame(tick)
      const v = vids[cur]!
      if (!v.duration || swapping) return
      if ((v.duration - v.currentTime) / RATE <= FADE) {
        swapping = true
        const next = (cur ^ 1) as 0 | 1
        const nv = vids[next]!
        // 뒤 영상은 이미 0초에서 대기 중(아래 prime). 바로 재생
        start(nv)
          .then(() => {
            cur = next
            setFront(next)
            // 앞 영상은 겹침이 끝난 뒤 멈추고 0초로 되감아 다음 차례를 기다린다
            window.setTimeout(
              () => {
                v.pause()
                v.currentTime = 0
                swapping = false
              },
              FADE * 1000 + 100,
            )
          })
          .catch(fail)
      }
    }
    const onPlaying = () => setReady(true)
    vids.forEach((v) => v!.addEventListener('error', fail))
    vids[0].addEventListener('playing', onPlaying, { once: true })
    // 두 번째 겹을 미리 받아 0초 프레임을 준비해 둔다(바꿀 때 멈칫하지 않게)
    vids[1].load()
    vids[1].currentTime = 0
    start(vids[0])
      .then(() => {
        raf = requestAnimationFrame(tick)
      })
      .catch(fail)
    return () => {
      cancelAnimationFrame(raf)
      vids.forEach((v) => v?.removeEventListener('error', fail))
      vids[0]?.removeEventListener('playing', onPlaying)
    }
  }, [dead])

  if (dead) return null
  return (
    <div className={'lv' + (ready ? ' lv-ready' : '')} aria-hidden="true">
      <video
        ref={a}
        className={'lv-video' + (front === 0 ? ' is-front' : '')}
        muted
        playsInline
        preload="auto"
        tabIndex={-1}
      >
        <source src={src} type="video/webm" />
      </video>
      <video
        ref={b}
        className={'lv-video' + (front === 1 ? ' is-front' : '')}
        muted
        playsInline
        preload="auto"
        tabIndex={-1}
      >
        <source src={src} type="video/webm" />
      </video>
    </div>
  )
}
