// 로그인 배경 영상 (2026-11-09, 사용자 제공 robot-welding-seamless-loop.webm)
// - 소리 없음. 영상을 두 겹으로 두고 끝나기 FADE 초 전에 다음 바퀴를 겹쳐 서서히 바꿔 이음새를 없앤다.
// - 영상이 없거나 못 읽거나 자동재생이 막히면 아무것도 그리지 않아 패널의 정지 사진이 그대로 보인다.
// - 첫 프레임이 실제로 재생되기 전에는 투명하게 두어 사진 → 영상으로 자연스럽게 바뀐다.
// - 움직임 줄이기(prefers-reduced-motion) 설정이면 영상을 넣지 않는다.
// 롤백: 이 파일 + result.css 의 .lv 절 + LoginPage.tsx 의 <LoginVideo /> 한 줄 삭제.
import { useEffect, useRef, useState, type MutableRefObject } from 'react'

// 겹침은 이음새만 가릴 정도로 짧게. 길면 끝부분과 시작부분이 반투명으로 겹쳐 같은 동작이 두 번 보인다(11-09 덜컹 보고)
const FADE = 0.25 // 초 (result.css 의 .lv-video transition 과 같게)
// 재생 속도 (1 = 원래, 11-09 요청으로 조금 느리게). 11-10: 0.85 → 5/6.
// 영상이 24fps 라 0.85배면 초당 20.4장이 되어 60Hz 화면에서 한 장이 3회·2회 불규칙하게 머물러 계속 미세하게 덜컹인다.
// 5/6배면 초당 정확히 20장 = 화면 갱신 3회씩 고르게 머문다 (속도감은 0.85 와 거의 같다).
const RATE = 5 / 6

// 11-10: className 으로 테마별 겹(lv-light / lv-dark)을 구분하고 CSS 가 테마에 맞는 쪽만 보이게 한다.
// 보이는 쪽(active)만 재생하고 안 보이는 쪽은 멈춰 둔다 — 네 영상을 동시에 디코딩하면 PC 에 따라 프레임이 떨어진다(11-10 끊김 보고).
// 테마를 바꾸면 새로 보이는 쪽이 공용 시계(clock)의 위치로 맞춘 뒤 재생해, 용접기 자세가 같은 곳에서 영상→영상으로 이어진다.
/** 보이는 겹이 매 프레임 자기 재생 위치를 적는 공용 시계 (두 영상은 8초·같은 원본 움직임) */
export type VideoClock = MutableRefObject<number>

export function LoginVideo({
  src,
  className = '',
  clock,
  active = true,
  loopEnd,
}: {
  src: string
  className?: string
  clock?: VideoClock
  /** false 면 멈춰 두고, true 로 바뀌면 clock 위치에서 다시 재생한다 */
  active?: boolean
  /** 이 시점(초)에서 다음 바퀴로 넘어간다. 없으면 영상 끝. 영상 끝에 반투명 섞임 구간이 있을 때 그 앞에서 끊는 용도 */
  loopEnd?: number
}) {
  const a = useRef<HTMLVideoElement>(null)
  const b = useRef<HTMLVideoElement>(null)
  // 지금 앞에 있는 겹. 효과가 다시 돌 때도 이어 가야 해서 ref 에 둔다
  const cur = useRef<0 | 1>(0)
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
    if (!active) {
      vids.forEach((v) => v!.pause())
      // 11-10: 멈춰 있는 동안에도 1초마다 공용 시계 위치의 프레임을 맞춰 둔다 (멈춘 영상의 seek 는 한 장만 디코딩해 가볍다).
      // 그래야 테마를 바꿔 다시 보일 때 사진이 아니라 같은 자세의 영상 프레임에서 바로 페이드된다
      if (!clock) return
      const idle = vids[cur.current]!
      const onSeeked = () => setReady(true)
      idle.addEventListener('seeked', onSeeked)
      const t = window.setInterval(() => {
        if (!idle.duration) return
        const end = loopEnd ? Math.min(loopEnd, idle.duration) : idle.duration
        idle.currentTime = Math.min(clock.current, end - FADE * 2)
      }, 1000)
      return () => {
        window.clearInterval(t)
        idle.removeEventListener('seeked', onSeeked)
      }
    }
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
      const v = vids[cur.current]!
      if (!v.duration || swapping) return
      if (clock) clock.current = v.currentTime
      const end = loopEnd ? Math.min(loopEnd, v.duration) : v.duration
      if ((end - v.currentTime) / RATE <= FADE) {
        swapping = true
        const next = (cur.current ^ 1) as 0 | 1
        const nv = vids[next]!
        // 뒤 영상은 이미 0초에서 대기 중(아래 prime). 바로 재생
        start(nv)
          .then(() => {
            cur.current = next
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
    const first = vids[cur.current]!
    const back = vids[cur.current ^ 1]!
    // 파일을 못 받으면 error 가 <video> 가 아니라 <source> 에서 나므로 둘 다 듣는다 → 영상 겹을 치우고 사진만 남긴다
    const errTargets = vids.flatMap((v) => [
      v!,
      ...v!.querySelectorAll('source'),
    ])
    errTargets.forEach((t) => t.addEventListener('error', fail))
    first.addEventListener('playing', onPlaying, { once: true })
    // 뒤 겹을 미리 받아 0초 프레임을 준비해 둔다(바꿀 때 멈칫하지 않게)
    back.load()
    back.currentTime = 0
    // 다른 테마에서 넘어온 참이면 그쪽이 보여 주던 위치부터 이어서 (첫 로딩은 clock 이 0)
    if (clock && clock.current > 0 && first.duration) {
      const end = loopEnd ? Math.min(loopEnd, first.duration) : first.duration
      first.currentTime = Math.min(clock.current, end - FADE * 2)
    }
    start(first)
      .then(() => {
        raf = requestAnimationFrame(tick)
      })
      .catch(fail)
    return () => {
      cancelAnimationFrame(raf)
      errTargets.forEach((t) => t.removeEventListener('error', fail))
      first.removeEventListener('playing', onPlaying)
    }
  }, [dead, clock, active, loopEnd])

  if (dead) return null
  return (
    <div
      className={
        'lv' + (ready ? ' lv-ready' : '') + (className ? ' ' + className : '')
      }
      aria-hidden="true"
    >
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
