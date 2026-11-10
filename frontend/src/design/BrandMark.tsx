// 제품명 RWMS 워드마크 (2026-11-10). 스타일·움직임은 design/brand-mark.css.
// 글자는 앱 글꼴 Pretendard Bold 의 R·W·M·S 윤곽(public/fonts/Pretendard-Bold.woff2 에서 추출, 대문자 높이 24 그리드)이라
// 정지 상태의 로고는 글꼴로 쓴 것과 똑같다 (11-10 피드백: 글씨체는 처음 것 그대로).
// 상단바(variant "bar", 로그인 후 모든 화면): 용접봉이 글자를 쓰는 획 순서(s: 획 중심선)를 따라 R → W → M → S 로 움직인다. 봉 끝에서 불꽃이 튀고,
//   봉 끝이 닿은 자리에 빨간 열 그라데이션(글자 모양으로 잘린 radialGradient)이 생겨 봉을 따라 움직이고, 글자는 달궈진 채 나타났다가
//   봉이 떠나면 식어서 원래 글씨색으로 돌아온다. 테두리 선은 그리지 않는다 (11-10 피드백).
//   끝나면 풀네임이 떠오르고, 쓰는 동안 아이콘 불꽃 획이 깜빡인다. 앱에 들어올 때 한 번, 로고에 마우스를 올리면 다시 한 번.
//   (11-10: 처음엔 로그인 화면에 넣었다가 "로그인 후 페이지 안으로" 요청으로 옮김. 로그인 화면은 커밋 상태의 글자 로고 그대로.)
// 움직임 줄이기 설정이면 완성 글자만.
// 롤백: 이 파일·brand-mark.css 삭제 + LoginPage/AppLayout 의 <BrandMark> 를 원래 span 으로.
// 윤곽 다시 뽑기: scratchpad glyphs/extract.cjs (fontkit) — 글자나 굵기를 바꿀 때만. 획 중심선(s)은 손으로 잡은 값.
import { useEffect, useRef, useState } from 'react'
import './brand-mark.css'

export type BrandVariant = 'login' | 'bar'

const FULL = 'Robot Welding Monitoring System'
/** 전체 폭(그리드 단위). viewBox 에 쓴다 */
const WIDTH = 106.71

/** d = Pretendard Bold 윤곽(채움), s = 봉이 따라가는 획 중심선, dur = 그 글자를 쓰는 시간(초). 좌표계: 대문자 높이 24(위 0, 밑선 24) */
const GLYPHS: { ch: string; dur: number; s: string; d: string }[] = [
  {
    ch: 'R',
    dur: 0.62,
    s: 'M4.5 24V2.04H11a5.7 5.7 0 0 1 0 11.42H4.5M11.5 13.46 18.1 24',
    d: 'M2.02 0.00L11.44 0.00Q14.14 0.00 16.07 0.96Q18.00 1.92 19.01 3.69Q20.02 5.45 20.02 7.82Q20.02 10.28 18.93 12.03Q17.83 13.79 15.78 14.67L20.88 24.00L15.38 24.00L10.79 15.48L6.99 15.48L6.99 24.00L2.02 24.00ZM10.51 11.44Q14.88 11.44 14.88 7.82Q14.88 5.98 13.79 5.03Q12.70 4.08 10.51 4.08L6.99 4.08L6.99 11.44Z',
  },
  {
    ch: 'W',
    dur: 0.6,
    s: 'M24.7 0 31.3 24 38.4 0 45.5 24 52.1 0',
    d: 'M21.98 0.00L27.41 0.00L31.46 16.77L31.66 16.77L36.07 0.00L40.74 0.00L45.15 16.81L45.35 16.81L49.39 0.00L54.83 0.00L47.97 24.00L43.09 24.00L38.52 8.15L38.32 8.15L33.71 24.00L28.84 24.00Z',
  },
  {
    ch: 'M',
    dur: 0.55,
    s: 'M59.8 24V0l10.5 19L80.9 0v24',
    d: 'M63.55 0.00L70.21 16.28L70.48 16.28L77.14 0.00L83.30 0.00L83.30 24.00L78.46 24.00L78.46 8.29L78.27 8.29L72.00 23.90L68.69 23.90L62.42 8.22L62.22 8.22L62.22 24.00L57.38 24.00L57.38 0.00Z',
  },
  {
    ch: 'S',
    dur: 0.62,
    s: 'M99.5 5.2C98.5 1.8 90 1.2 89.6 6.3c-.3 4.3 13.4 4.2 13.3 10.9-.1 5.3-10.8 6.4-14.3 1.2',
    d: 'M100.38 6.86Q100.23 5.44 99.13 4.64Q98.04 3.85 96.23 3.85Q94.99 3.85 94.10 4.20Q93.22 4.56 92.75 5.19Q92.29 5.82 92.29 6.63Q92.29 7.79 93.33 8.49Q94.38 9.18 96.13 9.58L98.29 10.11Q101.62 10.86 103.55 12.57Q105.48 14.29 105.48 17.14Q105.48 19.34 104.37 20.96Q103.26 22.57 101.17 23.45Q99.08 24.33 96.20 24.33Q93.28 24.33 91.14 23.44Q88.99 22.54 87.80 20.79Q86.62 19.04 86.55 16.51L91.39 16.51Q91.51 18.28 92.79 19.22Q94.08 20.15 96.13 20.15Q97.43 20.15 98.40 19.77Q99.38 19.39 99.91 18.71Q100.44 18.03 100.44 17.14Q100.44 15.98 99.44 15.30Q98.44 14.62 96.33 14.09L93.71 13.46Q87.18 11.85 87.18 6.93Q87.18 4.77 88.35 3.12Q89.52 1.48 91.59 0.57Q93.66 -0.33 96.27 -0.33Q98.88 -0.33 100.89 0.58Q102.90 1.49 104.01 3.12Q105.12 4.76 105.15 6.86L100.38 6.86Z',
  },
]
const GAP = 0.1 // 글자 사이 봉이 옮겨 가는 시간(초)
const START = 0.3
const COOL = 1.1 // 봉이 떠난 뒤 식는 시간(초)
/** 전체 시간(초) */
export const WRITE_S =
  START + GLYPHS.reduce((n, g) => n + g.dur, 0) + GAP * (GLYPHS.length - 1)
/** 봉 끝에서 튀는 불티 수 */
const SPARKS = 10
/** 글자 사이 추가 간격(그리드 단위, 11-10: 연기가 S 를 덜 가리게 글자 사이를 벌림) */
const TRACK = 2.2
/** 다 쓴 뒤 연기가 피어오르는 자리 — S 획의 끝점(간격 반영). 연기 알갱이 수 */
const SMOKE_AT = { x: 88.6 + TRACK * 3, y: 18.4 }
const SMOKES = 4

export function BrandMark({ variant }: { variant: BrandVariant }) {
  // 재생 횟수 — 바뀌면 key 가 바뀌어 처음부터 다시 쓴다 (로그인: 진입 1회 + hover)
  const [run, setRun] = useState(1)
  const busy = useRef(false)
  useEffect(() => {
    if (!run) return
    busy.current = true
    const t = window.setTimeout(
      () => (busy.current = false),
      (WRITE_S + COOL + 2.4) * 1000, // 연기까지 끝난 뒤 다시 재생 가능
    )
    return () => window.clearTimeout(t)
  }, [run])
  const replay = () => {
    if (busy.current) return
    setRun((n) => n + 1)
  }
  // 글자별 시작 시각(초): 앞 글자들의 dur + GAP 누적
  const starts = GLYPHS.reduce<number[]>(
    (acc, _g, i) => [...acc, i ? acc[i - 1] + GLYPHS[i - 1].dur + GAP : START],
    [],
  )
  return (
    <div
      className={'brand-text wm wm-' + variant + (run ? ' wm-play' : '')}
      style={
        {
          '--end': `${WRITE_S.toFixed(2)}s`,
          '--cool': `${COOL}s`,
        } as React.CSSProperties
      }
      onMouseEnter={replay}
    >
      <svg
        key={run}
        className="wm-svg"
        viewBox={`1 -4 ${(WIDTH + 1 + TRACK * 3).toFixed(1)} 31`}
        preserveAspectRatio="xMinYMid meet"
        role="img"
        aria-label="RWMS"
      >
        <defs>
          {/* 봉 끝의 열: 가운데 흰빛 → 빨강 → 투명 */}
          <radialGradient id={`wm-heat-${variant}`}>
            <stop offset="0" stopColor="#fff3cf" />
            <stop offset="0.3" stopColor="#ff7a30" stopOpacity="0.95" />
            <stop offset="0.65" stopColor="#ff3d1c" stopOpacity="0.6" />
            <stop offset="1" stopColor="#ff3d1c" stopOpacity="0" />
          </radialGradient>
          {GLYPHS.map((g) => (
            <clipPath key={g.ch} id={`wm-clip-${variant}-${g.ch}`}>
              <path d={g.d} />
            </clipPath>
          ))}
        </defs>
        {GLYPHS.map((g, gi) => {
          const style = {
            '--t': `${starts[gi].toFixed(2)}s`,
            '--d': `${g.dur}s`,
            // 달아오름(획 쓰는 동안) + 식기 전체 중 획 쓰는 동안의 비율 — 그만큼 빨갛게 머문다
            '--hold': `${Math.round((g.dur / (g.dur + COOL)) * 100)}%`,
          } as React.CSSProperties
          return (
            <g
              key={g.ch}
              className="wm-g"
              style={style}
              transform={`translate(${(TRACK * gi).toFixed(1)} 0)`}
            >
              {/* 글자 속: 정지 땐 글꼴 색 그대로. 재생 땐 달궈진 채 나타나 봉이 떠나면 식는다 */}
              <path className="wm-fill" d={g.d} />
              {/* 봉 끝의 열: 글자 모양으로 잘라 글자 안에서만 보인다. 봉과 같은 경로·시간으로 움직인다 */}
              <g clipPath={`url(#wm-clip-${variant}-${g.ch})`}>
                <g
                  className="wm-torch wm-heatpath"
                  style={{ offsetPath: `path("${g.s}")` }}
                >
                  <circle
                    className="wm-heat"
                    r="9"
                    fill={`url(#wm-heat-${variant})`}
                  />
                </g>
              </g>
              {/* 용접봉: 획 중심선을 따라 움직이는 막대 + 끝점 + 불티 */}
              <g className="wm-torch" style={{ offsetPath: `path("${g.s}")` }}>
                <line
                  className="wm-rod"
                  x1="0.6"
                  y1="-1.3"
                  x2="5.6"
                  y2="-13.2"
                />
                <circle className="wm-tip" r="1.6" />
                {Array.from({ length: SPARKS }, (_, i) => (
                  <circle
                    key={i}
                    className="wm-sp"
                    r={1.05 + (i % 3) * 0.35}
                    style={{ '--i': i } as React.CSSProperties}
                  />
                ))}
              </g>
            </g>
          )
        })}
        {/* 용접을 마친 뒤(--end) S 끝자리에서 연기가 몇 초 피어오른다 */}
        <g
          className="wm-smoke"
          transform={`translate(${SMOKE_AT.x} ${SMOKE_AT.y})`}
          aria-hidden="true"
        >
          {Array.from({ length: SMOKES }, (_, i) => (
            <circle
              key={i}
              className="wm-puff"
              r={3.2 + i * 0.6}
              style={{ '--i': i } as React.CSSProperties}
            />
          ))}
        </g>
      </svg>
      <small className="brand-full">{FULL}</small>
    </div>
  )
}
