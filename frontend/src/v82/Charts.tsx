import { useEffect, useRef, useState } from 'react'
import {
  type Counts,
  type Row,
  count,
  dateOffset,
  escapeHtml as esc,
} from './data'
import { statusPie } from './statusPie.js'
import type { Record_ } from '../pages/result-model'
import { SIDES, sideOf, type Side } from '../pages/partSide'

export function Pie({ counts }: { counts: Counts }) {
  return (
    <div
      id="adminStatus"
      className="admin-donut-layout"
      dangerouslySetInnerHTML={{ __html: statusPie(counts, true) }}
    />
  )
}

export function Spark({
  values,
  start,
  unit,
}: {
  values: number[]
  start: string
  unit: string
}) {
  const [index, setIndex] = useState<number | null>(null)
  const max = Math.max(1, ...values),
    points = values.map((v, i) => [4 + (i * 192) / 29, 53 - (v / max) * 44])
  const linePath = points.map((p, i) => (i ? 'L' : 'M') + p.join(' ')).join(' ')
  return (
    <div className="summary-chart">
      <svg
        className="summary-spark"
        viewBox="0 0 200 60"
        tabIndex={0}
        role="img"
        aria-label="지난 30일 일별 추이. 좌우 방향키로 날짜별 수치를 확인합니다."
        onPointerMove={(e) => {
          const box = e.currentTarget.getBoundingClientRect()
          setIndex(
            Math.min(
              29,
              Math.max(
                0,
                Math.round(
                  ((((e.clientX - box.left) / box.width) * 200 - 4) / 192) * 29,
                ),
              ),
            ),
          )
        }}
        onPointerLeave={() => setIndex(null)}
        onFocus={() => setIndex(29)}
        onBlur={() => setIndex(null)}
        onKeyDown={(e) => {
          if (['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) {
            e.preventDefault()
            setIndex(
              Math.min(
                29,
                Math.max(
                  0,
                  e.key === 'Home'
                    ? 0
                    : e.key === 'End'
                      ? 29
                      : (index ?? 29) + (e.key === 'ArrowRight' ? 1 : -1),
                ),
              ),
            )
          }
        }}
      >
        <path
          d={`${linePath} L196 57 L4 57 Z`}
          fill="currentColor"
          fillOpacity="0.14"
        />
        <path
          d={linePath}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
        />
        {index !== null && (
          <>
            <line
              x1={points[index][0]}
              x2={points[index][0]}
              y1="4"
              y2="57"
              stroke="currentColor"
              strokeDasharray="2 3"
            />
            <circle
              cx={points[index][0]}
              cy={points[index][1]}
              r="3"
              fill="currentColor"
              stroke="var(--chart-sep)"
              strokeWidth="1.5"
            />
          </>
        )}
      </svg>
      {index !== null && (
        <div className="spark-tooltip" role="status">
          {dateOffset(start, index).slice(5).replace('-', '/')} ·{' '}
          {unit === '%' ? values[index].toFixed(1) : values[index]}
          {unit}
        </div>
      )}
    </div>
  )
}

export function Defects({
  ranked,
  hasRows,
}: {
  ranked: [string, number][]
  hasRows: boolean
}) {
  const ref = useRef<HTMLDivElement>(null),
    [width, setWidth] = useState(0)
  useEffect(() => {
    const observer = new ResizeObserver((entries) =>
      setWidth(entries[0].contentRect.width),
    )
    if (ref.current) observer.observe(ref.current)
    return () => observer.disconnect()
  }, [])
  const W = Math.max(280, width),
    perRow = W < 480 ? 5 : 10,
    chunks: [string, number][][] = []
  for (let i = 0; i < ranked.length; i += perRow)
    chunks.push(ranked.slice(i, i + perRow))
  const max = Math.max(1, ...ranked.map((r) => r[1]))
  return (
    <div id="adminDefects" ref={ref}>
      {!hasRows ? (
        <div className="admin-empty">해당 기간에 데이터가 없습니다.</div>
      ) : (
        chunks.map((chunk, j) => (
          <svg
            key={j}
            viewBox={`0 0 ${W} 295`}
            role="img"
            aria-label="선택 기간 결함 유형별 기준 초과 건수"
          >
            {[0, 0.5, 1].map((n) => (
              <g key={n}>
                <text
                  x="32"
                  y={225 - n * 180}
                  textAnchor="end"
                  fill="var(--chart-tick)"
                  fontSize="12"
                >
                  {(max * n).toFixed(1)}
                </text>
                <path
                  d={`M40 ${220 - n * 180} H${W - 5}`}
                  stroke="var(--chart-grid)"
                  strokeDasharray="3 6"
                />
              </g>
            ))}
            {chunk.map(([name, n], i) => {
              const slot = (W - 48) / chunk.length,
                x = 40 + (i + 0.5) * slot,
                h = (n / max) * 180,
                y = 220 - h
              return (
                <g key={name}>
                  <g
                    className="defect-lollipop"
                    tabIndex={0}
                    role="img"
                    aria-label={`${name} ${n}건 강조`}
                    style={{ transformOrigin: `${x}px ${y}px` }}
                    opacity={n ? 1 : 0.65}
                  >
                    <path
                      d={`M${x} 220 V${y}`}
                      stroke="var(--chart-neutral)"
                      strokeWidth="3"
                      strokeLinecap="round"
                    />
                    <circle
                      cx={x}
                      cy={y}
                      r="7"
                      fill={n ? 'var(--chart-ng)' : 'var(--chart-neutral)'}
                    />
                    <title>
                      {name} {n}건
                    </title>
                  </g>
                  <text
                    x={x}
                    y={y - 17}
                    textAnchor="middle"
                    fill={n ? 'var(--ink-strong)' : 'var(--muted)'}
                    fontSize="16"
                    fontWeight="600"
                  >
                    {n}
                  </text>
                  {/* 번역 후 라벨 길이가 언어마다 달라서 SVG 글자 대신 HTML 상자에 넣어 슬롯 너비에 맞춰 자동 줄바꿈 */}
                  <foreignObject
                    x={x - slot / 2}
                    y={232}
                    width={slot}
                    height={63}
                  >
                    <div className="defect-label">{name}</div>
                  </foreignObject>
                </g>
              )
            })}
          </svg>
        ))
      )}
    </div>
  )
}

/** 11-06: 「라인·공정별 품질 현황」을 대체 — 공정(RH·LH)별 비드 1~5 품질 현황.
 *  비드별 판정(records[].beads[].model)을 세고, 막대 위 숫자는 불량률. side 는 부품표(partSide.ts)로 찾는다. */
export function BeadQuality({
  records,
  available,
}: {
  records: Record_[]
  available: boolean
}) {
  const [side, setSide] = useState<Side>('RH')
  const [tooltip, setTooltip] = useState<string | null>(null)
  const sided = records.filter((r) => sideOf(r.sampleId) === side)
  const unknown = records.filter((r) => sideOf(r.sampleId) === null).length
  const beads = [1, 2, 3, 4, 5].map((no) => {
    const c = { ok: 0, hold: 0, ng: 0, total: 0 }
    for (const r of sided) {
      const b = r.beads.find((x) => x.no === no)
      if (!b) continue
      c[b.model] += 1
      c.total += 1
    }
    return { no, c }
  })
  const worst = beads.reduce(
    (m, b) => (b.c.total && b.c.ng / b.c.total > m ? b.c.ng / b.c.total : m),
    0,
  )
  const groupWidth = 900 / 5,
    barWidth = 64
  return (
    <section className="admin-section">
      <div className="quality-heading">
        <div>
          <h2>공정(RH·LH)별 비드 품질 현황</h2>
          <p>
            선택 기간 · 비드 1~5의 정상·판단 보류·결함 비율 · 막대 위 숫자는
            불량률입니다.
          </p>
        </div>
        <div className="admin-quality-legend">
          <span style={{ color: 'var(--ink)' }}>정상</span>
          <span style={{ color: 'var(--hold)' }}>판단 보류</span>
          <span style={{ color: 'var(--ng)' }}>결함</span>
        </div>
      </div>
      <div className="bead-quality-ctrl">
        <div
          className="shift-picker process-picker"
          role="group"
          aria-label="공정"
        >
          {SIDES.map((s) => (
            <button
              key={s}
              type="button"
              aria-pressed={side === s}
              onClick={() => setSide(s)}
            >
              {s}
            </button>
          ))}
        </div>
        <span className="bead-quality-sum">
          <b>{side}</b> · 세트 {sided.length}건 · 비드{' '}
          {beads.reduce((n, b) => n + b.c.total, 0)}개
          {unknown > 0 && ` · 좌우 미분류 ${unknown}건 제외`}
        </span>
      </div>
      <p className="quality-readout">
        {tooltip ??
          (available
            ? '막대에 마우스를 올리거나 Tab으로 선택하면 건수와 비율을 확인할 수 있습니다.'
            : '비드별 집계는 API 연결 확인이 필요합니다.')}
      </p>
      <div id="adminLines">
        <svg
          viewBox="0 0 1000 365"
          role="group"
          aria-label={`선택 기간 ${side} 비드별 정상·판단 보류·결함 비율`}
          // 11-10 막대 사이 빈틈에서 설명이 지워졌다 다시 뜨며 깜빡이던 것: 차트 전체를 벗어날 때만 지운다
          onMouseLeave={() => setTooltip(null)}
        >
          {[0, 25, 50, 75, 100].map((n) => (
            <g key={n}>
              <text
                x="52"
                y={305 - n * 2.2}
                textAnchor="end"
                fill="var(--muted)"
                fontSize="14"
              >
                {n}%
              </text>
              <path
                d={`M65 ${300 - n * 2.2} H965`}
                stroke="var(--border)"
                strokeDasharray="3 6"
              />
            </g>
          ))}
          {beads.map((g, i) => {
            const x = 65 + (i + 0.5) * groupWidth,
              left = x - barWidth / 2,
              rate = available && g.c.total ? g.c.ng / g.c.total : null,
              ngRate = rate === null ? '—' : (rate * 100).toFixed(1) + '%',
              hi = rate !== null && rate > 0 && rate === worst
            let bottom = 300
            const desc = `${side} 비드 ${g.no}: 불량률 ${ngRate}, 정상 ${g.c.ok}개 · 판단 보류 ${g.c.hold}개 · 결함 ${g.c.ng}개 / 전체 ${g.c.total}개`
            return (
              <g
                key={g.no}
                className="quality-column"
                tabIndex={0}
                role="img"
                aria-label={available ? desc : '집계 연결 대기'}
                onMouseEnter={() =>
                  setTooltip(available ? desc : '집계 연결 대기')
                }
                onFocus={() => setTooltip(available ? desc : '집계 연결 대기')}
                onBlur={() => setTooltip(null)}
              >
                <rect
                  className="quality-highlight"
                  x={x - groupWidth * 0.43}
                  y="75"
                  width={groupWidth * 0.86}
                  height="230"
                  rx="6"
                  fill="var(--ink)"
                />
                <text
                  x={x}
                  y="55"
                  textAnchor="middle"
                  fill={hi ? 'var(--ng-text)' : 'var(--ink)'}
                  fontSize="22"
                  fontWeight="600"
                >
                  {ngRate}
                </text>
                {available && g.c.total ? (
                  <>
                    <defs>
                      <clipPath id={`quality-cap-${i}`}>
                        <path
                          d={`M${left} 300 V90 Q${left} 80 ${left + 10} 80 H${left + barWidth - 10} Q${left + barWidth} 80 ${left + barWidth} 90 V300 Z`}
                        />
                      </clipPath>
                    </defs>
                    <g
                      className="quality-stack"
                      style={{ transformOrigin: `${x}px 300px` }}
                    >
                      <g clipPath={`url(#quality-cap-${i})`}>
                        {(['ng', 'hold', 'ok'] as const).map((k) => {
                          const h = (g.c[k] / g.c.total) * 220
                          bottom -= h
                          return (
                            <rect
                              key={k}
                              x={left}
                              y={bottom}
                              width={barWidth}
                              height={h}
                              fill={
                                {
                                  ng: 'var(--chart-ng)',
                                  hold: 'var(--chart-hold)',
                                  ok: 'var(--chart-neutral)',
                                }[k]
                              }
                            />
                          )
                        })}
                      </g>
                    </g>
                  </>
                ) : (
                  <text
                    x={x}
                    y="194"
                    textAnchor="middle"
                    fill="var(--muted)"
                    fontSize="14"
                  >
                    {available ? '데이터 없음' : '연결 대기'}
                  </text>
                )}
                <text
                  x={x}
                  y="329"
                  textAnchor="middle"
                  fill={hi ? 'var(--ng-text)' : 'var(--ink)'}
                  fontSize="16"
                  fontWeight={hi ? 700 : 600}
                >
                  비드 {g.no}
                </text>
                <text
                  x={x}
                  y="353"
                  textAnchor="middle"
                  fill="var(--secondary)"
                  fontSize="14"
                >
                  전체 {available ? g.c.total : '—'}개
                </text>
              </g>
            )
          })}
        </svg>
      </div>
      {tooltip && (
        <div className="chart-tooltip" role="status">
          {tooltip}
        </div>
      )}
    </section>
  )
}

export function TrendBadge({
  current,
  previous,
  hasPrevious,
  percentage = false,
  inverse = false,
}: {
  current: number
  previous: number
  hasPrevious: boolean
  percentage?: boolean
  inverse?: boolean
}) {
  const baseline = hasPrevious ? previous : 0,
    absolute = !percentage && baseline === 0,
    change =
      percentage || absolute
        ? current - baseline
        : ((current - baseline) / baseline) * 100
  const tone =
    Math.abs(change) < 0.05
      ? 'neutral'
      : change > 0 !== inverse
        ? 'positive'
        : 'negative'
  return (
    <span
      className={`trend-badge ${tone}`}
      title={
        (!hasPrevious ? '이전 30일 기록 없음 · 0 기준으로 계산 · ' : '') +
        (percentage
          ? '이전 30일 대비 불량률 차이'
          : absolute
            ? '이전 30일 0건 대비 증가량'
            : '이전 30일 대비 증감률')
      }
    >
      {change > 0 ? '+' : ''}
      {absolute ? change.toLocaleString('ko-KR') : change.toFixed(1)}
      {percentage ? '%p' : absolute ? '건' : '%'}
    </span>
  )
}

export function Brief({
  records,
  date,
  defects,
  cut,
}: {
  records: Row[]
  date: string
  defects: string[]
  cut: number
}) {
  const daily = records.filter((r) => r.date === date),
    dc = count(daily),
    places: Record<string, number> = {}
  daily
    .filter((r) => r.st === 'ng')
    .forEach((r) => {
      const key = r.line[0] === 'B' ? 'LH' : 'RH' // 미리보기 고정 데이터 Row.line('A라인'·'B라인') → RH/LH
      places[key] = (places[key] || 0) + 1
    })
  const highest = Math.max(0, ...Object.values(places)),
    leaders = Object.entries(places)
      .filter(([, n]) => n === highest)
      .map(([name]) => name)
  const counts = Object.fromEntries(defects.map((name) => [name, 0]))
  daily
    .filter((r) => r.st === 'ng')
    .forEach((r) =>
      Object.entries(r.p).forEach(([name, value]) => {
        if (value >= cut && name in counts) counts[name]++
      }),
    )
  const top = Math.max(0, ...Object.values(counts)),
    types = Object.entries(counts)
      .filter(([, n]) => n === top)
      .map(([name]) => name)
  const short = (items: string[], unit: string) =>
    esc(items[0]) + (items.length > 1 ? ' 외 ' + (items.length - 1) + unit : '')
  const previous = records.filter(
      (r) => r.date >= dateOffset(date, -30) && r.date < date,
    ),
    average = previous.filter((r) => r.st === 'ng').length / 30,
    delta = Number((dc.ng - average).toFixed(1))
  const comparison = previous.length
    ? ' 이전 30일 일평균 ' +
      average.toFixed(1) +
      '건 대비 ' +
      (delta === 0
        ? '비슷한 수준입니다.'
        : '<strong style="' +
          (delta > 0 ? 'color:var(--ng)' : '') +
          '">' +
          Math.abs(delta).toFixed(1) +
          '건 ' +
          (delta > 0 ? '더 많이' : '더 적게') +
          '</strong> 발생했습니다.')
    : ' 이전 30일 기록이 없어 비교할 수 없습니다.'
  const guidance = top
    ? '<p>가장 많이 탐지된 유형은 <strong style="color:var(--hold)">' +
      short(types, '종') +
      '</strong>입니다. <strong style="color:var(--hold)">' +
      short(leaders, '곳') +
      '</strong>의 결함 작업을 우선 확인하고 설비·용접 조건을 점검해 주세요.</p>'
    : '<p>오늘 탐지된 결함 유형은 없습니다.' +
      (dc.hold
        ? ' 판단 보류 <strong>' +
          dc.hold +
          '건</strong>의 분석 근거를 확인해 주세요.'
        : '') +
      '</p>'
  return (
    <div
      id="adminDailyBrief"
      dangerouslySetInnerHTML={{
        __html: daily.length
          ? '<p>오늘 결함은 <strong style="color:var(--ng)">' +
            dc.ng +
            '건</strong> 탐지되었습니다.' +
            comparison +
            '</p>' +
            guidance
          : '<p>오늘 등록된 작업이 없습니다.</p>',
      }}
    />
  )
}
