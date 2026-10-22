// 알림음. 설정(알림 소리)이 꺼져 있으면 아무 소리도 내지 않는다.
// 소리 모양은 v82 DemoArrival 의 것과 같다 — 정상은 짧은 사인 1회, 결함·보류·호출은 사각파 2회.
import { getSettings } from './settings'

let ctx: AudioContext | null = null

export function playAlert(kind: 'ok' | 'alert') {
  if (!getSettings().sound) return
  try {
    ctx ??= new AudioContext()
    const ac = ctx
    void ac.resume()
    for (const off of kind === 'ok' ? [0] : [0, 0.22]) {
      const o = ac.createOscillator(),
        g = ac.createGain(),
        t = ac.currentTime + off
      o.type = kind === 'ok' ? 'sine' : 'square'
      o.frequency.value = kind === 'ok' ? 660 : 880
      g.gain.setValueAtTime(0.0001, t)
      g.gain.exponentialRampToValueAtTime(kind === 'ok' ? 0.12 : 0.2, t + 0.02)
      g.gain.exponentialRampToValueAtTime(
        0.0001,
        t + (kind === 'ok' ? 0.35 : 0.15),
      )
      o.connect(g)
      g.connect(ac.destination)
      o.start(t)
      o.stop(t + 0.4)
    }
  } catch {
    /* 오디오를 못 쓰는 환경 — 배지만으로 알린다 */
  }
}
