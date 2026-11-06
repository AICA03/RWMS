// 알림음. 설정(알림 소리)이 꺼져 있으면 아무 소리도 내지 않는다.
// 정상은 딩↑동 벨(F, G5→C6 사인 약 1.4초), 결함·보류·호출은 U2(880 사각파 3회 + 짧은 울림).
import { getSettings } from './settings'

let ctx: AudioContext | null = null

// [시작, 주파수, 최대 볼륨, 길이]
const OK_BELL = [
  [0, 784, 0.45, 1.1],
  [0, 1568, 0.108, 0.55],
  [0.3, 1047, 0.55, 1.3],
  [0.3, 2094, 0.132, 0.65],
]

export function playAlert(kind: 'ok' | 'alert') {
  if (!getSettings().sound) return
  try {
    ctx ??= new AudioContext()
    const ac = ctx
    void ac.resume()
    if (kind === 'ok') {
      for (const [off, freq, vol, len] of OK_BELL) {
        const o = ac.createOscillator(),
          g = ac.createGain(),
          t = ac.currentTime + off
        o.type = 'sine'
        o.frequency.value = freq
        g.gain.setValueAtTime(0.0001, t)
        g.gain.exponentialRampToValueAtTime(vol, t + 0.01)
        g.gain.exponentialRampToValueAtTime(0.0001, t + len)
        o.connect(g)
        g.connect(ac.destination)
        o.start(t)
        o.stop(t + len + 0.05)
      }
      return
    }
    // 짧은 잔향 (0.6초 노이즈가 점점 작아지는 울림)
    const n = ac.sampleRate * 0.6,
      buf = ac.createBuffer(2, n, ac.sampleRate)
    for (let c = 0; c < 2; c++) {
      const d = buf.getChannelData(c)
      for (let i = 0; i < n; i++)
        d[i] = (Math.random() * 2 - 1) * (1 - i / n) ** 3
    }
    const verb = ac.createConvolver(),
      wet = ac.createGain()
    verb.buffer = buf
    wet.gain.value = 0.25
    verb.connect(wet)
    wet.connect(ac.destination)
    for (const off of [0, 0.2, 0.4]) {
      const o = ac.createOscillator(),
        g = ac.createGain(),
        t = ac.currentTime + off
      o.type = 'square'
      o.frequency.value = 880
      g.gain.setValueAtTime(0, t)
      g.gain.linearRampToValueAtTime(0.6, t + 0.004)
      g.gain.setValueAtTime(0.6, t + 0.091)
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.31)
      o.connect(g)
      g.connect(ac.destination)
      g.connect(verb)
      o.start(t)
      o.stop(t + 0.33)
    }
  } catch {
    /* 오디오를 못 쓰는 환경 — 배지만으로 알린다 */
  }
}
