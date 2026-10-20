// S-05 판정 이력(FR-14). reference-v43.html 의 #viewHistory 를 선언형 React 로 옮기고 실제 API 에 연결한 화면.
// 필터는 원본과 같이 받아 온 목록(담당 범위, 최대 1,000건)에 화면에서 적용한다 — 확정 판정·조치 상태 필터는 서버에 없다.
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import {
  listInspections,
  listProcesses,
  type InspectionOut,
  type ProcessOut,
} from '../api/inspections'
import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import {
  actOf,
  DEFECT_ORDER,
  MODEL_LABEL,
  toRecord,
  type Lookup,
  type Model,
  type Record_,
} from './result-model'
import './HistoryPage.css'

const PAGE = 10
const MODELS = ['전체', '정상', '결함', '판단 보류']
const JUDGES = ['전체', '정상', '결함', '추가 검사 필요', '판정 전']
const ACTS = ['전체', '판정 대기', '조치 완료', '추가 검사', '자동 완료']
const ACT_CLASS: Record<string, string> = {
  '판정 대기': 'wait',
  '추가 검사': 'more',
  '조치 완료': 'done',
}
const addDays = (date: string, days: number) => {
  const d = new Date(date + 'T12:00:00Z')
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}
type Filter = {
  from: string
  to: string
  line: string
  model: string
  judge: string
  defect: string
  act: string
  id: string
}

/** 판정 칩 — 원본 judgeChip(). 확정 판정이 없는 정상 자동 건은 '정상 자동' */
function JudgeChip({ judge, auto }: { judge: string | null; auto?: boolean }) {
  if (!judge && auto)
    return (
      <span className="hs-pill ok">
        <span className="dot" />
        정상<small>자동</small>
      </span>
    )
  if (!judge) return <span className="hs-pre">판정 전</span>
  const m: Model = judge === '정상' ? 'ok' : judge === '결함' ? 'ng' : 'hold'
  return (
    <span className={'hs-pill ' + m}>
      <span className="dot" />
      {judge === '추가 검사 필요' ? '추가 검사' : judge}
    </span>
  )
}

export default function HistoryPage() {
  const navigate = useNavigate(),
    [params] = useSearchParams()
  const [data, setData] = useState<{
    inspections: InspectionOut[]
    processes: ProcessOut[]
  } | null>(null)
  const [loadError, setLoadError] = useState('')
  const [notice, setNotice] = useNotice()
  useEffect(() => {
    const c = new AbortController()
    Promise.all([listProcesses(c.signal), listInspections(c.signal)])
      .then(([processes, inspections]) => setData({ processes, inspections }))
      .catch((e) => {
        if (!c.signal.aborted)
          setLoadError(
            e instanceof Error ? e.message : '판정 이력을 불러오지 못했습니다.',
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
  // 기본 기간: 원본처럼 최신 기록일 기준 최근 3일
  const latest = records[0]?.date ?? ''
  const judgeParam = params.get('judge') ?? '전체'
  const defaults: Filter = {
    from: latest ? addDays(latest, -2) : '',
    to: latest,
    line: '전체',
    model: '전체',
    judge: judgeParam,
    defect: '전체',
    act: '전체',
    id: '',
  }
  // 입력값은 (최신일, 주소의 judge) 가 같을 때만 유지하고, 바뀌면 기본값으로 돌아간다
  const key = latest + '|' + judgeParam
  const [filterState, setFilterState] = useState<
    (Filter & { key: string }) | null
  >(null)
  const filter: Filter =
    filterState && filterState.key === key ? filterState : defaults
  const setFilter = (p: Partial<Filter>) =>
    setFilterState((f) => ({
      ...(f && f.key === key ? f : defaults),
      ...p,
      key,
    }))
  const [sel, setSel] = useState<Set<number>>(() => new Set())
  const [page, setPage] = useState(1)

  const lineOptions = useMemo(() => {
    const set = new Set(records.map((r) => r.where))
    return ['전체', ...[...set].sort()]
  }, [records])
  // 필터 입력은 매 렌더마다 새 값이라 메모하지 않는다 (최대 1,000건 선형 필터)
  const q = filter.id.trim().toUpperCase()
  const list = records.filter((r) => {
    if (filter.from && r.date < filter.from) return false
    if (filter.to && r.date > filter.to) return false
    if (filter.line !== '전체' && r.where !== filter.line) return false
    if (filter.model !== '전체' && MODEL_LABEL[r.model] !== filter.model)
      return false
    if (filter.judge !== '전체') {
      let j: string | null = r.memo ? r.memo.judge : null
      if (j === null && r.model === 'ok') j = '정상' // 정상 자동 건 = 확정 정상
      if (filter.judge === '판정 전' ? j !== null : j !== filter.judge)
        return false
    }
    if (filter.defect !== '전체') {
      const v = r.probs.find(([n]) => n === filter.defect)?.[1] ?? 0
      if (v < r.cut) return false
    }
    if (filter.act !== '전체' && actOf(r) !== filter.act) return false
    if (q && !r.code.toUpperCase().includes(q)) return false
    return true
  })
  const pageCount = Math.max(1, Math.ceil(list.length / PAGE))
  const current = Math.min(page, pageCount)
  const shown = list.slice((current - 1) * PAGE, current * PAGE)
  const counts = {
    ok: list.filter((r) => r.model === 'ok').length,
    ng: list.filter((r) => r.model === 'ng').length,
    hold: list.filter((r) => r.model === 'hold').length,
    wait: list.filter((r) => actOf(r) === '판정 대기').length,
  }
  const allChecked = list.length > 0 && list.every((r) => sel.has(r.id))

  function reset() {
    setFilterState(null)
    setSel(new Set())
    setPage(1)
  }
  function go(r: Record_) {
    navigate('/result?inspection_id=' + r.code)
  }
  function exportCsv() {
    const n = sel.size || list.length
    setNotice(
      `CSV 내보내기 — ${n}건` +
        (sel.size ? ' (선택 항목)' : ' (조회 결과 전체)'),
    )
  }
  const field = (name: keyof Filter) => (e: { target: { value: string } }) => {
    setFilter({ [name]: e.target.value })
    setPage(1)
  }
  const toggle = (ids: number[], on: boolean) =>
    setSel((s) => {
      const next = new Set(s)
      ids.forEach((id) => (on ? next.add(id) : next.delete(id)))
      return next
    })

  if (loadError)
    return (
      <section className="hs hs-state" role="alert">
        <p>{loadError}</p>
        <p>서버 연결을 확인한 뒤 새로고침해 주세요.</p>
      </section>
    )
  if (!data)
    return (
      <p className="hs hs-state" role="status">
        판정 이력을 불러오고 있습니다.
      </p>
    )

  // 원본 paginate(): 1·마지막·현재±1 만 보이고 사이는 … 으로 줄인다
  const pages: (number | '…')[] = []
  for (let n = 1, last = 0; n <= pageCount; n++) {
    if (n !== 1 && n !== pageCount && Math.abs(n - current) > 1) continue
    if (last && n - last > 1) pages.push('…')
    pages.push(n)
    last = n
  }
  const selects: [keyof Filter, string, string, string[], number][] = [
    ['line', 'hsLine', '라인', lineOptions, 150],
    ['model', 'hsModel', '모델 판정', MODELS, 96],
    ['judge', 'hsJudge', '확정 판정', JUDGES, 110],
    ['defect', 'hsDefect', '결함 종류', ['전체', ...DEFECT_ORDER], 112],
    ['act', 'hsAct', '조치 상태', ACTS, 104],
  ]
  const eye = (
    <svg
      width="13"
      height="13"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
    >
      <path d="M1.5 12s4-7 10.5-7 10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  )

  return (
    <section className="hs">
      <div className="hs-heading">
        <span className="hs-title">판정 이력</span>
        <div>
          <button type="button" className="hs-ghost" onClick={exportCsv}>
            CSV 내보내기
          </button>
          <span className="hs-ghost off" aria-disabled="true">
            선택 항목으로 보고서 생성
          </span>
        </div>
      </div>

      <div className="hs-filters">
        <div className="hs-filter-row">
          <div>
            <label className="hs-f" htmlFor="hsFrom">
              기간
            </label>
            <div className="hs-range">
              <input
                id="hsFrom"
                type="date"
                value={filter.from}
                onChange={field('from')}
                style={{ width: 132 }}
              />
              <span>~</span>
              <input
                type="date"
                value={filter.to}
                onChange={field('to')}
                aria-label="종료일"
                style={{ width: 132 }}
              />
            </div>
          </div>
          {selects.map(([name, id, label, options, width]) => (
            <div key={name}>
              <label className="hs-f" htmlFor={id}>
                {label}
              </label>
              <select
                id={id}
                value={filter[name]}
                onChange={field(name)}
                style={{ width }}
              >
                {options.map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </select>
            </div>
          ))}
          <div>
            <label className="hs-f" htmlFor="hsId">
              작업 ID
            </label>
            <input
              id="hsId"
              type="text"
              value={filter.id}
              onChange={field('id')}
              placeholder="W-1042"
              style={{ width: 96 }}
            />
          </div>
          <div className="hs-actions">
            <button type="button" className="hs-ghost sm" onClick={reset}>
              초기화
            </button>
            <button
              type="button"
              className="hs-btn sm"
              onClick={() => setPage(1)}
            >
              조회
            </button>
          </div>
        </div>
      </div>

      <div className="hs-summary">
        <div>
          검색 결과 <strong>{list.length}건</strong>
          <span className="sep">|</span>
          <span className="hs-pill ok">
            <span className="dot" />
            정상 {counts.ok}
          </span>
          <span className="hs-pill ng">
            <span className="dot" />
            결함 {counts.ng}
          </span>
          <span className="hs-pill hold">
            <span className="dot" />
            판단 보류 {counts.hold}
          </span>
          <span className="wait">판정 대기 {counts.wait}건</span>
        </div>
        <div className="hint">행을 누르면 분석 결과로 이동합니다</div>
      </div>

      <div className="hs-table-wrap">
        <table>
          <thead>
            <tr>
              <th className="c-chk">
                <input
                  type="checkbox"
                  aria-label="전체 선택"
                  checked={allChecked}
                  onChange={(e) =>
                    toggle(
                      list.map((r) => r.id),
                      e.target.checked,
                    )
                  }
                />
              </th>
              <th className="c-id">작업 ID</th>
              <th className="c-time">판정 시각</th>
              <th className="c-line">라인</th>
              <th className="c-model">모델 판정</th>
              <th className="c-judge">확정 판정</th>
              <th>
                감지 결함 · 확률 <span>상위 3건</span>
              </th>
              <th className="c-act">조치 상태</th>
              <th className="c-eye" />
            </tr>
          </thead>
          <tbody>
            {shown.map((r) => {
              const act = actOf(r)
              return (
                <tr
                  key={r.id}
                  className="hs-row"
                  tabIndex={0}
                  onClick={() => go(r)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault()
                      go(r)
                    }
                  }}
                >
                  <td className="c-chk" onClick={(e) => e.stopPropagation()}>
                    <input
                      type="checkbox"
                      aria-label={`${r.code} 선택`}
                      checked={sel.has(r.id)}
                      onChange={(e) => toggle([r.id], e.target.checked)}
                    />
                  </td>
                  <td className="mono id">{r.code}</td>
                  <td className="mono sub">
                    {r.date.slice(5)} {r.time}
                  </td>
                  <td className="sub nowrap">{r.where}</td>
                  <td>
                    <JudgeChip judge={MODEL_LABEL[r.model]} />
                  </td>
                  <td>
                    <JudgeChip
                      judge={r.memo ? r.memo.judge : null}
                      auto={r.model === 'ok'}
                    />
                  </td>
                  <td>
                    <div className="hs-chips">
                      {r.probs.slice(0, 3).map(([name, v]) => (
                        <span
                          key={name}
                          className={
                            'hs-chip' + (v >= r.cut ? ' over ' + r.model : '')
                          }
                        >
                          {name} {v}%
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className={'act ' + (ACT_CLASS[act] || '')}>{act}</td>
                  <td>
                    <span className="hs-eye" aria-hidden="true">
                      {eye}
                    </span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {!list.length && (
          <div className="hs-empty">
            <div>조건에 맞는 건이 없습니다</div>
            <div>
              기간을 넓히거나 필터를 줄여 보세요 ·{' '}
              <button type="button" onClick={reset}>
                필터 초기화
              </button>
            </div>
          </div>
        )}
      </div>
      {pageCount > 1 && (
        <nav className="hs-pager" aria-label="목록 페이지">
          <span>
            {list.length}건 · {(current - 1) * PAGE + 1}–
            {Math.min(current * PAGE, list.length)}건
          </span>
          <button
            type="button"
            disabled={current === 1}
            aria-label="이전 페이지"
            onClick={() => setPage(current - 1)}
          >
            이전
          </button>
          {pages.map((p, i) =>
            p === '…' ? (
              <span key={'e' + i} className="ellipsis">
                …
              </span>
            ) : (
              <button
                key={p}
                type="button"
                aria-label={`${p}페이지`}
                aria-current={p === current ? 'page' : undefined}
                onClick={() => setPage(p)}
              >
                {p}
              </button>
            ),
          )}
          <button
            type="button"
            disabled={current === pageCount}
            aria-label="다음 페이지"
            onClick={() => setPage(current + 1)}
          >
            다음
          </button>
        </nav>
      )}
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </section>
  )
}
