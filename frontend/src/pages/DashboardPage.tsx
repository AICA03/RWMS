// S-01 관리자 통계(작업 현황). reference-v43.html 의 #adminPane 을 선언형 React 로 옮기고 실제 API 에 연결한 화면.
// 차트 부품(Pie·Spark·Defects·BeadQuality·TrendBadge)은 v82/Charts.tsx 를 그대로 쓰고, 집계 계산만 여기서 한다.
//
// 집계 근거 (API 계약은 바꾸지 않았다)
// - 전체 작업·불량률 타일, 판정 현황(전체 범위), 주요 결함 유형(전체 범위), 오늘 결함 수·이전 30일 평균: GET /api/stats
// - 라인·공정·작업자로 좁힌 판정 현황·결함 유형, 라인·공정별 품질 현황, 미처리 호출·조치 기록 타일, 브리핑의
//   우선 확인 위치: 서버에 그 집계가 없어 GET /api/inspections(최대 1,000건)·/api/calls 를 화면에서 센다
// - 기준일: 오늘(한국 시간). 11-23 전에는 가장 최근 판정 날짜였는데, 판정이 없는 날에는 지난 날짜에 멈춰 보였다
import { CountUp } from '../design/CountUp'
import { type FormEvent, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import {
  getStats,
  listCalls,
  listInspections,
  listProcesses,
  listUsers,
  markCallCompleted,
  type CallOut,
  type InspectionOut,
  type ProcessOut,
  type StatsOut,
  type UserOut,
} from '../api/inspections'
import { ApiError } from '../api/client'
import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import { BeadQuality, Defects, Spark, TrendBadge } from '../v82/Charts'
import { SweepPie } from '../design/SweepPie'
import { SIDES, sideOfProcess } from './side'
import './DashboardPage.css'
import {
  callPending,
  callRequester,
  callsByInspection,
  DEFECT_ORDER,
  kst,
  MODEL_LABEL,
  toRecord,
  type Lookup,
  type Record_,
} from './result-model'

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
  C11: '편용접',
}
const dateOffset = (date: string, days: number) => {
  const d = new Date(date + 'T12:00:00Z')
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}
const todayKst = () =>
  new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
type Counts = { total: number; ok: number; ng: number; hold: number }
// 집계 기준은 확정 판정(st: 작업자 최종 판정이 있으면 그것, 없으면 모델 판정) — 팀 결정 10-26.
// 서버 통계(/api/stats)는 모델 판정(status) 기준이라 서버 집계를 쓰는 칸과 숫자가 다를 수 있다 (API_REQUESTS 4절에 final 옵션 요청).
const count = (rows: Record_[]): Counts => ({
  total: rows.length,
  ok: rows.filter((r) => r.st === 'ok').length,
  ng: rows.filter((r) => r.st === 'ng').length,
  hold: rows.filter((r) => r.st === 'hold').length,
})
const statsCounts = (s: StatsOut): Counts => ({
  total: s.total,
  ok: s.normal,
  ng: s.defect,
  hold: s.hold,
})

type Loaded = {
  inspections: InspectionOut[]
  processes: ProcessOut[]
  users: UserOut[]
  calls: CallOut[]
}
type StatsSet = {
  range: StatsOut
  month: StatsOut
  previous: StatsOut
  today: StatsOut
  before: StatsOut
}

export default function DashboardPage() {
  const navigate = useNavigate()
  const [data, setData] = useState<Loaded | null>(null)
  const [loadError, setLoadError] = useState('')
  const [notice, setNotice] = useNotice()
  const bodyRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const body = bodyRef.current
    if (!body || typeof ResizeObserver === 'undefined') return
    const heights = new Map<Element, number>()
    const ro = new ResizeObserver((entries) => {
      for (const entry of entries)
        heights.set(entry.target, entry.contentRect.height)
      body.style.setProperty(
        '--dash-heading-content-height',
        `${Math.max(...heights.values())}px`,
      )
    })
    body.querySelectorAll('.dash-scope-content').forEach((el) => ro.observe(el))
    return () => ro.disconnect()
  }, [data])
  // 3) 좌측 요약 레일 sticky — 레일이 뷰포트보다 길면 sticky 를 푼다
  const railRef = useRef<HTMLElement>(null)
  const [railTall, setRailTall] = useState(false)
  useEffect(() => {
    const el = railRef.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const check = () => setRailTall(el.offsetHeight + 48 > window.innerHeight)
    check()
    const ro = new ResizeObserver(check)
    ro.observe(el)
    window.addEventListener('resize', check)
    return () => {
      ro.disconnect()
      window.removeEventListener('resize', check)
    }
    // data 가 오기 전에는 로딩 화면이라 레일이 없다 — 레일이 생긴 뒤 다시 건다
  }, [data])
  useEffect(() => {
    const c = new AbortController()
    Promise.all([
      listInspections(c.signal),
      listProcesses(c.signal),
      listUsers(c.signal),
      listCalls(c.signal),
    ])
      .then(([inspections, processes, users, calls]) =>
        setData({ inspections, processes, users, calls }),
      )
      .catch((e) => {
        if (!c.signal.aborted)
          setLoadError(
            e instanceof Error ? e.message : '통계를 불러오지 못했습니다.',
          )
      })
    return () => c.abort()
  }, [])

  const look = useMemo<Lookup>(() => {
    const l: Lookup = { processes: {}, users: {}, tasks: {}, calls: {} }
    if (!data) return l
    for (const p of data.processes) l.processes[p.process_id] = p
    for (const u of data.users) l.users[u.user_id] = `${u.login_id} ${u.name}`
    l.calls = callsByInspection(data.calls)
    return l
  }, [data])
  const records = useMemo(
    () => (data ? data.inspections.map((x) => toRecord(x, look)) : []),
    [data, look],
  )
  const base = todayKst()
  const monthStart = dateOffset(base, -29),
    previousStart = dateOffset(monthStart, -30),
    previousEnd = dateOffset(monthStart, -1)

  // ── 조회 조건 ──
  const [line, setLine] = useState('all'),
    // 11-09: 공정 번호(1~3) 선택은 RH/LH 전환으로 없앰 — 집계 조건은 '전체' 고정
    [proc] = useState('all'),
    [worker, setWorker] = useState('all'),
    [period, setPeriod] = useState('today'),
    [from, setFrom] = useState(''),
    [to, setTo] = useState(''),
    [range, setRange] = useState<{ start: string; end: string } | null>(null),
    [formError, setFormError] = useState('')
  const start = range?.start ?? base,
    end = range?.end ?? base
  const fromValue = from || base,
    toValue = to || base

  // ── 서버 집계 (/api/stats) ──
  const [stats, setStats] = useState<{ key: string; value: StatsSet } | null>(
    null,
  )
  const [statsFail, setStatsFail] = useState<{
    key: string
    message: string
  } | null>(null)
  // 조회 범위 집계에만 공정·작업자 조건을 서버로 넘긴다.
  // 11-11: 상태 line 은 공정 code('RH'|'LH'|'all') — 서버에는 그 공정의 process_id 로 보낸다(line_code 는 없어짐)
  const processId =
    line !== 'all'
      ? data?.processes.find((p) => sideOfProcess(p) === line)?.process_id
      : undefined
  const clientOnly = proc !== 'all' && processId === undefined
  const userId = worker !== 'all' ? Number(worker) : undefined
  const statsKey = `${start}|${end}|${base}|${processId}|${userId}`
  useEffect(() => {
    if (!data) return
    const c = new AbortController()
    Promise.all([
      getStats(start, end, c.signal, {
        process_id: processId,
        user_id: userId,
      }),
      getStats(monthStart, base, c.signal),
      getStats(previousStart, previousEnd, c.signal),
      getStats(base, base, c.signal),
      getStats(dateOffset(base, -30), dateOffset(base, -1), c.signal),
    ])
      .then(([rangeS, month, previous, today, before]) =>
        setStats({
          key: statsKey,
          value: { range: rangeS, month, previous, today, before },
        }),
      )
      .catch((e) => {
        if (!c.signal.aborted)
          setStatsFail({
            key: statsKey,
            message: e instanceof Error ? e.message : '통계 조회 실패',
          })
      })
    return () => c.abort()
  }, [
    data,
    start,
    end,
    base,
    monthStart,
    previousStart,
    previousEnd,
    statsKey,
    processId,
    userId,
  ])
  const live = stats && stats.key === statsKey ? stats.value : null
  const statsError =
    statsFail && statsFail.key === statsKey ? statsFail.message : ''

  // ── 화면 집계 (라인·공정·작업자 범위) ──
  const workers = data ? data.users.filter((u) => u.role === 'WORKER') : []
  const selectedWorker = workers.find((u) => String(u.user_id) === worker)
  const allows = (l: string) =>
    worker === 'all' ||
    !!selectedWorker?.process_ids.some((id) => {
      const pr = look.processes[id]
      return pr && sideOfProcess(pr) === l
    })
  const scoped = records.filter(
    (r) =>
      (line === 'all' || r.line === line) &&
      (proc === 'all' || r.proc === proc) &&
      allows(r.line),
  )
  const rows = scoped.filter((r) => r.date >= start && r.date <= end)
  const month = records.filter((r) => r.date >= monthStart && r.date <= base)
  const previous = records.filter(
    (r) => r.date >= previousStart && r.date <= previousEnd,
  )
  const dates = Array.from({ length: 30 }, (_, i) => dateOffset(monthStart, i))
  const dailyOf = (s: StatsOut | undefined, d: string) =>
    s?.daily.find((x) => x.date === d)

  // 판정 현황·결함 유형: 서버 집계, 서버가 못 좁히는 조건(공정만 선택)이면 화면 집계
  const counts: Counts = clientOnly
    ? count(rows)
    : live
      ? statsCounts(live.range)
      : count(rows)
  const ranked: [string, number][] = DEFECT_ORDER.map((name) => [
    name,
    clientOnly || !live
      ? rows.filter((r) => r.probs.some(([n, , , over]) => n === name && over))
          .length
      : (live.range.defects.find((d) => CODE2KO[d.defect_code] === name)
          ?.count ?? 0),
  ])
  ranked.sort((a, b) => b[1] - a[1])

  // 요약 레일(전체 라인 기준 · 조회 선택과 무관)
  const monthCounts = live ? statsCounts(live.month) : count(month)
  const prevCounts = live ? statsCounts(live.previous) : count(previous)
  const rate = (c: Counts) => (c.total ? (c.ng / c.total) * 100 : 0)
  const metrics = [
    {
      name: '전체 작업',
      tone: 'ok',
      unit: '건',
      value: monthCounts.total,
      old: prevCounts.total,
      daily: dates.map((d) => {
        const x = dailyOf(live?.month, d)
        return x
          ? x.normal + x.defect + x.hold
          : month.filter((r) => r.date === d).length
      }),
      note: '전체 공정',
    },
    {
      name: '불량률',
      tone: 'ng',
      unit: '%',
      value: rate(monthCounts),
      old: rate(prevCounts),
      daily: dates.map((d) => {
        const x = dailyOf(live?.month, d)
        if (x) {
          const t = x.normal + x.defect + x.hold
          return t ? (x.defect / t) * 100 : 0
        }
        return rate(count(month.filter((r) => r.date === d)))
      }),
      note: `결함 ${monthCounts.ng}건 / 전체 ${monthCounts.total}건`,
      percentage: true,
      inverse: true,
    },
    {
      name: '미처리 호출',
      tone: 'hold',
      unit: '건',
      value: month.filter((r) => callPending(r.call)).length,
      old: previous.filter((r) => callPending(r.call)).length,
      daily: dates.map(
        (d) => month.filter((r) => r.date === d && callPending(r.call)).length,
      ),
      note: '기간 내 작업의 호출 · 관리자 완료 대기',
      inverse: true,
    },
    {
      name: '조치 기록',
      tone: 'purple',
      unit: '건',
      value: month.filter((r) => r.memo).length,
      old: previous.filter((r) => r.memo).length,
      daily: dates.map(
        (d) => month.filter((r) => r.date === d && r.memo).length,
      ),
      note: '기간 내 작업 · 기록 보유',
    },
  ]
  const hasPrevious = prevCounts.total > 0

  // 오늘의 브리핑 (기준일 · 전체 범위)
  const todayRows = records.filter((r) => r.date === base)
  const todayNg = live ? live.today.defect : count(todayRows).ng
  const todayHold = live ? live.today.hold : count(todayRows).hold
  const beforeTotal = live ? live.before.total : 0
  const average = (live ? live.before.defect : 0) / 30
  const delta = Number((todayNg - average).toFixed(1))
  const places: Record<string, number> = {}
  todayRows
    .filter((r) => r.st === 'ng')
    .forEach((r) => (places[r.where] = (places[r.where] || 0) + 1))
  const highest = Math.max(0, ...Object.values(places))
  const leaders = Object.keys(places).filter((k) => places[k] === highest)
  const typeCounts: Record<string, number> = {}
  todayRows
    .filter((r) => r.st === 'ng')
    .forEach((r) =>
      r.probs.forEach(([n, , , over]) => {
        if (over) typeCounts[n] = (typeCounts[n] || 0) + 1
      }),
    )
  const topCount = Math.max(0, ...Object.values(typeCounts))
  const topTypes = Object.keys(typeCounts).filter(
    (k) => typeCounts[k] === topCount,
  )
  const short = (items: string[], unit: string) =>
    items[0] + (items.length > 1 ? ` 외 ${items.length - 1}${unit}` : '')

  // 관리자 호출(선택 범위 · 기간 무관)
  const calls = (data?.calls ?? [])
    .filter((c) => {
      const pr = look.processes[c.process_id]
      if (!pr) return false
      const l = sideOfProcess(pr)
      return (line === 'all' || l === line) && allows(l)
    })
    // 11-10 미완료 호출을 위로, 그 안에서는 최근 호출부터
    .sort((a, b) =>
      !a.completed_at !== !b.completed_at
        ? a.completed_at
          ? 1
          : -1
        : a.requested_at < b.requested_at
          ? 1
          : -1,
    )
  const recordOf = (id: number | null) =>
    id === null ? undefined : records.find((r) => r.id === id)

  async function completeCall(c: CallOut) {
    try {
      const next = await markCallCompleted(c.call_id)
      setData((d) =>
        d
          ? {
              ...d,
              calls: d.calls.map((x) =>
                x.call_id === next.call_id ? next : x,
              ),
            }
          : d,
      )
      setNotice('호출을 완료 처리했습니다.', 'success')
    } catch (e) {
      setNotice(
        e instanceof ApiError && e.status === 409
          ? '호출을 먼저 확인(접수)해야 완료할 수 있습니다. 분석 결과 화면에서 확인해 주세요.'
          : e instanceof Error
            ? e.message
            : '호출 완료 처리 실패',
        'error',
      )
    }
  }
  function choosePeriod(p: string) {
    setPeriod(p)
    if (p === 'custom') return
    setFrom(dateOffset(base, -({ today: 0, '7': 6, '30': 29 }[p] ?? 0)))
    setTo(base)
  }
  function submit(e: FormEvent) {
    e.preventDefault()
    if (!fromValue || !toValue || fromValue > toValue) {
      setFormError('시작일과 종료일을 확인해 주세요.')
      return
    }
    setFormError('')
    setRange({ start: fromValue, end: toValue })
  }
  const open = (r: Record_, callId: number) =>
    navigate(
      `/result?inspection_id=${encodeURIComponent(r.code)}&call_id=${callId}`,
    )

  if (loadError)
    return (
      <section className="dash-state" role="alert">
        <p>{loadError}</p>
        <p>서버 연결을 확인한 뒤 새로고침해 주세요.</p>
      </section>
    )
  if (!data)
    return (
      <p className="dash-state" role="status">
        통계를 불러오고 있습니다.
      </p>
    )

  return (
    <div id="viewDashboard">
      <div id="adminPane" style={{ display: 'block' }}>
        <header className="dash-heading">
          <div>
            <h1>작업 현황</h1>
            <p>관리자</p>
          </div>
          <p>기준일 {base}</p>
        </header>
        <div className="dash-body" ref={bodyRef}>
          <aside
            ref={railRef}
            className={'summary-rail' + (railTall ? ' is-tall' : '')}
            aria-labelledby="adminOverviewTitle"
          >
            <header className="dash-scope-heading">
              <div className="dash-scope-content">
                <h2 id="adminOverviewTitle">전체 운영 요약</h2>
                <p>전체 공정 · 최근 30일</p>
                <p className="dash-scope-dates">
                  {monthStart} — {base}
                </p>
              </div>
            </header>
            {metrics.map((m) => (
              <section className={`summary-item tone-${m.tone}`} key={m.name}>
                <h2>{m.name}</h2>
                <div className="summary-value">
                  <strong>
                    {/* 11-09: 숫자 카운트업 (design/CountUp) */}
                    <CountUp value={m.value} decimals={m.percentage ? 1 : 0} />
                    <small>{m.unit}</small>
                  </strong>
                  {hasPrevious && (
                    <TrendBadge
                      current={m.value}
                      previous={m.old}
                      hasPrevious
                      percentage={m.percentage}
                      inverse={m.inverse}
                    />
                  )}
                </div>
                <Spark values={m.daily} start={monthStart} unit={m.unit} />
                <p>{m.note}</p>
              </section>
            ))}
            <p className="summary-footnote">
              기록 없는 날짜는 0건으로 표시
              <br />
              {hasPrevious
                ? '증감: 이전 30일 대비'
                : '이전 30일 기록 없음 · 증감 표시 안 함'}
            </p>
          </aside>
          <div className="dash-main">
            <header className="dash-scope-heading dash-analysis-heading">
              <div className="dash-scope-content">
                <h2 id="adminAnalysisTitle">선택 조건 분석</h2>
                <p id="adminScope" className="dash-applied-scope">
                  <strong>{line === 'all' ? '전체 공정' : line}</strong>
                  <span>
                    {selectedWorker
                      ? `${selectedWorker.name} 담당 범위`
                      : '전체 작업자'}
                  </span>
                  <span className="dash-scope-dates">
                    {start} — {end}
                  </span>
                </p>
                <p>판정 현황·주요 결함 유형·비드 품질에 적용</p>
              </div>
            </header>
            <form className="period-form admin-filter" onSubmit={submit}>
              <label>
                작업자
                <select
                  value={worker}
                  onChange={(e) => {
                    setWorker(e.target.value)
                    setLine('all')
                  }}
                >
                  <option value="all">전체 작업자</option>
                  {workers.map((u) => (
                    <option key={u.user_id} value={u.user_id}>
                      {u.name} · {u.login_id}
                    </option>
                  ))}
                </select>
              </label>
              {/* 공정 = RH/LH 하나. 내부 상태 line 은 공정 code 그대로 (11-11) */}
              <label>
                공정
                <select value={line} onChange={(e) => setLine(e.target.value)}>
                  <option value="all">전체 공정</option>
                  {SIDES.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                조회 기간
                <select
                  value={period}
                  onChange={(e) => choosePeriod(e.target.value)}
                >
                  <option value="today">오늘</option>
                  <option value="7">최근 7일</option>
                  <option value="30">최근 30일</option>
                  <option value="custom">직접 선택</option>
                </select>
              </label>
              <label>
                시작일
                {/* date-web: 웹에선 없는 것과 같고(display: contents), 폰 가로에서만 웹 모양을 덧씌운다 (11-12) */}
                <span className="date-web" data-v={fromValue}>
                  <input
                    type="date"
                    value={fromValue}
                    required
                    onChange={(e) => {
                      setFrom(e.target.value)
                      setPeriod('custom')
                    }}
                  />
                </span>
              </label>
              <label>
                종료일
                <span className="date-web" data-v={toValue}>
                  <input
                    type="date"
                    value={toValue}
                    required
                    onChange={(e) => {
                      setTo(e.target.value)
                      setPeriod('custom')
                    }}
                  />
                </span>
              </label>
              <button type="submit">조회</button>
              <span role="alert">{formError || statsError}</span>
            </form>
            <div className="admin-top">
              <section className="admin-section">
                <h2>판정 현황</h2>
                <p>
                  {start} — {end}
                </p>
                <div className="admin-status-body">
                  <div
                    className="shift-picker admin-status-pick"
                    aria-label="판정 현황 공정 선택"
                  >
                    {[
                      ['all', '전체 통계'],
                      ['RH', 'RH'],
                      ['LH', 'LH'],
                    ].map(([l, label]) => (
                      <button
                        key={l}
                        type="button"
                        aria-pressed={line === l}
                        onClick={() => setLine(l)}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                  {/* 11-09: 원그래프 펼침 (design/SweepPie) — 원래 <Pie counts={counts} /> */}
                  <SweepPie
                    counts={counts}
                    admin
                    id="adminStatus"
                    className="admin-donut-layout"
                  />
                </div>
                <p>
                  불량률 = 결함 건수 ÷ 전체 작업 건수 × 100 · 판단 보류는 전체
                  작업 건수에 포함합니다.
                  <br />
                  화면 집계는 확정 판정(작업자 최종 판정, 없으면 모델 판정) 기준
                  · 서버 통계는 모델 판정 기준이라 숫자가 다를 수 있습니다.
                </p>
              </section>
              <section className="admin-section admin-daily-brief">
                <h2>오늘의 브리핑</h2>
                <div className="admin-card-scope">
                  <strong>전체 공정</strong>
                  <span>기준일 {base}</span>
                  <span>조회 조건 미적용</span>
                </div>
                <div id="adminDailyBrief">
                  {todayRows.length || todayNg ? (
                    <>
                      <p>
                        {/* 11-10: 브리핑 핵심 수치·대상 강조 (design/result.css .bf) */}
                        오늘 결함은{' '}
                        <strong className="bf bf-ng">{todayNg}건</strong>{' '}
                        탐지되었습니다.
                        {beforeTotal
                          ? ` 이전 30일 일평균 ${average.toFixed(1)}건 대비 `
                          : ''}
                        {beforeTotal ? (
                          delta === 0 ? (
                            '비슷한 수준입니다.'
                          ) : (
                            <>
                              <strong
                                className={
                                  'bf ' + (delta > 0 ? 'bf-ng' : 'bf-ok')
                                }
                              >
                                {/* 11-11: 번역 사전이 텍스트 노드 단위라 한 문자열로 (작업자 통계와 같은 패턴) */}
                                {`${Math.abs(delta).toFixed(1)}건 ${delta > 0 ? '더 많이' : '더 적게'}`}
                              </strong>
                              {' 발생했습니다.'}
                            </>
                          )
                        ) : null}
                      </p>
                      {topCount ? (
                        <p>
                          가장 많이 탐지된 유형은{' '}
                          <strong className="bf bf-key">
                            {short(topTypes, '종')}
                          </strong>
                          입니다.{' '}
                          <strong className="bf bf-key">
                            {short(leaders, '곳')}
                          </strong>
                          의 결함 작업을 우선 확인하고 설비·용접 조건을 점검해
                          주세요.
                        </p>
                      ) : (
                        <p>
                          오늘 탐지된 결함 유형은 없습니다.
                          {todayHold ? (
                            <>
                              {' '}
                              <strong className="bf bf-hold">
                                판단 보류 {todayHold}건
                              </strong>
                              의 분석 근거를 확인해 주세요.
                            </>
                          ) : null}
                        </p>
                      )}
                    </>
                  ) : (
                    <p>오늘 등록된 작업이 없습니다.</p>
                  )}
                </div>
                <p className="admin-sub">
                  {beforeTotal ? (
                    <>
                      비교: 이전 30일 · 기록 없는 날은 0건
                      <br />
                    </>
                  ) : null}
                  원인은 추가 확인 필요
                </p>
              </section>
            </div>
            <div className="admin-split">
              <section className="admin-section">
                <h2>주요 결함 유형</h2>
                <p>선택 기간 · 기준 초과 빈도 · 복수 결함 중복 집계</p>
                <p>
                  {start} — {end} · 작업 {counts.total}건
                </p>
                <Defects ranked={ranked} hasRows={counts.total > 0} />
              </section>
              <section className="admin-section">
                <div className="admin-section-head">
                  <h2>
                    관리자 호출{' '}
                    <span className="admin-badge">{calls.length}건</span>
                  </h2>
                  <span className="admin-sub">전체 기간</span>
                </div>
                <div className="admin-card-scope admin-call-scope">
                  <strong>{line === 'all' ? '전체 공정' : line}</strong>
                  <span>
                    {selectedWorker
                      ? `${selectedWorker.name} 담당 범위`
                      : '전체 작업자'}
                  </span>
                  <span>조회 기간 미적용</span>
                </div>
                <div className="admin-list">
                  {calls.length ? (
                    calls.map((c) => {
                      const r = recordOf(c.inspection_id)
                      const pr = look.processes[c.process_id]
                      const by = callRequester(c, look.users)
                      return (
                        <div key={c.call_id} className="admin-call-card">
                          <button
                            type="button"
                            className="admin-work admin-call-main"
                            disabled={!r}
                            onClick={() => r && open(r, c.call_id)}
                          >
                            <span className="admin-call-row">
                              <span>
                                <strong className="mono">
                                  {r ? r.code : `호출 #${c.call_id}`}
                                </strong>
                                {pr ? ` · ${sideOfProcess(pr)}` : ''}
                              </span>
                              {r && (
                                <strong
                                  className={`admin-call-verdict is-${r.st}`}
                                >
                                  {MODEL_LABEL[r.st]}
                                </strong>
                              )}
                            </span>
                            <span className="admin-call-row is-bottom">
                              <span className="admin-call-who">
                                <span className="admin-call-label">호출</span>
                                <span>{by}</span>
                                <span>{kst(c.requested_at).join(' ')}</span>
                              </span>
                              <span className="admin-arrow">
                                {r ? '분석 결과' : '연결된 판정 없음'}
                                {r && <ChevronRightIcon />}
                              </span>
                            </span>
                            {c.reason && <span>{c.reason}</span>}
                          </button>
                          {/* 11-10 완료 정보·완료 버튼을 카드 안 구분선 아래로 */}
                          <div className="admin-call-foot">
                            {c.completed_at ? (
                              <span className="admin-call-who is-done">
                                <span className="admin-call-label">
                                  <TaskAltIcon />
                                  완료
                                </span>
                                <span>
                                  {(c.completed_by &&
                                    look.users[c.completed_by]) ||
                                    '관리자'}
                                </span>
                                <span>{kst(c.completed_at).join(' ')}</span>
                              </span>
                            ) : (
                              <>
                                <strong className="admin-call-state">
                                  {c.seen_at ? '확인됨' : '미확인'}
                                </strong>
                                <button
                                  type="button"
                                  className="admin-inline"
                                  onClick={() => completeCall(c)}
                                >
                                  완료 처리
                                </button>
                              </>
                            )}
                          </div>
                        </div>
                      )
                    })
                  ) : (
                    <div className="admin-empty">
                      선택한 범위의 관리자 호출이 없습니다.
                    </div>
                  )}
                </div>
              </section>
            </div>
            <BeadQuality
              key={`${line}-${proc}-${worker}-${start}-${end}`}
              records={rows}
              available
            />
          </div>
        </div>
      </div>
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </div>
  )
}

// 11-10 MUI 아이콘(ChevronRight·TaskAlt) 모양만 옮겨 둔 16px SVG. 패키지는 추가하지 않는다.
function ChevronRightIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="currentColor"
        d="M10 6 8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z"
      />
    </svg>
  )
}
function TaskAltIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="currentColor"
        d="M22 5.18 10.59 16.6l-4.24-4.24 1.41-1.41 2.83 2.83 10-10L22 5.18zm-2.21 5.04c.13.57.21 1.17.21 1.78 0 4.42-3.58 8-8 8s-8-3.58-8-8 3.58-8 8-8c1.58 0 3.04.46 4.28 1.25l1.44-1.44C16.1 2.67 14.13 2 12 2 6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10c0-1.19-.22-2.33-.6-3.39l-1.61 1.61z"
      />
    </svg>
  )
}
