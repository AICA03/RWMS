import { useEffect, useId, useRef, useState } from 'react'
import {
  type Counts,
  type Row,
  count,
  dateOffset,
  escapeHtml as esc,
} from './data'
import { statusPie } from './statusPie.js'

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
  const id = useId().replace(/:/g, '')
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
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="currentColor" stopOpacity=".3" />
            <stop offset="1" stopColor="currentColor" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={`${linePath} L196 57 L4 57 Z`} fill={`url(#${id})`} />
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
              stroke="var(--surface-soft)"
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
            aria-label="선택 기간 결함 유형 9종별 기준 초과 건수"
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
              const x = 40 + ((i + 0.5) * (W - 48)) / chunk.length,
                h = (n / max) * 180,
                y = 220 - h,
                parts = name.split(' ').flatMap((w) => w.match(/.{1,4}/g) || [])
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
                      fill={n ? 'var(--ng)' : 'var(--chart-neutral)'}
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
                  <text textAnchor="middle" fill="var(--ink)" fontSize="14">
                    {parts.map((part, k) => (
                      <tspan key={k} x={x} y={245 + k * 19}>
                        {part}
                      </tspan>
                    ))}
                  </text>
                </g>
              )
            })}
          </svg>
        ))
      )}
    </div>
  )
}

export function Quality({
  rows,
  line,
  proc,
  allows,
  available,
}: {
  rows: Row[]
  line: string
  proc: string
  allows: (l: string, p: string) => boolean
  available: boolean
}) {
  const [tooltip, setTooltip] = useState<string | null>(null)
  const groups = ['A', 'B']
    .filter((l) => line === 'all' || line === l)
    .flatMap((l) =>
      ['1', '2', '3']
        .filter((p) => (proc === 'all' || proc === p) && allows(l, p))
        .map((p) => ({
          l,
          p,
          c: count(rows.filter((r) => r.line === l + '라인' && r.proc === p)),
        })),
    )
  const groupWidth = 900 / Math.max(1, groups.length),
    barWidth = Math.min(64, groupWidth * 0.46)
  return (
    <section className="admin-section">
      <div className="quality-heading">
        <div>
          <h2>라인·공정별 품질 현황</h2>
          <p>
            선택 기간 · 정상·판단 보류·결함 비율 · 막대 위 숫자는 정상률입니다.
          </p>
        </div>
        <div className="admin-quality-legend">
          <span style={{ color: 'var(--ink)' }}>정상</span>
          <span style={{ color: 'var(--hold)' }}>판단 보류</span>
          <span style={{ color: 'var(--ng)' }}>결함</span>
        </div>
      </div>
      <p className="quality-readout">
        {tooltip ??
          (available
            ? '막대에 마우스를 올리거나 Tab으로 선택하면 건수와 비율을 확인할 수 있습니다.'
            : '라인·공정별 집계는 API 연결 확인이 필요합니다.')}
      </p>
      <div id="adminLines">
        <svg
          viewBox="0 0 1000 365"
          role="group"
          aria-label="선택 기간 라인·공정별 정상·판단 보류·결함 비율"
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
          {groups.map((g, i) => {
            const x = 65 + (i + 0.5) * groupWidth,
              left = x - barWidth / 2,
              okRate =
                available && g.c.total
                  ? ((g.c.ok / g.c.total) * 100).toFixed(1) + '%'
                  : '—'
            let bottom = 300
            const desc = `${g.l}라인 ${g.p}공정: 정상률 ${okRate}, 정상 ${g.c.ok}건 · 판단 보류 ${g.c.hold}건 · 결함 ${g.c.ng}건 / 전체 ${g.c.total}건`
            return (
              <g
                key={g.l + g.p}
                className="quality-column"
                tabIndex={0}
                role="img"
                aria-label={available ? desc : '집계 연결 대기'}
                onMouseEnter={() =>
                  setTooltip(available ? desc : '집계 연결 대기')
                }
                onMouseLeave={() => setTooltip(null)}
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
                  fill="var(--ink)"
                  fontSize="22"
                  fontWeight="600"
                >
                  {okRate}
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
                                  ng: 'var(--ng)',
                                  hold: 'var(--hold)',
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
                  fill="var(--ink)"
                  fontSize="16"
                  fontWeight="600"
                >
                  {g.l}라인 {g.p}공정
                </text>
                <text
                  x={x}
                  y="353"
                  textAnchor="middle"
                  fill="var(--secondary)"
                  fontSize="14"
                >
                  전체 {available ? g.c.total : '—'}건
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
      const key = r.line + ' ' + r.proc + '공정'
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
