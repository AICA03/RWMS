import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { apiRequest } from '../api/client'
import { useSession } from '../auth/session'
import { Brief, Defects, Pie, Quality, Spark, TrendBadge } from './Charts'
import { usePreview } from './PreviewContext'
import {
  count,
  dateOffset,
  isPreview,
  labels,
  statsCount,
  statsQuery,
  type Row,
  type Stats,
} from './data'

const defectNames = [
  '기공',
  '스패터',
  '언더컷',
  '오버랩',
  '과볼록',
  '과용입',
  '융합 불량',
  '용락',
  '크레이터 균열',
]
type Call = {
  call_id: number
  requested_by: number
  inspection_id: number | null
  process_id: number
  requested_at: string
  seen_at: string | null
}
const pending = (r: Row) => !!r.callAdmin && !r.callAdmin.completed
export default function AdminDashboard() {
  const preview = usePreview(),
    { user } = useSession(),
    navigate = useNavigate()
  if (isPreview() && !preview.data)
    return (
      <p role={preview.error ? 'alert' : 'status'}>
        {preview.error || 'v82 화면 데이터를 불러오고 있습니다.'}
      </p>
    )
  return (
    <Dashboard
      key={isPreview() ? 'preview' : 'live'}
      data={preview.data}
      by={`${user?.login_id} ${user?.name}`}
      complete={preview.complete}
      open={(id) => navigate('/result?inspection_id=' + encodeURIComponent(id))}
    />
  )
}
function Dashboard({
  data,
  by,
  complete,
  open,
}: {
  data: ReturnType<typeof usePreview>['data']
  by: string
  complete: (id: string, by: string) => void
  open: (id: string) => void
}) {
  const records = data?.records ?? [],
    users = data?.users ?? [],
    defects = data?.defects ?? defectNames,
    cut = data?.cut ?? 80
  const date = data
    ? records
        .map((r) => r.date)
        .sort()
        .at(-1)!
    : new Intl.DateTimeFormat('en-CA', {
        timeZone: 'Asia/Seoul',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
      }).format(new Date())
  const summaryStart = dateOffset(date, -29),
    previousStart = dateOffset(summaryStart, -30),
    previousEnd = dateOffset(summaryStart, -1)
  const [line, setLine] = useState('all'),
    [proc, setProc] = useState('all'),
    [worker, setWorker] = useState('all'),
    [period, setPeriod] = useState('today')
  const [from, setFrom] = useState(date),
    [to, setTo] = useState(date),
    [range, setRange] = useState({ start: date, end: date }),
    [error, setError] = useState('')
  const [live, setLive] = useState<{
      selected: Stats
      current: Stats
      previous: Stats
      today: Stats
    } | null>(null),
    [liveError, setLiveError] = useState('')
  useEffect(() => {
    if (data) return
    const controller = new AbortController()
    void Promise.all([
      statsQuery(range.start, range.end, controller.signal),
      statsQuery(summaryStart, date, controller.signal),
      statsQuery(previousStart, previousEnd, controller.signal),
      statsQuery(date, date, controller.signal),
    ])
      .then(([selected, current, previous, today]) =>
        setLive({ selected, current, previous, today }),
      )
      .catch((e) => {
        if (!controller.signal.aborted) setLiveError(e.message)
      })
    return () => controller.abort()
  }, [data, range, summaryStart, date, previousStart, previousEnd])
  const [liveCalls, setLiveCalls] = useState<Call[] | null>(null),
    [callsError, setCallsError] = useState('')
  useEffect(() => {
    if (data) return
    const c = new AbortController()
    void apiRequest<Call[]>('/api/calls', { signal: c.signal })
      .then(setLiveCalls)
      .catch((e) => {
        if (!c.signal.aborted) setCallsError(e.message)
      })
    return () => c.abort()
  }, [data])
  const selectedWorker = users.find((u) => u.no === worker),
    allows = (l: string, p: string) =>
      worker === 'all' || !!selectedWorker?.scope?.[l]?.includes(p)
  const scoped = records.filter(
      (r) =>
        (line === 'all' || r.line === line + '라인') &&
        (proc === 'all' || r.proc === proc) &&
        allows(r.line[0], r.proc),
    ),
    rows = scoped.filter((r) => r.date >= range.start && r.date <= range.end)
  const current = records.filter(
      (r) => r.date >= summaryStart && r.date <= date,
    ),
    previous = records.filter(
      (r) => r.date >= previousStart && r.date <= previousEnd,
    )
  const counts = data
    ? count(rows)
    : live
      ? statsCount(live.selected)
      : { total: 0, ok: 0, ng: 0, hold: 0 }
  const metrics = [
    {
      name: '전체 작업',
      tone: 'ok',
      unit: '건',
      value: (r: Row[]) => r.length,
      note: '전체 라인 · 전체 공정',
    },
    {
      name: '불량률',
      tone: 'ng',
      unit: '%',
      value: (r: Row[]) =>
        r.length ? (r.filter((r) => r.st === 'ng').length / r.length) * 100 : 0,
      note: `결함 ${data ? count(current).ng : (live?.current.defect ?? '—')}건 / 전체 ${data ? current.length : (live?.current.total ?? '—')}건`,
      percentage: true,
      inverse: true,
    },
    {
      name: '미처리 호출',
      tone: 'hold',
      unit: '건',
      value: (r: Row[]) => r.filter(pending).length,
      note: '기간 내 작업의 호출 · 관리자 완료 대기',
      inverse: true,
    },
    {
      name: '조치 기록',
      tone: 'purple',
      unit: '건',
      value: (r: Row[]) => r.filter((r) => r.memo).length,
      note: '기간 내 작업 · 기록 보유',
    },
  ]
  const ranked: [string, number][] = defects.map((name, index) => [
    name,
    data
      ? rows.filter((r) => (r.p[name] ?? 0) >= cut).length
      : (live?.selected.defects.find(
          (d) => d.defect_code === 'C0' + (index + 1),
        )?.count ?? 0),
  ])
  ranked.sort((a, b) => b[1] - a[1])
  const calls = scoped
    .filter((r) => r.callAdmin)
    .sort((a, b) => b.callAdmin!.at.localeCompare(a.callAdmin!.at))
  function submit(e: FormEvent) {
    e.preventDefault()
    if (!from || !to || from > to) {
      setError('시작일과 종료일을 확인해 주세요.')
      return
    }
    setError('')
    setLiveError('')
    setLive(null)
    setRange({ start: from, end: to })
  }
  function choosePeriod(p: string) {
    setPeriod(p)
    if (p !== 'custom') {
      setFrom(dateOffset(date, -({ today: 0, '7': 6, '30': 29 }[p] ?? 0)))
      setTo(date)
    }
  }
  return (
    <div id="viewDashboard">
      <div id="adminPane" style={{ display: 'block' }}>
        <header className="dash-heading">
          <div>
            <h1>작업 현황</h1>
            <p>
              관리자 ·{' '}
              <span id="adminScope">
                {line === 'all' ? '전체 라인' : line + '라인'} ·{' '}
                {proc === 'all' ? '전체 공정' : proc + '공정'}
                {worker === 'all'
                  ? ''
                  : ' · ' + selectedWorker?.name + ' 담당 범위'}
              </span>
            </p>
          </div>
          <p>
            {data ? '시연 기준일' : '기준일'} {date}
          </p>
        </header>
        <div className="dash-body">
          <aside
            className="summary-rail"
            aria-label="전체 라인 지난 30일 작업 요약"
          >
            {metrics.map((m, i) => {
              const available = !!data || (!!live && i < 2)
              const value = data
                ? m.value(current)
                : i === 0
                  ? (live?.current.total ?? 0)
                  : live?.current.total
                    ? (live.current.defect / live.current.total) * 100
                    : 0
              const old = data
                ? m.value(previous)
                : i === 0
                  ? (live?.previous.total ?? 0)
                  : live?.previous.total
                    ? (live.previous.defect / live.previous.total) * 100
                    : 0
              const values = Array.from({ length: 30 }, (_, n) => {
                const d = dateOffset(summaryStart, n)
                if (data) return m.value(current.filter((r) => r.date === d))
                const r = live?.current.daily.find((r) => r.date === d),
                  total = r ? r.normal + r.defect + r.hold : 0
                return i === 0
                  ? total
                  : i === 1 && total
                    ? (r!.defect / total) * 100
                    : 0
              })
              return (
                <section className={`summary-item tone-${m.tone}`} key={m.name}>
                  <h2>{m.name}</h2>
                  <div className="summary-value">
                    <strong>
                      {available
                        ? m.percentage
                          ? value.toFixed(1)
                          : value.toLocaleString('ko-KR')
                        : '—'}
                      <small>{m.unit}</small>
                    </strong>
                    {available && (
                      <TrendBadge
                        current={value}
                        previous={old}
                        hasPrevious={
                          data ? previous.length > 0 : !!live?.previous.total
                        }
                        percentage={m.percentage}
                        inverse={m.inverse}
                      />
                    )}
                  </div>
                  <p className="summary-interval">지난 30일</p>
                  {available ? (
                    <Spark values={values} start={summaryStart} unit={m.unit} />
                  ) : (
                    <div className="summary-chart" style={{ height: 60 }}>
                      집계 연결 대기
                    </div>
                  )}
                  <p>{m.note}</p>
                </section>
              )
            })}
            <p className="summary-footnote">
              전체 라인 기준 · 조회 선택과 무관
              <br />
              {summaryStart} — {date}
              <br />
              기록 없는 날짜는 0건으로 표시
              <br />
              {(data ? previous.length : live?.previous.total)
                ? '증감: 이전 30일 대비'
                : '이전 30일 기록 없음 · 0 기준 비교'}
            </p>
          </aside>
          <div className="dash-main">
            <form className="period-form admin-filter" onSubmit={submit}>
              <label>
                작업자
                <select
                  aria-label="작업자"
                  value={worker}
                  disabled={!data}
                  onChange={(e) => {
                    setWorker(e.target.value)
                    setLine('all')
                    setProc('all')
                  }}
                >
                  <option value="all">전체 작업자</option>
                  {users
                    .filter((u) => u.role === 'worker')
                    .map((u) => (
                      <option key={u.no} value={u.no}>
                        {u.name} · {u.no}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                라인
                <select
                  aria-label="라인"
                  value={line}
                  disabled={!data}
                  onChange={(e) => setLine(e.target.value)}
                >
                  <option value="all">전체 라인</option>
                  <option value="A">A라인</option>
                  <option value="B">B라인</option>
                </select>
              </label>
              <label>
                공정
                <select
                  aria-label="공정"
                  value={proc}
                  disabled={!data}
                  onChange={(e) => setProc(e.target.value)}
                >
                  <option value="all">전체 공정</option>
                  {['1', '2', '3'].map((p) => (
                    <option key={p} value={p}>
                      {p}공정
                    </option>
                  ))}
                </select>
              </label>
              <label>
                조회 기간
                <select
                  aria-label="조회 기간"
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
                <input
                  type="date"
                  value={from}
                  required
                  onChange={(e) => {
                    setFrom(e.target.value)
                    setPeriod('custom')
                  }}
                />
              </label>
              <label>
                종료일
                <input
                  type="date"
                  value={to}
                  required
                  onChange={(e) => {
                    setTo(e.target.value)
                    setPeriod('custom')
                  }}
                />
              </label>
              <button type="submit">조회</button>
              <span role="alert">{error || liveError}</span>
            </form>
            {!data && (
              <p role="status">
                {live
                  ? '라인·공정·작업자별 집계와 호출 완료·조치 기록 집계는 API 연결 확인이 필요합니다.'
                  : '통계를 불러오고 있습니다.'}
              </p>
            )}
            <div className="admin-top">
              <section className="admin-section">
                <h2>판정 현황</h2>
                <p>
                  {range.start} — {range.end}
                </p>
                <div className="admin-status-body">
                  <div
                    className="shift-picker admin-status-pick"
                    aria-label="판정 현황 라인 선택"
                  >
                    {[
                      ['all', '전체 통계'],
                      ['A', 'A라인'],
                      ['B', 'B라인'],
                    ].map(([l, label]) => (
                      <button
                        key={l}
                        type="button"
                        aria-pressed={line === l}
                        disabled={!data && l !== 'all'}
                        onClick={() => setLine(l)}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                  <Pie counts={counts} />
                </div>
                <p>
                  불량률 = 결함 건수 ÷ 전체 작업 건수 × 100 · 판단 보류는 전체
                  작업 건수에 포함합니다.
                </p>
              </section>
              <section className="admin-section admin-daily-brief">
                <h2>오늘의 브리핑</h2>
                <p>오늘 전체 기준 · 조회 조건과 무관</p>
                {data ? (
                  <Brief
                    records={records}
                    date={date}
                    defects={defects}
                    cut={cut}
                  />
                ) : (
                  <div id="adminDailyBrief">
                    <p>
                      오늘 결함은{' '}
                      <strong style={{ color: 'var(--ng)' }}>
                        {live?.today.defect ?? '—'}건
                      </strong>{' '}
                      탐지되었습니다.
                    </p>
                    <p>
                      라인·공정별 우선 확인 위치는 집계 연결을 기다리고
                      있습니다.
                    </p>
                  </div>
                )}
                <p className="admin-sub">
                  {data ? '시연 기준일' : '기준일'} {date} · 전체 라인·공정
                  <br />
                  비교: 이전 30일 · 기록 없는 날은 0건
                  <br />
                  원인은 추가 확인 필요
                </p>
              </section>
            </div>
            <div className="admin-split">
              <section className="admin-section">
                <h2>주요 결함 유형</h2>
                <p>선택 기간 · 기준 초과 빈도 · 복수 결함 중복 집계</p>
                <p>
                  {range.start} — {range.end} · 작업 {counts.total}건
                </p>
                <Defects ranked={ranked} hasRows={counts.total > 0} />
              </section>
              <section className="admin-section">
                <div className="admin-section-head">
                  <h2>
                    관리자 호출{' '}
                    <span className="admin-badge">
                      {data ? calls.length : (liveCalls?.length ?? '—')}건
                    </span>
                  </h2>
                  <span className="admin-sub">작업자의 요청</span>
                </div>
                <p>
                  선택한 작업자·라인·공정의 호출 이력입니다. 조회 기간과
                  관계없이 표시합니다.
                </p>
                <div className="admin-list">
                  {calls.some((r) => r.callAdmin?.demo) && (
                    <span className="admin-sub">시연 예시</span>
                  )}
                  {calls.length ? (
                    calls.map((r) => (
                      <div key={r.id}>
                        <button
                          type="button"
                          className="admin-work"
                          onClick={() => open(r.id)}
                        >
                          <strong className="mono">{r.id}</strong>
                          <span>
                            {r.line} {r.proc}공정
                          </span>
                          <span
                            style={{
                              color: {
                                ok: 'var(--ok)',
                                ng: 'var(--ng)',
                                hold: 'var(--hold)',
                              }[r.st],
                            }}
                          >
                            {labels[r.st]}
                          </span>
                          <span className="admin-sub">
                            {r.callAdmin!.by} · {r.callAdmin!.at}
                          </span>
                          <span className="admin-arrow">분석 결과 →</span>
                        </button>
                        {r.callAdmin?.completed ? (
                          <p className="admin-sub">
                            완료 · {r.callAdmin.completed.by} ·{' '}
                            {r.callAdmin.completed.at}
                          </p>
                        ) : (
                          <button
                            type="button"
                            className="admin-inline"
                            onClick={() => complete(r.id, by)}
                          >
                            완료
                          </button>
                        )}
                      </div>
                    ))
                  ) : data ? (
                    <div className="admin-empty">
                      선택한 범위의 관리자 호출이 없습니다.
                    </div>
                  ) : callsError ? (
                    <p role="alert">{callsError}</p>
                  ) : liveCalls === null ? (
                    <p role="status">호출을 불러오고 있습니다.</p>
                  ) : liveCalls.length ? (
                    liveCalls.map((c) => (
                      <div key={c.call_id}>
                        <button
                          type="button"
                          className="admin-work"
                          disabled={c.inspection_id === null}
                          onClick={() =>
                            c.inspection_id !== null &&
                            open(String(c.inspection_id))
                          }
                        >
                          <strong>호출 #{c.call_id}</strong>
                          <span>공정 ID {c.process_id}</span>
                          <span>{c.seen_at ? '열람' : '미열람'}</span>
                          <span className="admin-sub">
                            요청자 ID {c.requested_by} ·{' '}
                            {new Date(c.requested_at).toLocaleString('ko-KR')}
                          </span>
                          <span className="admin-arrow">
                            {c.inspection_id === null
                              ? '연결된 분석 결과 없음'
                              : '분석 결과 →'}
                          </span>
                        </button>
                        <p className="admin-sub">완료 처리 API [확인 필요]</p>
                      </div>
                    ))
                  ) : (
                    <div className="admin-empty">관리자 호출이 없습니다.</div>
                  )}
                </div>
              </section>
            </div>
            <Quality
              key={`${line}-${proc}-${worker}-${range.start}-${range.end}`}
              rows={rows}
              line={line}
              proc={proc}
              allows={allows}
              available={!!data}
            />
          </div>
        </div>
      </div>
    </div>
  )
}
