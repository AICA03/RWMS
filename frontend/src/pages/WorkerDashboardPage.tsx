// S-01 작업자 통계(오늘 작업 현황). reference-v43.html 의 #viewDashboard(작업자 보기)를 선언형 React 로 옮기고 API 에 연결했다.
// 스타일은 v82.css 의 원본 클래스(dash-heading·summary-rail·today-layout·briefing·line-row·trend-section·result-series)를 그대로 쓴다.
//
// 집계 근거 (API 계약은 바꾸지 않았다). 화면 집계는 확정 판정(st) 기준(팀 결정 10-26), 서버 통계는 모델 판정 기준
// - 서버는 로그인한 작업자의 담당 범위로 /api/stats·/api/inspections 를 걸러 준다.
// - 전체 작업 기준(주간/야간 선택 없음): 오늘 판정 현황·기간 추세·결함 유형은 GET /api/stats(기준일·선택 기간·결함 기간)
// - 주간/야간을 고르면 서버에 시간대 필터가 없어 GET /api/inspections(최대 1,000건)로 화면에서 센다
// - 확인 필요(조치 없는 결함·보류)·조치 기록·공정별 불량률은 /api/inspections 로 센다
// - 기준일: 담당 범위의 가장 최근 판정 날짜(없으면 오늘)
import { useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  getStats,
  listInspections,
  listProcesses,
  type InspectionOut,
  type ProcessOut,
  type StatsOut,
} from '../api/inspections'
import { useSession } from '../auth/session'
import { Defects } from '../v82/Charts'
import { statusPie } from '../v82/statusPie.js'
import {
  DEFECT_ORDER,
  toRecord,
  type Lookup,
  type Record_,
} from './result-model'
import './WorkerDashboardPage.css'

const CODE2KO: Record<string, string> = {
  C01: '기공',
  C02: '스패터',
  C03: '언더컷',
  C04: '오버랩',
  C05: '과볼록',
  C06: '과용입',
  C07: '융합 불량',
  C08: '용락',
  C09: '크레이터 균열',
}
const COLORS = {
  ok: 'var(--ok)',
  ng: 'var(--ng)',
  hold: 'var(--hold)',
} as const
const NAMES = { ok: '정상', ng: '결함', hold: '판단 보류' } as const
type Shift = 'all' | 'day' | 'night'
const SHIFT_LABEL: Record<Shift, string> = {
  all: '전체 작업',
  day: '주간작업',
  night: '야간작업',
}
type Counts = { total: number; ok: number; ng: number; hold: number }
const todayKst = () =>
  new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
const offset = (date: string, days: number) => {
  const d = new Date(date + 'T12:00:00Z')
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}
const dayList = (a: string, b: string) => {
  const out: string[] = []
  for (let d = a; d <= b && out.length < 400; d = offset(d, 1)) out.push(d)
  return out
}
const count = (rows: Record_[]): Counts => ({
  total: rows.length,
  ok: rows.filter((r) => r.st === 'ok').length,
  ng: rows.filter((r) => r.st === 'ng').length,
  hold: rows.filter((r) => r.st === 'hold').length,
})
const fromStats = (s: StatsOut): Counts => ({
  total: s.total,
  ok: s.normal,
  ng: s.defect,
  hold: s.hold,
})
const shiftOk = (r: Record_, shift: Shift) => {
  if (shift === 'all') return true
  const h = Number(r.time.slice(0, 2))
  const day = h >= 6 && h < 18
  return shift === 'day' ? day : !day
}
const rate = (c: Counts) => (c.total ? (c.ng / c.total) * 100 : 0)

export default function WorkerDashboardPage() {
  const { user } = useSession()
  const [data, setData] = useState<{
    inspections: InspectionOut[]
    processes: ProcessOut[]
  } | null>(null)
  const [loadError, setLoadError] = useState('')
  useEffect(() => {
    const c = new AbortController()
    Promise.all([listInspections(c.signal), listProcesses(c.signal)])
      .then(([inspections, processes]) => setData({ inspections, processes }))
      .catch((e) => {
        if (!c.signal.aborted)
          setLoadError(
            e instanceof Error ? e.message : '통계를 불러오지 못했습니다.',
          )
      })
    return () => c.abort()
  }, [])
  const records = useMemo(() => {
    if (!data) return []
    const look: Lookup = { processes: {}, users: {}, tasks: {}, calls: {} }
    for (const p of data.processes) look.processes[p.process_id] = p
    return data.inspections.map((x) => toRecord(x, look))
  }, [data])
  const dates = useMemo(() => records.map((r) => r.date).sort(), [records])
  const spanFrom = dates[0] ?? todayKst()
  const base = dates.at(-1) ?? todayKst()

  const [shift, setShift] = useState<Shift>('all')
  const [period, setPeriod] = useState('all')
  const [fromIn, setFromIn] = useState('')
  const [toIn, setToIn] = useState('')
  const [range, setRange] = useState<{ from: string; to: string } | null>(null)
  const [rangeError, setRangeError] = useState('')
  const [dPeriod, setDPeriod] = useState('all')
  const [dFromIn, setDFromIn] = useState('')
  const [dToIn, setDToIn] = useState('')
  const [dRange, setDRange] = useState<{ from: string; to: string } | null>(
    null,
  )
  const [dError, setDError] = useState('')
  const [hover, setHover] = useState<number | null>(null)
  const from = range?.from ?? spanFrom,
    to = range?.to ?? base
  const dFrom = dRange?.from ?? spanFrom,
    dTo = dRange?.to ?? base

  // 서버 집계
  const [stats, setStats] = useState<{
    key: string
    today: StatsOut
    range: StatsOut
    defects: StatsOut
  } | null>(null)
  const statsKey = `${base}|${from}|${to}|${dFrom}|${dTo}`
  useEffect(() => {
    if (!data) return
    const c = new AbortController()
    Promise.all([
      getStats(base, base, c.signal),
      getStats(from, to, c.signal),
      getStats(dFrom, dTo, c.signal),
    ])
      .then(([today, r, d]) =>
        setStats({ key: statsKey, today, range: r, defects: d }),
      )
      .catch(() => {
        /* 서버 집계를 못 받으면 아래에서 inspections 로 센다 */
      })
    return () => c.abort()
  }, [data, base, from, to, dFrom, dTo, statsKey])
  const live = stats && stats.key === statsKey ? stats : null
  const useServer = shift === 'all' && !!live

  const scoped = records.filter((r) => shiftOk(r, shift))
  const todayRows = scoped.filter((r) => r.date === base)
  const d = useServer ? fromStats(live.today) : count(todayRows)
  const waiting = records.filter((r) => !r.memo && r.st !== 'ok').length
  const recorded = records.filter((r) => r.memo).length

  // 브리핑: 기준일 이전 일평균과 비교, 가장 많은 결함 유형, 결함 많은 공정
  const prevDays = Math.max(1, dayList(spanFrom, base).length - 1)
  const avg =
    scoped.filter((r) => r.date < base && r.st === 'ng').length / prevDays
  const diff = d.ng - avg
  const defectCounts: Record<string, number> = {}
  scoped.forEach((r) =>
    r.probs.forEach(
      ([k, v]) => v >= r.cut && (defectCounts[k] = (defectCounts[k] || 0) + 1),
    ),
  )
  const topDefect = Object.entries(defectCounts).sort((a, b) => b[1] - a[1])[0]
  const placeNg: Record<string, number> = {}
  scoped
    .filter((r) => r.st === 'ng')
    .forEach((r) => (placeNg[r.where] = (placeNg[r.where] || 0) + 1))
  const topPlace = Object.entries(placeNg).sort((a, b) => b[1] - a[1])[0]

  // 내 담당 공정별 불량률
  const myProcs = (data?.processes ?? []).filter((p) =>
    user?.process_ids.includes(p.process_id),
  )
  const procRows = myProcs.map((p) => {
    const all = scoped.filter((r) => r.processId === p.process_id)
    const ng = all.filter((r) => r.st === 'ng').length
    return {
      name: `${p.line_code}라인 ${p.process_no}공정`,
      ng,
      total: all.length,
      rate: all.length ? (ng / all.length) * 100 : 0,
    }
  })

  // 기간 추세
  const trendDays = dayList(from, to)
  const trend = trendDays.map((date) => {
    const s = useServer
      ? live.range.daily.find((x) => x.date === date)
      : undefined
    const c: Counts = s
      ? {
          total: s.normal + s.defect + s.hold,
          ok: s.normal,
          ng: s.defect,
          hold: s.hold,
        }
      : count(scoped.filter((r) => r.date === date))
    return { date, ...c }
  })
  const hasTrend = trend.some((r) => r.total > 0)
  const trendTotal = trend.reduce((n, r) => n + r.total, 0)
  const trendNg = trend.reduce((n, r) => n + r.ng, 0)

  // 결함 유형(선택 기간)
  const dRows = scoped.filter((r) => r.date >= dFrom && r.date <= dTo)
  const ranked: [string, number][] = DEFECT_ORDER.map((name) => [
    name,
    useServer
      ? (live.defects.defects.find((x) => CODE2KO[x.defect_code] === name)
          ?.count ?? 0)
      : dRows.filter(
          (r) => (r.probs.find(([n]) => n === name)?.[1] ?? 0) >= r.cut,
        ).length,
  ])
  ranked.sort((a, b) => b[1] - a[1])
  const dTotal = useServer ? live.defects.total : dRows.length

  function preset(value: string, set: (f: string, t: string) => void) {
    const b = base
    const weekStart = offset(b, -((new Date(b + 'T12:00:00').getDay() + 6) % 7))
    const map: Record<string, [string, string] | null> = {
      today: [b, b],
      all: [spanFrom, b],
      '7': [offset(b, -6), b],
      '30': [offset(b, -29), b],
      week: [weekStart, b],
      month: [b.slice(0, 7) + '-01', b],
      custom: null,
    }
    const v = map[value]
    if (v) set(v[0], v[1])
  }
  function submitRange(e: FormEvent) {
    e.preventDefault()
    const f = fromIn || from,
      t = toIn || to
    if (f > t) {
      setRangeError('시작일이 종료일보다 늦습니다. 기간을 다시 선택해 주세요.')
      return
    }
    setRangeError('')
    setRange({ from: f, to: t })
  }
  function submitDefects(e: FormEvent) {
    e.preventDefault()
    const f = dFromIn || dFrom,
      t = dToIn || dTo
    if (f > t) {
      setDError('시작일이 종료일보다 늦습니다.')
      return
    }
    setDError('')
    setDRange({ from: f, to: t })
  }

  if (loadError)
    return (
      <section className="wd-state" role="alert">
        <p>{loadError}</p>
        <p>서버 연결을 확인한 뒤 새로고침해 주세요.</p>
      </section>
    )
  if (!data)
    return (
      <p className="wd-state" role="status">
        통계를 불러오고 있습니다.
      </p>
    )

  const scopeText = myProcs.length
    ? '· 내 담당 ' +
      Object.entries(
        myProcs.reduce<Record<string, string[]>>((acc, p) => {
          ;(acc[p.line_code] ??= []).push(String(p.process_no))
          return acc
        }, {}),
      )
        .map(([l, ps]) => `${l}라인 ${ps.join('·')}공정`)
        .join(' / ')
    : ''
  const baseDay = new Date(base + 'T12:00:00')
  const tiles: [string, string | number, string, string, string][] = [
    ['오늘 작업', d.total, '건', '', 'ok'],
    [
      '오늘 불량률',
      rate(d).toFixed(1),
      '%',
      `결함 ${d.ng}건 / 전체 ${d.total}건`,
      'ng',
    ],
    ['확인 필요', waiting, '건', '판정 미완료', 'hold'],
    ['조치 기록', recorded, '건', '기록 보유', 'purple'],
    ['생성된 보고서', '—', '', '관리자 화면에서 확인', 'blue'],
  ]

  return (
    <section id="viewDashboard" className="wd">
      <header className="dash-heading">
        <div>
          <h1>
            오늘 작업 현황 <small className="wd-scope">{scopeText}</small>
          </h1>
          <p>
            {baseDay.toLocaleDateString('ko-KR', {
              year: 'numeric',
              month: 'long',
              day: 'numeric',
              weekday: 'long',
            })}
          </p>
        </div>
        <div className="shift-picker" aria-label="작업 구분">
          {(['all', 'day', 'night'] as Shift[]).map((s) => (
            <button
              key={s}
              type="button"
              aria-pressed={shift === s}
              onClick={() => setShift(s)}
            >
              {SHIFT_LABEL[s]}
            </button>
          ))}
        </div>
      </header>
      <div className="dash-body">
        <aside className="summary-rail" aria-label="작업 요약">
          {tiles.map(([label, value, unit, note, tone]) => (
            <section key={label} className={`summary-item tone-${tone}`}>
              <h2>{label}</h2>
              <strong>
                {value}
                <small>{unit}</small>
              </strong>
              <p>{note}</p>
            </section>
          ))}
        </aside>
        <div className="dash-main">
          <div className="today-layout">
            <div className="today-copy">
              <h2>오늘 작업 건수</h2>
              <strong className="big-total">
                {d.total}
                <small>건</small>
              </strong>
              <p>
                정상부터 판단 보류까지
                <br />
                오늘의 작업을 한눈에 확인하세요.
              </p>
              <p>{SHIFT_LABEL[shift]} 기준</p>
            </div>
            <div
              id="todayLegend"
              className="today-legend"
              dangerouslySetInnerHTML={{ __html: statusPie(d, false) }}
            />
            <section className="briefing">
              <h2>오늘의 브리핑</h2>
              <span className="brief-tag">AI 요약</span>
              <div>
                <p>
                  오늘 결함은 <strong>{d.ng}건</strong> 탐지되었습니다. 이전
                  기간 일평균 {avg.toFixed(1)}건 대비{' '}
                  <strong>
                    {Math.abs(diff).toFixed(1)}건{' '}
                    {diff >= 0 ? '더 많이' : '더 적게'}
                  </strong>{' '}
                  발생했습니다.
                </p>
                <p>
                  가장 많이 탐지된 유형은{' '}
                  <strong>{topDefect ? topDefect[0] : '없음'}</strong>입니다.{' '}
                  {topPlace ? (
                    <>
                      <strong>{topPlace[0]}</strong>의 결함 작업을 우선 확인하고
                      설비·용접 조건을 점검해 주세요.
                    </>
                  ) : (
                    '현재 점검 권고 대상이 없습니다.'
                  )}
                </p>
                <p className="brief-foot">
                  원인은 추가 확인 필요
                  <br />
                  비교 기준: 기준일 이전 일평균
                </p>
              </div>
            </section>
          </div>

          <section className="line-section" style={{ margin: '24px 0 0' }}>
            <h2>불량 발생 탐지 라인</h2>
            <p>내 담당 공정 · 공정별 전체 작업 대비 불량률</p>
            <div>
              {procRows.length ? (
                procRows.map((p) => (
                  <div key={p.name} className="line-row">
                    <div>
                      <strong>{p.name}</strong>
                      <span>
                        불량 {p.ng}건 / 전체 {p.total}건 · 불량률{' '}
                        {p.rate.toFixed(1)}%
                      </span>
                    </div>
                    <div className="line-track">
                      <i style={{ width: p.rate.toFixed(1) + '%' }} />
                    </div>
                  </div>
                ))
              ) : (
                <p>담당 공정이 없습니다.</p>
              )}
            </div>
          </section>

          <section className="trend-section">
            <div className="trend-head">
              <h2>결함 결과별 탐지건수</h2>
              <span className="combo-legend">
                단위: 건 · 그래프별 세로축 범위 상이
              </span>
            </div>
            <form className="period-form" onSubmit={submitRange}>
              <label>
                조회 기간
                <select
                  value={period}
                  onChange={(e) => {
                    setPeriod(e.target.value)
                    preset(e.target.value, (f, t) => {
                      setFromIn(f)
                      setToIn(t)
                    })
                  }}
                >
                  <option value="today">오늘</option>
                  <option value="all">전체 기간</option>
                  <option value="7">최근 7일</option>
                  <option value="30">최근 30일</option>
                  <option value="week">이번 주</option>
                  <option value="month">이번 달</option>
                  <option value="custom">직접 선택</option>
                </select>
              </label>
              <label>
                시작일
                <input
                  type="date"
                  required
                  value={fromIn || from}
                  onChange={(e) => {
                    setFromIn(e.target.value)
                    setPeriod('custom')
                  }}
                />
              </label>
              <label>
                종료일
                <input
                  type="date"
                  required
                  value={toIn || to}
                  onChange={(e) => {
                    setToIn(e.target.value)
                    setPeriod('custom')
                  }}
                />
              </label>
              <button type="submit">조회</button>
            </form>
            <p className="filter-error" role="alert">
              {rangeError}
            </p>
            <div className="trend-head">
              <div>
                <span>
                  {from} — {to} · {SHIFT_LABEL[shift]}
                </span>
                <strong className="trend-value">
                  {trendTotal.toLocaleString('ko-KR')}
                  <small>건</small>
                </strong>
              </div>
              <span>
                {hasTrend ? (
                  <>
                    <span>기간 전체 불량률</span>
                    <strong className="period-rate">
                      {(trendTotal ? (trendNg / trendTotal) * 100 : 0).toFixed(
                        1,
                      )}
                      %
                    </strong>
                    <small>
                      결함 {trendNg}건 / 전체 {trendTotal}건
                    </small>
                  </>
                ) : (
                  '기간 전체 불량률 —'
                )}
              </span>
            </div>
            <div className="trend-chart">
              {hasTrend ? (
                <>
                  <div id="dateReadout" aria-live="polite">
                    {hover !== null && trend[hover]
                      ? `${trend[hover].date} · 결함 ${trend[hover].ng}건 · 판단 보류 ${trend[hover].hold}건 · 정상 ${trend[hover].ok}건`
                      : '날짜별 탐지 건수'}
                  </div>
                  {(['ng', 'hold', 'ok'] as const).map((k) => (
                    <TrendSeries
                      key={k}
                      k={k}
                      rows={trend}
                      hover={hover}
                      onHover={setHover}
                    />
                  ))}
                </>
              ) : (
                <div className="empty-dashboard">
                  선택한 기간에 데이터가 없습니다.
                  <br />
                  {spanFrom} — {base} 사이로 기간을 선택해 주세요.
                </div>
              )}
            </div>
            <p className="chart-note">
              불량률 = 결함 작업 건수 ÷ 전체 작업 건수 × 100 · 판단 보류는
              분모에 포함하며 불량 건수에는 포함하지 않습니다.
              <br />
              화면 집계는 확정 판정(작업자 최종 판정, 없으면 모델 판정) 기준 ·
              서버 통계는 모델 판정 기준이라 숫자가 다를 수 있습니다.
            </p>
          </section>

          <div className="dashboard-bottom">
            <section>
              <h2>주요 결함 유형</h2>
              <p>선택 기간의 기준 초과 빈도 · 복수 결함 중복 집계</p>
              <form className="period-form" onSubmit={submitDefects}>
                <label>
                  조회 기간
                  <select
                    value={dPeriod}
                    onChange={(e) => {
                      setDPeriod(e.target.value)
                      preset(e.target.value, (f, t) => {
                        setDFromIn(f)
                        setDToIn(t)
                      })
                    }}
                  >
                    <option value="all">전체 기간</option>
                    <option value="7">최근 7일</option>
                    <option value="30">최근 30일</option>
                    <option value="month">이번 달</option>
                    <option value="custom">직접 선택</option>
                  </select>
                </label>
                <label>
                  시작일
                  <input
                    type="date"
                    required
                    value={dFromIn || dFrom}
                    onChange={(e) => {
                      setDFromIn(e.target.value)
                      setDPeriod('custom')
                    }}
                  />
                </label>
                <label>
                  종료일
                  <input
                    type="date"
                    required
                    value={dToIn || dTo}
                    onChange={(e) => {
                      setDToIn(e.target.value)
                      setDPeriod('custom')
                    }}
                  />
                </label>
                <button type="submit">조회</button>
              </form>
              <p role="alert">{dError}</p>
              <p>
                {dFrom} — {dTo} · 작업 {dTotal}건
              </p>
              <div
                id="defectWrap"
                style={{
                  position: 'relative',
                  maxWidth: 'calc(100vw / var(--pz, 1) - 96px)',
                }}
              >
                <Defects ranked={ranked} hasRows={dTotal > 0} />
              </div>
            </section>
          </div>
        </div>
      </div>
    </section>
  )
}

/** 결함·판단 보류·정상 각각의 일별 꺾은선 — 원본 drawTrend() 의 한 시리즈 */
function TrendSeries({
  k,
  rows,
  hover,
  onHover,
}: {
  k: 'ok' | 'ng' | 'hold'
  rows: (Counts & { date: string })[]
  hover: number | null
  onHover: (i: number | null) => void
}) {
  const max = Math.max(2, Math.ceil(Math.max(...rows.map((r) => r[k])) / 2) * 2)
  const total = rows.reduce((n, r) => n + r[k], 0)
  const x = (i: number) => 60 + ((i + 0.5) * 940) / rows.length
  const pts = rows.map((r, i) => [x(i), 130 - (r[k] / max) * 100] as const)
  const color = COLORS[k]
  const h = hover !== null && hover < rows.length ? hover : null
  return (
    <section className="result-series">
      <div className="series-title" style={{ color }}>
        <strong>{NAMES[k]}</strong>
        <span>
          기간 합계 <b>{total}건</b>
        </span>
      </div>
      <svg
        viewBox="0 0 1040 166"
        role="group"
        aria-label={`${NAMES[k]} 일별 탐지 건수`}
      >
        {[0, max / 2, max].map((n) => (
          <g key={n}>
            <text
              x="44"
              y={135 - (n / max) * 100}
              textAnchor="end"
              fill="var(--secondary)"
              fontSize="13"
            >
              {n}
            </text>
            <path
              d={`M60 ${130 - (n / max) * 100} H1000`}
              stroke="var(--border)"
              strokeDasharray="3 7"
            />
          </g>
        ))}
        <defs>
          <linearGradient id={`wd-area-${k}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.3" />
            <stop offset="100%" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
        <path
          className="series-area"
          d={`M ${pts[0][0]} 130 L ${pts.map((p) => p.join(' ')).join(' L ')} L ${pts[pts.length - 1][0]} 130 Z`}
          fill={`url(#wd-area-${k})`}
        />
        <polyline
          points={pts.map((p) => p.join(',')).join(' ')}
          fill="none"
          stroke={color}
          strokeWidth="2"
        />
        {rows.map((r, i) => (
          <rect
            key={r.date}
            className="date-zone"
            tabIndex={0}
            x={60 + (i * 940) / rows.length}
            y="15"
            width={940 / rows.length}
            height="120"
            fill="transparent"
            aria-label={`${r.date} ${NAMES[k]} ${r[k]}건`}
            onMouseEnter={() => onHover(i)}
            onFocus={() => onHover(i)}
            onMouseLeave={() => onHover(null)}
            onBlur={() => onHover(null)}
          >
            <title>
              {r.date} {r[k]}건
            </title>
          </rect>
        ))}
        {rows.map((r, i) =>
          rows.length <= 7 ||
          i === 0 ||
          i === rows.length - 1 ||
          i === Math.floor(rows.length / 2) ? (
            <text
              key={r.date}
              x={x(i)}
              y="159"
              textAnchor="middle"
              fill="var(--secondary)"
              fontSize="13"
            >
              {r.date.slice(5)}
            </text>
          ) : null,
        )}
        {h !== null && (
          <>
            <line
              x1={pts[h][0]}
              x2={pts[h][0]}
              y1="15"
              y2="130"
              stroke={color}
              strokeDasharray="2 3"
              pointerEvents="none"
            />
            <circle
              cx={pts[h][0]}
              cy={pts[h][1]}
              r="4"
              fill={color}
              stroke="var(--surface-soft)"
              strokeWidth="2"
              pointerEvents="none"
            />
          </>
        )}
      </svg>
      {h !== null && (
        <div className="trend-tooltip" role="status">
          {rows[h].date} {NAMES[k]} {rows[h][k]}건
        </div>
      )}
    </section>
  )
}
