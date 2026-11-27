// S-05 판정 이력(FR-14). reference-v43.html 의 #viewHistory 를 선언형 React 로 옮기고 실제 API 에 연결한 화면.
// 11-06: 필터·페이지는 서버 검색(GET /api/inspections 의 date_from·process_id·status·final_judge·action_status·defect_code·code·limit/offset)으로.
import { SIDES, sideOfProcess } from './side'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import {
  getInspections,
  listProcesses,
  searchInspections,
  type InspectionQuery,
  type ProcessOut,
} from '../api/inspections'
import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import {
  actOf,
  DEFECT_ORDER,
  KO2CODE,
  kst,
  MODEL_LABEL,
  toRecord,
  type Lookup,
  type Model,
  type Record_,
} from './result-model'
import './HistoryPage.css'
// 11-10: 표 손질 + 모션 시안 D(새 행 도착·hover 비드 미리보기). 롤백: 아래 세 import 와 '11-10' 표시 줄 원복
import '../design/history.css'
import { useHistoryArrival } from '../design/useHistoryArrival'
import { BeadPeek, useBeadPeek } from '../design/BeadPeek'

const PAGE = 10
const MODELS = ['전체', '정상', '결함', '판단 보류']
const JUDGES = ['전체', '정상', '결함', '추가 검사 필요', '판정 전']
const ACTS = ['전체', '판정 대기', '조치 완료', '추가 검사', '자동 완료']
const MODEL_STATUS: Record<string, InspectionQuery['status']> = {
  정상: 'NORMAL',
  결함: 'DEFECT',
  '판단 보류': 'HOLD',
}
const JUDGE_PARAM: Record<string, InspectionQuery['final_judge']> = {
  정상: 'NORMAL',
  결함: 'DEFECT',
  '추가 검사 필요': 'HOLD',
  '판정 전': 'NONE',
}
const ACT_PARAM: Record<string, InspectionQuery['action_status']> = {
  '판정 대기': 'wait',
  '조치 완료': 'done',
  '추가 검사': 'more',
  '자동 완료': 'auto',
}
const ACT_CLASS: Record<string, string> = {
  '판정 대기': 'wait',
  '조치 대기': 'wait',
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
/** 표와 같은 컬럼의 CSV. 엑셀에서 한글이 깨지지 않게 BOM을 붙인다. */
function toCsv(rows: Record_[]) {
  const cell = (v: string) => '"' + v.replace(/"/g, '""') + '"'
  const lines = rows.map((r) =>
    [
      r.code,
      r.date + ' ' + r.time,
      r.where,
      MODEL_LABEL[r.model],
      r.memo ? r.memo.judge : r.model === 'ok' ? '정상(자동)' : '판정 전',
      r.probs
        .slice(0, 3)
        .map(([name, v]) => `${name} ${v}%`)
        .join(' / '),
      actOf(r),
    ]
      .map((v) => cell(String(v)))
      .join(','),
  )
  return (
    '﻿' +
    [
      '작업 ID,판정 시각,공정,모델 판정,확정 판정,감지 결함·확률(상위 3건),조치 상태',
      ...lines,
    ].join('\r\n')
  )
}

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
  // 11-06: 전부 받아 브라우저에서 거르던 것을 서버 검색(/api/inspections 필터·limit/offset)으로. 처음엔 공정 목록과 최신 1건만 읽어 기본 기간을 정한다
  const [processes, setProcesses] = useState<ProcessOut[] | null>(null)
  const [latest, setLatest] = useState<string | null>(null) // '' = 기록 없음
  const [loadError, setLoadError] = useState('')
  const [notice, setNotice] = useNotice()
  useEffect(() => {
    const c = new AbortController()
    Promise.all([
      listProcesses(c.signal),
      searchInspections({ limit: 1 }, c.signal),
    ])
      .then(([ps, first]) => {
        setProcesses(ps)
        setLatest(first.rows[0] ? kst(first.rows[0].inspected_at)[0] : '')
      })
      .catch((e) => {
        if (!c.signal.aborted)
          setLoadError(
            e instanceof Error ? e.message : '판정 이력을 불러오지 못했습니다.',
          )
      })
    return () => c.abort()
  }, [])
  const look = useMemo(() => {
    const l: Lookup = { processes: {}, users: {}, tasks: {}, calls: {} }
    for (const p of processes ?? []) l.processes[p.process_id] = p
    return l
  }, [processes])
  // 기본 기간: 원본처럼 최신 기록일 기준 최근 3일
  const judgeParam = params.get('judge') ?? '전체'
  const defaults: Filter = {
    from: latest ? addDays(latest, -2) : '',
    to: latest ?? '',
    line: '전체',
    model: '전체',
    judge: judgeParam,
    defect: '전체',
    act: '전체',
    id: '',
  }
  // 입력값은 (최신일, 주소의 judge) 가 같을 때만 유지하고, 바뀌면 기본값으로 돌아간다
  const key = (latest ?? '') + '|' + judgeParam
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
  const [searching, setSearching] = useState(true)
  const [refreshVersion, setRefreshVersion] = useState(0)

  // 11-11: 공정은 RH/LH. 서버에는 그 공정의 process_id 로 보낸다 (line_code 는 11-10 백엔드 전환으로 없어짐)
  const lineOptions = useMemo(() => ['전체', ...SIDES], [])
  /** 화면 필터 → 서버 쿼리 (값 뜻은 backend/README 「11-06 추가」 표) */
  const baseQuery: InspectionQuery = {
    date_from: filter.from || undefined,
    date_to: filter.to || undefined,
    process_id:
      filter.line === '전체'
        ? undefined
        : processes?.find((p) => sideOfProcess(p) === filter.line)?.process_id,
    status: MODEL_STATUS[filter.model],
    final_judge: JUDGE_PARAM[filter.judge],
    action_status: ACT_PARAM[filter.act],
    defect_code: filter.defect === '전체' ? undefined : KO2CODE[filter.defect],
    code: /\d/.test(filter.id) ? filter.id.trim() : undefined,
  }
  const queryKey = JSON.stringify({ ...baseQuery, page })
  const [result, setResult] = useState<{
    rows: Record_[]
    total: number
    counts: { ok: number; ng: number; hold: number; wait: number }
  } | null>(null)
  // 11-10: 새 판정이 오면 version 이 올라 다시 조회하고, 이전에 없던 행이 isNew → 끼어들기 모션
  const arrival = useHistoryArrival(result?.rows.map((r) => r.id) ?? [])
  const peek = useBeadPeek()
  // 11-10: 기본 기간(최신일 기준 3일)을 쓰고 있을 때 새 판정이 오면 기간 끝만 오늘로 넓혀 새 행이 기존 행들 사이에 끼어들게 한다.
  // 시작일은 그대로 두고, 사용자가 직접 고친 필터는 건드리지 않는다
  const usingDefaults = !filterState || filterState.key !== key
  useEffect(() => {
    if (!arrival.version || !usingDefaults) return
    const today = kst(new Date().toISOString())[0]
    if (defaults.to && defaults.to < today) setFilter({ to: today })
    // eslint-disable-next-line react-hooks/exhaustive-deps -- version 이 오를 때만
  }, [arrival.version])
  useEffect(() => {
    if (latest === null || !processes) return
    const c = new AbortController()
    // 입력 중 연타를 줄이려고 250ms 뒤에 보낸다
    const t = setTimeout(() => {
      setSearching(true)
      const q = JSON.parse(queryKey) as InspectionQuery & { page: number }
      const { page: pg, ...base } = q
      const countOf = (s: 'NORMAL' | 'DEFECT' | 'HOLD') =>
        base.status === undefined
          ? searchInspections({ ...base, status: s, limit: 1 }, c.signal).then(
              (r) => r.total,
            )
          : null
      Promise.all([
        searchInspections(
          { ...base, limit: PAGE, offset: (pg - 1) * PAGE },
          c.signal,
        ),
        countOf('NORMAL'),
        countOf('DEFECT'),
        countOf('HOLD'),
        base.action_status === undefined
          ? searchInspections(
              { ...base, action_status: 'wait', limit: 1 },
              c.signal,
            ).then((r) => r.total)
          : null,
      ])
        .then(([main, ok, ng, hold, wait]) => {
          const pick = (n: number | null, s: 'NORMAL' | 'DEFECT' | 'HOLD') =>
            n !== null ? n : base.status === s ? main.total : 0
          setResult({
            rows: main.rows.map((x) => toRecord(x, look)),
            total: main.total,
            counts: {
              ok: pick(ok, 'NORMAL'),
              ng: pick(ng, 'DEFECT'),
              hold: pick(hold, 'HOLD'),
              wait:
                wait !== null
                  ? wait
                  : base.action_status === 'wait'
                    ? main.total
                    : 0,
            },
          })
        })
        .catch((e) => {
          if (!c.signal.aborted)
            setNotice(
              e instanceof Error
                ? e.message
                : '판정 이력을 불러오지 못했습니다.',
              'error',
            )
        })
        .finally(() => {
          if (!c.signal.aborted) setSearching(false)
        })
    }, 250)
    return () => {
      clearTimeout(t)
      c.abort()
    }
  }, [
    queryKey,
    latest,
    processes,
    look,
    setNotice,
    arrival.version,
    refreshVersion,
  ])
  const list = result?.rows ?? []
  const total = result?.total ?? 0
  const pageCount = Math.max(1, Math.ceil(total / PAGE))
  const current = Math.min(page, pageCount)
  const shown = list
  const counts = result?.counts ?? { ok: 0, ng: 0, hold: 0, wait: 0 }
  const allChecked = list.length > 0 && list.every((r) => sel.has(r.id))

  function reset() {
    setFilterState(null)
    setSel(new Set())
    setPage(1)
  }
  function go(r: Record_) {
    navigate('/result?inspection_id=' + r.code)
  }
  // 선택한 행이 있으면 그 행만, 없으면 조회 결과 전체를 200건씩 받아 파일로 내려준다
  async function exportCsv() {
    try {
      let raw
      if (sel.size) raw = await getInspections([...sel])
      else {
        const c = new AbortController()
        raw = []
        for (;;) {
          const r = await searchInspections(
            { ...baseQuery, limit: 200, offset: raw.length },
            c.signal,
          )
          raw.push(...r.rows)
          if (!r.rows.length || raw.length >= r.total) break
        }
      }
      if (!raw.length) {
        setNotice('내보낼 판정 이력이 없습니다.')
        return
      }
      const url = URL.createObjectURL(
        new Blob([toCsv(raw.map((x) => toRecord(x, look)))], {
          type: 'text/csv;charset=utf-8',
        }),
      )
      const a = document.createElement('a')
      a.href = url
      a.download = `판정이력_${kst(new Date().toISOString())[0]}.csv`
      a.click()
      URL.revokeObjectURL(url)
      setNotice(
        `CSV 내보내기 — ${raw.length}건` +
          (sel.size ? ' (선택 항목)' : ' (조회 결과 전체)'),
      )
    } catch {
      setNotice('CSV 내보내기에 실패했습니다.', 'error')
    }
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
  if (!processes || latest === null)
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
    ['line', 'hsLine', '공정', lineOptions, 150],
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
              {/* date-web: 웹에선 없는 것과 같고(display: contents), 폰 가로에서만 웹 모양(2026-11-06 + 달력)을 덧씌운다 (11-12) */}
              <span className="date-web" data-v={filter.from}>
                <input
                  id="hsFrom"
                  type="date"
                  value={filter.from}
                  onChange={field('from')}
                  style={{ width: 132 }}
                />
              </span>
              <span>~</span>
              <span className="date-web" data-v={filter.to}>
                <input
                  type="date"
                  value={filter.to}
                  onChange={field('to')}
                  aria-label="종료일"
                  style={{ width: 132 }}
                />
              </span>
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
              onClick={() => {
                setPage(1)
                setRefreshVersion((v) => v + 1)
              }}
            >
              조회
            </button>
          </div>
        </div>
      </div>

      <div className="hs-summary">
        <div>
          검색 결과 <strong>{total}건</strong>
          {searching && <span className="hs-searching">검색 중…</span>}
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

      <div
        className={'hs-table-wrap' + (arrival.incoming ? ' hs-incoming' : '')} // 11-10
      >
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
              <th className="c-line">공정</th>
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
                  className={
                    'hs-row' +
                    (arrival.isNew(r.id) ? ' hs-row-new ' + r.model : '') // 11-10
                  }
                  tabIndex={0}
                  onClick={() => go(r)}
                  onMouseEnter={peek.enter(r)} // 11-10
                  onMouseMove={peek.move} // 11-10
                  onMouseLeave={peek.leave}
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
                      {r.probs.slice(0, 3).map(([name, v, , over]) => (
                        <span
                          key={name}
                          className={
                            'hs-chip' + (over ? ' over ' + r.model : '')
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
        <BeadPeek peek={peek.peek} /> {/* 11-10 */}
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
            {total}건 · {(current - 1) * PAGE + 1}–
            {Math.min(current * PAGE, total)}건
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
