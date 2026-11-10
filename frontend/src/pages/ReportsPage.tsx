// 보고서(FR-08·FR-17). reference-v43.html 의 #viewReports 를 선언형 React 로 옮기고 /api/reports 에 연결했다.
//   6종 생성(POST /api/reports/{kind})·목록·상세·초안 저장(PATCH /api/reports/{id})·확정(PATCH …/confirm).
//   10-21 PR #15 로 요청(frontend/API_REQUESTS.md 2절)이 서버에 들어왔다. 구버전 서버가 404/405 를 주면 "아직 없는 기능" 안내만 띄운다.
import { SIDES, sideOfProcess } from './side'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { ApiError } from '../api/client'
import {
  confirmReport,
  createReport,
  deleteReport,
  getReport,
  isUnsupported,
  listInspections,
  listProcesses,
  listReports,
  saveReportDraft,
  UNSUPPORTED_MESSAGE,
  type ReportKind,
  type ReportOut,
  type ReportRequest,
} from '../api/inspections'
import { useSession } from '../auth/session'
import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import {
  DEFECT_ORDER,
  kst,
  MODEL_LABEL,
  toRecord,
  type Lookup,
  type Record_,
} from './result-model'
import { confirmDiscard } from '../components/feedback/useUnsavedGuard'
import { trapPopupTab } from '../components/feedback/popupFocus'
import './mvp3.css'
import './ReportsPage.css'

type Group = 'regular' | 'issue'
const GROUP_KINDS: Record<Group, ReportKind[]> = {
  regular: ['quality', 'performance', 'change', 'handover'],
  issue: ['nonconformance', 'notice'],
}
const TITLE: Record<ReportKind, string> = {
  quality: '품질 현황 보고서',
  performance: '품질 목표 대비 실적 보고서',
  change: '변동점 관리 보고서',
  handover: '인수인계 자료',
  nonconformance: '불량·부적합 보고서',
  notice: '부적합 통보서',
}
const PURPOSE: Record<ReportKind, string> = {
  quality: '선택 기간의 검사·정상·결함·보류 현황과 품질 추세를 검토합니다.',
  performance:
    '선택 기간의 품질 목표와 실제 불량률을 비교하고 문제점·대응 계획을 검토합니다.',
  change:
    '설비·자재·작업 조건이 바뀐 시점 앞뒤 10건의 불량률과 판정 결과를 비교합니다.',
  handover:
    '미처리 TASK와 최근 조치·관련 현장 지식을 다음 근무자에게 넘깁니다.',
  nonconformance:
    '선택한 불량 작업의 발생 내용, 원인 후보와 조치 현황을 정리합니다.',
  notice:
    '불량 발생 사실과 대상·수량을 정리하고 관련 담당자에게 요구사항을 전달합니다.',
}
const KIND_OF_TYPE: Record<ReportOut['report_type'], ReportKind> = {
  QUALITY: 'quality',
  HANDOVER: 'handover',
  PERFORMANCE: 'performance',
  CHANGE: 'change',
  NONCONFORMANCE: 'nonconformance',
  NOTICE: 'notice',
}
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
const errorText = (e: unknown, fallback: string) =>
  isUnsupported(e)
    ? UNSUPPORTED_MESSAGE
    : `${fallback}${e instanceof ApiError ? ` (${e.status})` : ''}: ${e instanceof Error ? e.message : String(e)}`

export default function ReportsPage() {
  const { user } = useSession(),
    navigate = useNavigate()
  const [group, setGroup] = useState<Group>('regular')
  const [kind, setKind] = useState<ReportKind>('quality')
  const [from, setFrom] = useState(() => offset(todayKst(), -6))
  const [to, setTo] = useState(todayKst)
  const [place, setPlace] = useState<number | 'all'>('all')
  const [target, setTarget] = useState('')
  const [changeAt, setChangeAt] = useState('')
  const [changeNote, setChangeNote] = useState('')
  const [picked, setPicked] = useState<number[]>([])
  const [pickerOpen, setPickerOpen] = useState(false)
  const [formError, setFormError] = useState('')
  const [history, setHistory] = useState<ReportOut[] | null>(null)
  const [records, setRecords] = useState<Record_[]>([])
  const [processes, setProcesses] = useState<
    { process_id: number; label: string }[]
  >([])
  const [loadError, setLoadError] = useState('')
  const [current, setCurrent] = useState<ReportOut | null>(null)
  // 편집 중인 본문. 보고서가 바뀌면 그 보고서의 확정본(없으면 초안)으로 되돌린다
  const [edit, setEdit] = useState<{ id: number; text: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useNotice()
  // 최근 보고서 편집 모드(행 왼쪽 − 버튼)와 삭제 확인 중인 보고서
  const [editingList, setEditingList] = useState(false)
  const [pendingDelete, setPendingDelete] = useState<ReportOut | null>(null)
  useEffect(() => {
    const c = new AbortController()
    Promise.all([
      listReports(c.signal),
      listInspections(c.signal),
      listProcesses(c.signal),
    ])
      .then(([reports, inspections, procs]) => {
        setHistory(reports)
        const look: Lookup = { processes: {}, users: {}, tasks: {}, calls: {} }
        for (const p of procs) look.processes[p.process_id] = p
        setRecords(inspections.map((x) => toRecord(x, look)))
        // 11-09: 공정은 RH/LH 로 표시. 백엔드 보고서 API 가 process_id 하나만 받아 side 당 첫 공정 id 로 보낸다 [확인 필요: R8]
        setProcesses(
          SIDES.flatMap((side) => {
            const first = procs.find((p) => sideOfProcess(p) === side)
            return first ? [{ process_id: first.process_id, label: side }] : []
          }),
        )
      })
      .catch((e) => {
        if (!c.signal.aborted)
          setLoadError(
            e instanceof Error ? e.message : '보고서를 불러오지 못했습니다.',
          )
      })
    return () => c.abort()
  }, [])

  const text =
    current && edit && edit.id === current.report_id
      ? edit.text
      : (current?.final_content ?? current?.draft_content ?? '')
  const confirmed = !!current?.confirmed_at
  const dirty =
    !!current && text !== (current.final_content ?? current.draft_content)
  const pickedRecords = picked
    .map((id) => records.find((r) => r.id === id))
    .filter((r): r is Record_ => !!r)

  function chooseGroup(g: Group) {
    setGroup(g)
    setKind(GROUP_KINDS[g][0])
    setPicked([])
    setFormError('')
  }
  async function generate() {
    const body: ReportRequest = {}
    if (kind === 'quality' || kind === 'performance') {
      if (!from || !to || from > to) {
        setFormError('시작일과 종료일을 확인해 주세요.')
        return
      }
      body.period_from = from
      body.period_to = to
      if (place !== 'all') body.process_id = place
      if (picked.length) body.inspection_ids = picked.slice(0, 5)
      if (kind === 'performance') {
        if (target === '' || Number.isNaN(Number(target))) {
          setFormError('공정 불량률 목표(%)를 입력해 주세요.')
          return
        }
        body.params = { target_rate: Number(target) }
      }
    } else if (kind === 'change') {
      if (!changeAt || !changeNote.trim()) {
        setFormError('변경 시점과 변경 내용을 입력해 주세요.')
        return
      }
      if (place !== 'all') body.process_id = place
      body.params = { change_at: changeAt, change_note: changeNote.trim() }
    } else if (kind === 'nonconformance' || kind === 'notice') {
      if (!picked.length) {
        setFormError('보고서에 포함할 용접건을 먼저 선택해 주세요.')
        return
      }
      body.inspection_ids = picked
    }
    setFormError('')
    setBusy(true)
    try {
      const r = await createReport(kind, body)
      setHistory((h) => [r, ...(h ?? [])])
      setCurrent(r)
      setEdit(null)
      setNotice('초안을 생성했습니다. 내용을 검토한 뒤 확정하세요.', 'success')
    } catch (e) {
      setNotice(
        errorText(e, '초안 생성 실패'),
        isUnsupported(e) ? 'warning' : 'error',
      )
    } finally {
      setBusy(false)
    }
  }
  async function saveDraft() {
    if (!current) return
    setBusy(true)
    try {
      const r = await saveReportDraft(current.report_id, text)
      setHistory((h) =>
        (h ?? []).map((x) => (x.report_id === r.report_id ? r : x)),
      )
      setCurrent(r)
      setEdit(null)
      setNotice('초안을 저장했습니다.', 'success')
    } catch (e) {
      setNotice(
        errorText(e, '초안 저장 실패'),
        isUnsupported(e) ? 'warning' : 'error',
      )
    } finally {
      setBusy(false)
    }
  }
  async function confirm() {
    if (!current) return
    if (!text.trim()) {
      setNotice('보고서 내용이 비어 있습니다.', 'warning')
      return
    }
    setBusy(true)
    try {
      const r = await confirmReport(current.report_id, text)
      setHistory((h) =>
        (h ?? []).map((x) => (x.report_id === r.report_id ? r : x)),
      )
      setCurrent(r)
      setEdit(null)
      setNotice('보고서를 확정했습니다.', 'success')
    } catch (e) {
      setNotice(errorText(e, '확정 실패'), 'error')
    } finally {
      setBusy(false)
    }
  }
  // 초안 삭제. 서버에 DELETE 가 아직 없으면(404/405) "아직 없는 기능" 경고만 띄운다
  async function remove(id: number) {
    setPendingDelete(null)
    setBusy(true)
    try {
      await deleteReport(id)
      setHistory((h) => (h ?? []).filter((x) => x.report_id !== id))
      if (current?.report_id === id) {
        setCurrent(null)
        setEdit(null)
      }
      setNotice(`R-${id} 초안을 삭제했습니다.`, 'success')
    } catch (e) {
      setNotice(
        isUnsupported(e) ? UNSUPPORTED_MESSAGE : errorText(e, '삭제 실패'),
        isUnsupported(e) ? 'warning' : 'error',
      )
    } finally {
      setBusy(false)
    }
  }

  async function openReport(id: number) {
    if (!(await confirmDiscard(dirty))) return
    try {
      const r = await getReport(id)
      setCurrent(r)
      setEdit(null)
      const k = KIND_OF_TYPE[r.report_type] ?? 'quality'
      setGroup(GROUP_KINDS.issue.includes(k) ? 'issue' : 'regular')
      setKind(k)
      if (r.period_from) setFrom(r.period_from)
      if (r.period_to) setTo(r.period_to)
    } catch (e) {
      setNotice(errorText(e, '보고서 조회 실패'), 'error')
    }
  }
  function print() {
    if (!current) return
    const cur = current
    const w = window.open('', '_blank', 'width=980,height=900')
    if (!w) {
      setNotice(
        '팝업이 차단되었습니다. 브라우저의 팝업 허용을 확인해 주세요.',
        'warning',
      )
      return
    }
    const kind = KIND_OF_TYPE[cur.report_type] ?? 'quality'
    const inPeriod = (r: Record_) =>
      !cur.period_from ||
      (r.date >= cur.period_from &&
        r.date <= (cur.period_to ?? cur.period_from))
    const rows = records.filter(
      (r) => inPeriod(r) && (place === 'all' || r.processId === place),
    )
    const placeLabel =
      place === 'all'
        ? '전체'
        : (processes.find((p) => p.process_id === place)?.label ?? `#${place}`)
    const confirmer =
      cur.confirmed_by === null
        ? ''
        : user && cur.confirmed_by === user.user_id
          ? user.name
          : `#${cur.confirmed_by}`
    w.document.write(
      buildPrintHtml({
        r: cur,
        kind,
        body: text,
        confirmed,
        author: user?.name ?? '',
        confirmer,
        placeLabel,
        rows,
        picked: pickedRecords,
        processes,
        target,
        changeAt,
        changeNote,
      }),
    )
    w.document.close()
  }
  const citationLinks = useMemo(() => {
    if (!current?.citations) return []
    return current.citations.map((c, i) => {
      const id = typeof c.inspection_id === 'number' ? c.inspection_id : null
      const r = id === null ? undefined : records.find((x) => x.id === id)
      return {
        key: i,
        text: Object.entries(c)
          .map(([k, v]) => `${k}: ${String(v)}`)
          .join(' · '),
        record: r,
      }
    })
  }, [current, records])

  if (loadError)
    return (
      <section className="mvp3-view is-on rp-state" role="alert">
        <p>{loadError}</p>
        <p>서버 연결을 확인한 뒤 새로고침해 주세요.</p>
      </section>
    )
  if (!history)
    return (
      <p className="mvp3-view is-on rp-state" role="status">
        보고서를 불러오고 있습니다.
      </p>
    )

  const targetText =
    group === 'issue'
      ? pickedRecords.length
        ? pickedRecords.map((r) => `${r.code} · ${r.where}`).join(' / ')
        : '선택된 용접건이 없습니다.'
      : pickedRecords.length
        ? `대표 불량 사례 ${pickedRecords.length}건 선택됨`
        : '대표 불량 사례는 선택 사항입니다.'
  const currentKind = current
    ? (KIND_OF_TYPE[current.report_type] ?? 'quality')
    : null

  return (
    <section id="viewReports" className="mvp3-view is-on">
      <header className="mvp3-page-head">
        <div>
          <h1>보고서</h1>
          <p>
            누적 품질 데이터와 선택한 용접건을 바탕으로 서버가 초안을 만들고,
            검토 후 확정합니다.
          </p>
        </div>
      </header>
      <div className="mvp3-report-groups">
        <button
          type="button"
          className="mvp3-type-card"
          aria-pressed={group === 'regular'}
          onClick={() => chooseGroup('regular')}
        >
          <strong>정기 품질 보고</strong>
          <span>기간 동안 쌓인 품질 현황과 목표 대비 실적을 집계합니다.</span>
        </button>
        <button
          type="button"
          className="mvp3-type-card"
          aria-pressed={group === 'issue'}
          onClick={() => chooseGroup('issue')}
        >
          <strong>불량·이슈 보고</strong>
          <span>
            특정 용접건 한 건 또는 여러 건을 선택해 상세 보고서를 만듭니다.
          </span>
        </button>
      </div>
      <section className="mvp3-panel">
        <div className="mvp3-section-title">
          <h2>작성 조건</h2>
        </div>
        <div className="mvp3-config-grid">
          <label>
            보고서 종류
            <select
              value={kind}
              onChange={(e) => {
                setKind(e.target.value as ReportKind)
                setFormError('')
              }}
            >
              {GROUP_KINDS[group].map((k) => (
                <option key={k} value={k}>
                  {TITLE[k]}
                </option>
              ))}
            </select>
          </label>
          {group === 'regular' ? (
            kind === 'change' ? (
              <>
                <label>
                  변경 시점
                  <input
                    type="datetime-local"
                    value={changeAt}
                    onChange={(e) => setChangeAt(e.target.value)}
                  />
                </label>
                <label>
                  변경 내용
                  <input
                    value={changeNote}
                    onChange={(e) => setChangeNote(e.target.value)}
                    placeholder="예: 와이어 로트 교체, 지그 교체"
                  />
                </label>
              </>
            ) : kind === 'handover' ? (
              <label className="wide">
                대상
                <input
                  value="현재 미처리 TASK · 최근 조치 · 관련 현장 지식 (서버가 집계)"
                  readOnly
                />
              </label>
            ) : (
              <>
                <label>
                  시작일
                  <input
                    type="date"
                    value={from}
                    onChange={(e) => setFrom(e.target.value)}
                  />
                </label>
                <label>
                  종료일
                  <input
                    type="date"
                    value={to}
                    onChange={(e) => setTo(e.target.value)}
                  />
                </label>
              </>
            )
          ) : (
            <>
              <div />
              <div />
            </>
          )}
          {group === 'regular' && kind !== 'handover' ? (
            <label>
              공정
              <select
                value={place}
                onChange={(e) =>
                  setPlace(
                    e.target.value === 'all' ? 'all' : Number(e.target.value),
                  )
                }
              >
                <option value="all">전체</option>
                {processes.map((p) => (
                  <option key={p.process_id} value={p.process_id}>
                    {p.label}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <div />
          )}
          <label className="wide">
            작성 목적
            <textarea value={PURPOSE[kind]} readOnly rows={2} />
          </label>
          {kind === 'performance' ? (
            <label>
              공정 불량률 목표 (%)
              <input
                type="number"
                min={0}
                max={100}
                step={0.1}
                value={target}
                onChange={(e) => setTarget(e.target.value)}
                placeholder="예: 5"
              />
            </label>
          ) : (
            <div />
          )}
          {kind !== 'handover' && kind !== 'change' && (
            <label className="full">
              {group === 'issue' ? '대상 용접건' : '대표 불량 사례 (선택)'}
              <div className="mvp3-target-box">
                <span>{targetText}</span>
                <button
                  type="button"
                  className="mvp3-btn"
                  onClick={() => setPickerOpen(true)}
                >
                  {group === 'issue' ? '용접건 선택' : '대표 사례 선택'}
                </button>
              </div>
            </label>
          )}
        </div>
        <div className="mvp3-config-footer">
          <span className="mvp3-muted" role="alert">
            {formError ||
              (group === 'issue'
                ? '1건 또는 여러 건 선택 가능 · 초안은 서버가 선택 작업의 판정·조치 기록으로 만듭니다'
                : '대표 사례는 최대 5건 · 초안은 서버가 선택 기간의 판정 집계로 만듭니다')}
          </span>
          <button
            type="button"
            className="mvp3-btn primary"
            disabled={busy}
            onClick={generate}
          >
            AI 초안 생성
          </button>
        </div>
      </section>
      <div className="mvp3-report-work">
        <article className="mvp3-doc">
          {!current || !currentKind ? (
            <div className="mvp3-empty">
              <div className="mvp3-empty-icon" aria-hidden="true">
                {/* MUI Material Icons: Description */}
                <svg className="mvp3-empty-doc" viewBox="0 0 24 24">
                  <path d="M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z" />
                </svg>
              </div>
              <strong>아직 생성된 초안이 없습니다</strong>
              <span>
                위에서 작성 조건을 정하고 <b>AI 초안 생성</b>을 눌러 주세요.
              </span>
              <ul className="mvp3-empty-steps">
                {/* MUI Material Icons: AutoAwesome / Print / TaskAlt */}
                <li className="active">
                  <svg viewBox="0 0 24 24">
                    <path d="m19 9 1.25-2.75L23 5l-2.75-1.25L19 1l-1.25 2.75L15 5l2.75 1.25L19 9zm-7.5.5L9 4 6.5 9.5 1 12l5.5 2.5L9 20l2.5-5.5L17 12l-5.5-2.5zM19 15l-1.25 2.75L15 19l2.75 1.25L19 23l1.25-2.75L23 19l-2.75-1.25L19 15z" />
                  </svg>
                  AI 초안 생성
                </li>
                <li className="sep" aria-hidden="true">
                  →
                </li>
                <li>
                  <svg viewBox="0 0 24 24">
                    <path d="M19 8H5c-1.66 0-3 1.34-3 3v6h4v4h12v-4h4v-6c0-1.66-1.34-3-3-3zm-3 11H8v-5h8v5zm3-7c-.55 0-1-.45-1-1s.45-1 1-1 1 .45 1 1-.45 1-1 1zm-1-9H6v4h12V3z" />
                  </svg>
                  인쇄 · PDF 저장
                </li>
                <li className="sep" aria-hidden="true">
                  →
                </li>
                <li>
                  <svg viewBox="0 0 24 24">
                    <path d="M22 5.18 10.59 16.6l-4.24-4.24 1.41-1.41 2.83 2.83 10-10L22 5.18zm-2.21 5.04c.13.57.21 1.17.21 1.78 0 4.42-3.58 8-8 8s-8-3.58-8-8 3.58-8 8-8c1.58 0 3.04.46 4.28 1.25l1.44-1.44C16.1 2.67 14.13 2 12 2 6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10c0-1.19-.22-2.33-.6-3.39l-1.61 1.61z" />
                  </svg>
                  확정
                </li>
              </ul>
            </div>
          ) : (
            <>
              <div className="mvp3-doc-head">
                <div>
                  <h2>{TITLE[currentKind]}</h2>
                  <p>
                    R-{current.report_id} ·{' '}
                    {current.period_from
                      ? `${current.period_from} — ${current.period_to}`
                      : `생성 ${kst(current.created_at).join(' ')}`}
                    {confirmed && current.confirmed_at
                      ? ` · 확정 ${kst(current.confirmed_at).join(' ')}` +
                        (current.confirmed_by === user?.user_id
                          ? ` · ${user.name}`
                          : '')
                      : ''}
                  </p>
                  <p>{PURPOSE[currentKind]}</p>
                </div>
                <span className="mvp3-status">
                  {confirmed ? '확정' : '초안'} · 서버 초안
                </span>
              </div>
              <section className="mvp3-doc-section">
                <div className="mvp3-doc-section-head">
                  <h3>본문</h3>
                  {!confirmed && (
                    <span className="mvp3-muted">
                      바로 수정할 수 있습니다 · 확정하면 수정이 잠깁니다
                    </span>
                  )}
                </div>
                {confirmed ? (
                  <div className="mvp3-section-text">{text}</div>
                ) : (
                  <textarea
                    className="rp-editor"
                    value={text}
                    onChange={(e) =>
                      setEdit({ id: current.report_id, text: e.target.value })
                    }
                    rows={14}
                  />
                )}
              </section>
              {citationLinks.length > 0 && (
                <details className="mvp3-evidence">
                  <summary>근거 {citationLinks.length}건</summary>
                  <div className="mvp3-evidence-body">
                    {citationLinks.map((c) => (
                      <div key={c.key} className="mvp3-evidence-row">
                        <span>{c.record ? '작업 기록' : '근거'}</span>
                        <strong>
                          {c.record
                            ? `${c.record.code} · ${c.record.where}`
                            : c.text}
                        </strong>
                        {c.record && (
                          <button
                            type="button"
                            className="mvp3-btn"
                            onClick={() =>
                              navigate(
                                '/result?inspection_id=' + c.record!.code,
                              )
                            }
                          >
                            상세보기
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                </details>
              )}
              <div className="mvp3-doc-actions">
                <span className="mvp3-muted" style={{ marginRight: 'auto' }}>
                  {confirmed
                    ? '확정된 보고서는 읽기 전용입니다.'
                    : '수정 내용은 초안 저장 또는 확정 때 서버에 저장됩니다.'}
                </span>
                {dirty && (
                  <button
                    type="button"
                    className="mvp3-btn"
                    onClick={() => setEdit(null)}
                  >
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                      <path d="M12 5V1L7 6l5 5V7c3.31 0 6 2.69 6 6s-2.69 6-6 6-6-2.69-6-6H4c0 4.42 3.58 8 8 8s8-3.58 8-8-3.58-8-8-8z" />
                    </svg>
                    되돌리기
                  </button>
                )}
                {!confirmed && (
                  <button
                    type="button"
                    className="mvp3-btn"
                    disabled={busy || !dirty}
                    onClick={saveDraft}
                  >
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                      <path d="M19 9h-4V3H9v6H5l7 7 7-7zM5 18v2h14v-2H5z" />
                    </svg>
                    초안 저장
                  </button>
                )}
                <button type="button" className="mvp3-btn" onClick={print}>
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path d="M19 8H5c-1.66 0-3 1.34-3 3v6h4v4h12v-4h4v-6c0-1.66-1.34-3-3-3zm-3 11H8v-5h8v5zm3-7c-.55 0-1-.45-1-1s.45-1 1-1 1 .45 1 1-.45 1-1 1zm-1-9H6v4h12V3z" />
                  </svg>
                  인쇄 · PDF 저장
                </button>
                {!confirmed && (
                  <button
                    type="button"
                    className="mvp3-btn primary"
                    disabled={busy}
                    onClick={confirm}
                  >
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                      <path d="M9 16.17 4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z" />
                    </svg>
                    확정
                  </button>
                )}
              </div>
            </>
          )}
        </article>
        <aside className="mvp3-panel mvp3-history">
          <div className="mvp3-section-title">
            <h2>최근 보고서</h2>
            <span className="mvp3-history-tools">
              <span className="mvp3-muted">{history.length}건</span>
              {history.length > 0 && (
                <button
                  type="button"
                  className={'mvp3-history-edit' + (editingList ? ' on' : '')}
                  aria-pressed={editingList}
                  onClick={() => setEditingList((v) => !v)}
                >
                  {editingList ? '완료' : '✎ 편집'}
                </button>
              )}
            </span>
          </div>
          <div className="mvp3-history-list">
            {history.length ? (
              [...history]
                .sort(
                  (a, b) => Number(!!b.confirmed_at) - Number(!!a.confirmed_at),
                )
                .map((r) => (
                  <div key={r.report_id} className="mvp3-history-row">
                    {editingList && (
                      <button
                        type="button"
                        className="mvp3-history-minus"
                        aria-label={`R-${r.report_id} 삭제`}
                        title={
                          r.confirmed_at
                            ? '확정된 보고서는 삭제할 수 없습니다'
                            : '삭제'
                        }
                        disabled={!!r.confirmed_at || busy}
                        onClick={() => setPendingDelete(r)}
                      >
                        −
                      </button>
                    )}
                    <button
                      type="button"
                      className="mvp3-history-item"
                      aria-pressed={current?.report_id === r.report_id}
                      onClick={() => openReport(r.report_id)}
                    >
                      <strong>
                        {TITLE[KIND_OF_TYPE[r.report_type] ?? 'quality']} ·{' '}
                        {r.confirmed_at ? '확정' : '초안'}
                      </strong>
                      <span>
                        R-{r.report_id}
                        <br />
                        {kst(r.created_at).join(' ')}
                      </span>
                    </button>
                  </div>
                ))
            ) : (
              <div className="mvp3-muted">저장된 보고서가 없습니다.</div>
            )}
          </div>
        </aside>
      </div>
      {pickerOpen && (
        <Picker
          records={records}
          initial={picked}
          max={group === 'issue' ? Infinity : 5}
          title={
            group === 'issue'
              ? '보고서 대상 용접건 선택'
              : '대표 불량 사례 선택'
          }
          onClose={() => setPickerOpen(false)}
          onApply={(ids) => {
            setPicked(ids)
            setPickerOpen(false)
          }}
        />
      )}
      {pendingDelete && (
        <div
          className="mvp3-dialog-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="초안 삭제 확인"
        >
          <div className="mvp3-dialog mvp3-dialog-confirm">
            <div className="mvp3-dialog-head">
              <h2>R-{pendingDelete.report_id} 초안을 삭제할까요?</h2>
            </div>
            <div className="mvp3-dialog-body">
              <p className="mvp3-confirm-target">
                {TITLE[KIND_OF_TYPE[pendingDelete.report_type] ?? 'quality']}
                {pendingDelete.period_from
                  ? ` · ${pendingDelete.period_from} — ${pendingDelete.period_to}`
                  : ''}
              </p>
              <p>
                서버에서 바로 지워지고 되돌릴 수 없어요.
                <br />
                확정된 보고서는 삭제 대상이 아닙니다.
              </p>
            </div>
            <div className="mvp3-dialog-foot">
              <button
                type="button"
                className="mvp3-btn"
                onClick={() => setPendingDelete(null)}
              >
                취소
              </button>
              <button
                type="button"
                className="mvp3-btn danger"
                disabled={busy}
                onClick={() => remove(pendingDelete.report_id)}
              >
                삭제
              </button>
            </div>
          </div>
        </div>
      )}
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </section>
  )
}

/** 용접건 선택 팝업 — 원본 #mvp3-picker. 결함·판단 보류 건만 보여 준다 */
function Picker({
  records,
  initial,
  max,
  title,
  onClose,
  onApply,
}: {
  records: Record_[]
  initial: number[]
  max: number
  title: string
  onClose: () => void
  onApply: (ids: number[]) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const popup = dialog.current
    if (!popup) return
    const opener = document.activeElement
    // Native modal은 배경의 포커스·클릭도 막는다. 닫을 때는 호출 버튼으로 돌려준다.
    popup.showModal()
    return () => {
      popup.close()
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus()
    }
  }, [])
  const [from, setFrom] = useState(''),
    [to, setTo] = useState(''),
    [place, setPlace] = useState('전체'),
    [defect, setDefect] = useState('all'),
    [state, setState] = useState('all'),
    [query, setQuery] = useState('')
  const [set, setSet] = useState<Set<number>>(() => new Set(initial))
  const places = ['전체', ...[...new Set(records.map((r) => r.where))].sort()]
  const rows = records
    .filter(
      (r) =>
        r.model !== 'ok' &&
        (!from || r.date >= from) &&
        (!to || r.date <= to) &&
        (place === '전체' || r.where === place) &&
        (defect === 'all' ||
          (r.probs.find(([n]) => n === defect)?.[1] ?? 0) >= r.cut) &&
        (state === 'all' || r.st === state) &&
        (!query || r.code.includes(query.trim().toUpperCase())),
    )
    .sort((a, b) => b.id - a.id)
  const toggle = (id: number, on: boolean) =>
    setSet((s) => {
      const next = new Set(s)
      if (on) {
        if (next.size >= max) return s
        next.add(id)
      } else next.delete(id)
      return next
    })
  return (
    <dialog
      ref={dialog}
      className="mvp3-dialog-backdrop"
      aria-modal="true"
      aria-label={title}
      onKeyDown={trapPopupTab}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
    >
      <div className="mvp3-dialog">
        <div className="mvp3-dialog-head">
          <h2>{title}</h2>
          <button type="button" className="mvp3-btn" onClick={onClose}>
            닫기
          </button>
        </div>
        <div className="mvp3-dialog-body">
          <div className="mvp3-picker-filter">
            <label>
              시작일
              <input
                type="date"
                value={from}
                onChange={(e) => setFrom(e.target.value)}
              />
            </label>
            <label>
              종료일
              <input
                type="date"
                value={to}
                onChange={(e) => setTo(e.target.value)}
              />
            </label>
            <label>
              공정
              <select value={place} onChange={(e) => setPlace(e.target.value)}>
                {places.map((p) => (
                  <option key={p}>{p}</option>
                ))}
              </select>
            </label>
            <label>
              결함
              <select
                value={defect}
                onChange={(e) => setDefect(e.target.value)}
              >
                <option value="all">전체</option>
                {DEFECT_ORDER.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </label>
            <label>
              상태
              <select value={state} onChange={(e) => setState(e.target.value)}>
                <option value="all">전체</option>
                <option value="ng">결함</option>
                <option value="hold">판단 보류</option>
              </select>
            </label>
            <label className="wide">
              작업 ID
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="W-1055"
              />
            </label>
          </div>
          <div className="mvp3-picker-table">
            <table>
              <thead>
                <tr>
                  <th style={{ width: 42 }} />
                  <th>작업 ID</th>
                  <th>일시</th>
                  <th>공정</th>
                  <th>상태</th>
                  <th>주요 결함</th>
                  <th>조치</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <input
                        type="checkbox"
                        checked={set.has(r.id)}
                        onChange={(e) => toggle(r.id, e.target.checked)}
                        aria-label={`${r.code} 선택`}
                      />
                    </td>
                    <td>{r.code}</td>
                    <td>
                      {r.date} {r.time}
                    </td>
                    <td>{r.where}</td>
                    <td>{MODEL_LABEL[r.st]}</td>
                    <td>
                      {r.probs
                        .filter(([, v]) => v >= r.cut)
                        .map(([n]) => n)
                        .join(', ') || '—'}
                    </td>
                    <td>{r.memo ? '조치 완료' : '판정 대기'}</td>
                  </tr>
                ))}
                {!rows.length && (
                  <tr>
                    <td colSpan={7} className="mvp3-muted">
                      조건에 맞는 용접건이 없습니다.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
        <div className="mvp3-dialog-foot">
          <span className="mvp3-muted" style={{ marginRight: 'auto' }}>
            {set.size}건 선택{Number.isFinite(max) ? ` · 최대 ${max}건` : ''}
          </span>
          <button type="button" className="mvp3-btn" onClick={onClose}>
            취소
          </button>
          <button
            type="button"
            className="mvp3-btn primary"
            onClick={() => onApply([...set])}
          >
            선택 완료
          </button>
        </div>
      </div>
    </dialog>
  )
}

// ── 인쇄 · PDF 양식 (print 전용 헬퍼) ──────────────────────────────
type PrintData = {
  r: ReportOut
  kind: ReportKind
  body: string
  confirmed: boolean
  author: string
  confirmer: string
  placeLabel: string
  rows: Record_[]
  picked: Record_[]
  processes: { process_id: number; label: string }[]
  target: string
  changeAt: string
  changeNote: string
}

const DOC_PREFIX: Record<ReportKind, string> = {
  quality: 'QR',
  performance: 'PR',
  change: 'CR',
  handover: 'HO',
  nonconformance: 'NC',
  notice: 'NN',
}

function escHtml(v: unknown) {
  return String(v ?? '').replace(
    /[&<>"']/g,
    (c) =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[
        c
      ]!,
  )
}

function rateOf(n: number, d: number): number | null {
  return d ? (n / d) * 100 : null
}

function pct(n: number, d: number) {
  const r = rateOf(n, d)
  return r === null ? '-' : `${r.toFixed(1)}%`
}

function grade(rate: number | null) {
  if (rate === null) return '-'
  if (rate < 1) return '상'
  if (rate < 3) return '중'
  if (rate < 5) return '하'
  return '미달'
}

function table(
  head: string[],
  body: unknown[][],
  opts: { blank?: number; min?: number; cls?: string; widths?: string[] } = {},
) {
  const isNum = (c: unknown) =>
    typeof c === 'number' || /^[-+]?\d[\d,.]*(%|p)?$|^-$/.test(String(c ?? ''))
  const tr = (cells: unknown[], tag: 'th' | 'td') =>
    `<tr>${cells
      .map(
        (c) =>
          `<${tag}${tag === 'td' && isNum(c) ? ' class="num"' : ''}>${escHtml(c)}</${tag}>`,
      )
      .join('')}</tr>`
  const blankN = Math.max(opts.blank ?? 0, (opts.min ?? 0) - body.length)
  const blanks = Array.from(
    { length: blankN },
    () => `<tr class="blank">${head.map(() => '<td></td>').join('')}</tr>`,
  ).join('')
  const cols = opts.widths
    ? `<colgroup>${opts.widths.map((w) => `<col style="width:${w}">`).join('')}</colgroup>`
    : ''
  return `<table class="${opts.cls ?? ''}">${cols}<thead>${tr(head, 'th')}</thead><tbody>${body.map((b) => tr(b, 'td')).join('')}${blanks}</tbody></table>`
}

function tally(rows: Record_[]) {
  const ok = rows.filter((r) => r.st === 'ok').length
  const ng = rows.filter((r) => r.st === 'ng').length
  return {
    total: rows.length,
    ok,
    ng,
    hold: rows.length - ok - ng,
    rate: rateOf(ng, rows.length),
  }
}

function stLabel(st: Record_['st']) {
  return MODEL_LABEL[st as keyof typeof MODEL_LABEL] ?? String(st)
}

function defectNames(r: Record_) {
  const beads = r.beads.filter((b) => b.model === 'ng')
  const lists = beads.length ? beads.map((b) => b.probs) : [r.probs]
  const names = new Set<string>()
  for (const probs of lists) {
    const cand = probs.filter(([k]) => k !== MODEL_LABEL.ok)
    const hit = cand.filter(([, v]) => v >= r.cut).map(([k]) => k)
    if (hit.length) hit.forEach((k) => names.add(k))
    else {
      const top = [...cand].sort((a, b) => b[1] - a[1])[0]
      if (top) names.add(top[0])
    }
  }
  return [...names]
}

function defectCounts(rows: Record_[]): [string, number][] {
  const counts = new Map<string, number>()
  for (const r of rows)
    if (r.st === 'ng')
      for (const k of defectNames(r)) counts.set(k, (counts.get(k) ?? 0) + 1)
  const order = DEFECT_ORDER as readonly string[]
  const pos = (k: string) => (order.indexOf(k) < 0 ? 99 : order.indexOf(k))
  return [...counts.entries()].sort((a, b) => pos(a[0]) - pos(b[0]))
}

type OpenTask = { task: string; iid: string; rec: Record_ | null }

function buildPrintHtml(d: PrintData) {
  const { r, kind } = d
  const cDate = String(kst(r.created_at)[0])
  const confirmedAt = r.confirmed_at ? kst(r.confirmed_at).join(' ') : ''
  const docNo = `${DOC_PREFIX[kind]}-${cDate.slice(0, 7).replace('-', '')}-${String(r.report_id).padStart(3, '0')}`
  const period = r.period_from
    ? `${r.period_from} ~ ${r.period_to ?? r.period_from}`
    : cDate
  const status = d.confirmed ? '확정' : '초안'
  const t = tally(d.rows)
  const signed = (v: number, unit = '') =>
    `${v > 0 ? '+' : ''}${Number.isInteger(v) ? v : v.toFixed(1)}${unit}`
  const rateTxt = (x: { ng: number; total: number }) => pct(x.ng, x.total)
  let n = 0
  const parts: string[] = []
  const sec = (title: string, html: string) => {
    n += 1
    parts.push(`<section><h2>${n}. ${escHtml(title)}</h2>${html}</section>`)
  }
  const kv = (pairs: [string, string][]) => {
    let out = ''
    for (let i = 0; i < pairs.length; i += 2) {
      const a = pairs[i]
      const b = pairs[i + 1]
      out += `<tr><th>${escHtml(a?.[0])}</th><td>${escHtml(a?.[1])}</td><th>${escHtml(b?.[0])}</th><td>${escHtml(b?.[1])}</td></tr>`
    }
    return `<table class="kv"><tbody>${out}</tbody></table>`
  }
  const chk = (items: string[], on: string[] = []) =>
    items
      .map((x) => `${on.includes(x) ? '☑' : '☐'} ${escHtml(x)}`)
      .join('&emsp;')
  const box = (text = '', h = 64) =>
    `<div class="box" style="min-height:${h}px">${escHtml(text)}</div>`
  const procLabel = (id: number) =>
    d.processes.find((p) => p.process_id === id)?.label ??
    d.rows.find((x) => x.processId === id)?.proc ??
    `#${id}`
  const procIds = (rows: Record_[]) => [
    ...new Set(rows.map((x) => x.processId)),
  ]
  const ngOf = (rows: Record_[]) => rows.filter((x) => x.st === 'ng')
  const when = (rows: Record_[], fallback = '-') => {
    const dates = rows.map((x) => x.date).sort()
    const first = dates[0]
    const last = dates[dates.length - 1]
    return first ? (first === last ? first : `${first} ~ ${last}`) : fallback
  }
  const where = (rows: Record_[]) =>
    [...new Set(rows.map((x) => x.proc))].join(', ') || d.placeLabel
  const summary = (rows = d.rows) => {
    const s = tally(rows)
    return table(
      ['전체 검사', '정상', '결함', '판단 보류', '불량률', '등급'],
      [[s.total, s.ok, s.ng, s.hold, rateTxt(s), grade(s.rate)]],
    )
  }
  const daily = () => {
    const dates = [...new Set(d.rows.map((x) => x.date))].sort()
    const body: unknown[][] = dates.map((dt) => {
      const s = tally(d.rows.filter((x) => x.date === dt))
      return [dt, s.total, s.ok, s.ng, s.hold, rateTxt(s)]
    })
    body.push(['합계', t.total, t.ok, t.ng, t.hold, rateTxt(t)])
    return table(
      ['일자', '검사', '정상', '결함', '판단 보류', '불량률'],
      body,
      { min: 4 },
    )
  }
  const defects = (rows: Record_[], notice = false) => {
    const counts = defectCounts(rows)
    const sum = counts.reduce((s, c) => s + c[1], 0)
    const body: unknown[][] = counts.map((c, i) => [
      i + 1,
      c[0],
      c[1],
      notice ? '' : pct(c[1], sum),
    ])
    body.push(['', '합계', sum, notice ? '' : sum ? '100.0%' : '-'])
    return table(
      notice
        ? ['NO', '불량 내용', '수량', '비고']
        : ['NO', '결함 유형', '건수', '비율'],
      body,
      { min: 4, widths: ['8%', '', '18%', '24%'] },
    )
  }
  const byProcess = (rows = d.rows) => {
    const body: unknown[][] = []
    for (const id of procIds(rows)) {
      for (const side of SIDES) {
        const s = tally(
          rows.filter((x) => x.processId === id && x.side === side),
        )
        body.push([
          procLabel(id),
          side,
          s.total,
          s.ng,
          rateTxt(s),
          grade(s.rate),
        ])
      }
    }
    return (
      table(['공정', '사이드', '검사', '결함', '불량률', '등급'], body, {
        min: 2,
      }) +
      '<p class="note">등급 기준: 불량률 1% 미만 상 · 3% 미만 중 · 5% 미만 하 · 5% 이상 미달</p>'
    )
  }
  const recs = (list: Record_[], min = 3) =>
    table(
      [
        'NO',
        '검사코드',
        '공정',
        '사이드',
        '위치',
        '일시',
        '판정',
        '주요 결함',
        '점수',
      ],
      list.map((x, i) => [
        i + 1,
        x.code,
        x.proc,
        x.side,
        x.where,
        `${x.date} ${x.time}`,
        stLabel(x.st),
        defectNames(x).join(', ') || '-',
        x.score,
      ]),
      { min },
    )
  const citeIds = (r.citations ?? [])
    .map((c) => Number(c.inspection_id))
    .filter((x) => Number.isFinite(x))
  const targets = d.picked.length
    ? d.picked
    : (() => {
        const hit = d.rows.filter((x) => citeIds.includes(x.id))
        return hit.length ? hit : ngOf(d.rows)
      })()

  let info: [string, string][] = [
    ['문서번호', docNo],
    ['보고서 ID', `R-${r.report_id}`],
    ['보고 기간', period],
    ['대상 공정', d.placeLabel],
    ['작성일', cDate],
    ['작성자', d.author],
    ['상태', status],
    ['확정일', confirmedAt],
  ]
  let signCols = ['작성', '검토', '승인']
  let signVals = [d.author, '', d.confirmed ? d.confirmer : '']
  let withRev = true
  let tail = ''

  if (kind === 'quality') {
    sec('검사 실적 요약', summary())
    sec('일자별 검사 추이', daily())
    sec('공정·사이드별 현황', byProcess())
    sec('결함 유형별 집계', defects(d.rows))
    sec('주요 결함 검사 (최대 10건)', recs(ngOf(d.rows).slice(0, 10)))
    sec(
      '특이 사항 및 조치 계획',
      table(['NO', '특이 사항', '조치 계획', '담당', '기한'], [], {
        min: 3,
        widths: ['7%', '', '', '12%', '14%'],
      }),
    )
  } else if (kind === 'performance') {
    const tgt = d.target.trim() === '' ? null : Number(d.target)
    const tgtTxt = tgt === null ? '' : `${tgt}%`
    const diff = tgt !== null && t.rate !== null ? t.rate - tgt : null
    const tasked = d.rows.filter((x) => x.task)
    const done = tasked.filter((x) => x.task?.status === 'COMPLETED')
    const holdRate = rateOf(t.hold, t.total)
    const doneRate = rateOf(done.length, tasked.length)
    const fmt = (v: number | null) => (v === null ? '-' : `${v.toFixed(1)}%`)
    sec(
      '품질 목표',
      table(
        ['지표', '목표', '산출 기준', '비고'],
        [
          ['불량률', tgtTxt, '결함 건수 ÷ 전체 검사 건수', ''],
          ['판단 보류율', '', '판단 보류 건수 ÷ 전체 검사 건수', ''],
          ['조치 완료율', '', '완료 TASK ÷ 전체 TASK', ''],
        ],
        { widths: ['18%', '14%', '', '20%'] },
      ),
    )
    sec(
      '목표 대비 실적',
      table(
        ['항목', '목표', '실적', '차이', '달성 여부'],
        [
          [
            '불량률',
            tgtTxt,
            fmt(t.rate),
            diff === null ? '-' : signed(diff, 'p'),
            diff === null ? '-' : diff <= 0 ? '달성' : '미달',
          ],
          ['판단 보류율', '', fmt(holdRate), '', ''],
          ['조치 완료율', '', fmt(doneRate), '', ''],
          ['검사 건수', '', t.total, '', ''],
          ['결함 건수', '', t.ng, '', ''],
        ],
      ),
    )
    sec(
      '공정별 목표 달성 현황',
      table(
        ['공정', '검사', '결함', '불량률', '목표', '달성 여부'],
        procIds(d.rows).map((id) => {
          const s = tally(d.rows.filter((x) => x.processId === id))
          return [
            procLabel(id),
            s.total,
            s.ng,
            rateTxt(s),
            tgtTxt,
            tgt === null || s.rate === null
              ? '-'
              : s.rate <= tgt
                ? '달성'
                : '미달',
          ]
        }),
        { min: 2 },
      ),
    )
    sec('결함 유형별 집계', defects(d.rows))
    sec(
      '당월 문제점 및 대응 계획',
      table(['NO', '문제점', '대응 계획', '담당', '기한'], [], {
        min: 3,
        widths: ['7%', '', '', '12%', '14%'],
      }),
    )
    sec(
      '전월 대응 실적',
      table(['NO', '대응 항목', '실적', '효과', '비고'], [], {
        min: 2,
        widths: ['7%', '', '', '', '16%'],
      }),
    )
  } else if (kind === 'change') {
    const ca = d.changeAt
    const key = (x: Record_) =>
      ca.length > 10 ? `${x.date}T${x.time}` : x.date
    const before = ca ? d.rows.filter((x) => key(x) < ca) : []
    const after = ca ? d.rows.filter((x) => key(x) >= ca) : d.rows
    const tb = tally(before)
    const ta = tally(after)
    const dRate =
      tb.rate !== null && ta.rate !== null ? ta.rate - tb.rate : null
    const cb = new Map(defectCounts(before))
    const cf = new Map(defectCounts(after))
    const names = [...new Set([...cb.keys(), ...cf.keys()])]
    const fresh = names.filter((nm) => !cb.has(nm) && cf.has(nm))
    sec(
      '변동점 정보',
      kv([
        ['변동 시점', ca.replace('T', ' ')],
        ['대상 공정', d.placeLabel],
        ['변동 내용', d.changeNote],
        ['등록자', d.author],
      ]) +
        `<table class="kv"><tbody><tr><th>변동 구분 (4M)</th><td colspan="3">${chk(['Man (작업자)', 'Machine (설비)', 'Material (자재)', 'Method (방법)'])}</td></tr><tr><th>변동 사유</th><td colspan="3">${chk(['계획 변동', '돌발 변동', '개선 적용', '기타'])}</td></tr></tbody></table>`,
    )
    sec(
      '변동 전·후 비교',
      table(
        ['구분', '기간', '검사', '결함', '불량률', '등급'],
        [
          [
            '변동 전',
            when(before),
            tb.total,
            tb.ng,
            rateTxt(tb),
            grade(tb.rate),
          ],
          [
            '변동 후',
            when(after),
            ta.total,
            ta.ng,
            rateTxt(ta),
            grade(ta.rate),
          ],
          [
            '증감',
            '',
            signed(ta.total - tb.total),
            signed(ta.ng - tb.ng),
            dRate === null ? '-' : signed(dRate, 'p'),
            '',
          ],
        ],
      ),
    )
    sec(
      '결함 유형 전·후 비교',
      table(
        ['결함 유형', '변동 전', '변동 후', '증감'],
        names.map((nm) => {
          const b = cb.get(nm) ?? 0
          const a = cf.get(nm) ?? 0
          return [nm, b, a, signed(a - b)]
        }),
        { min: 3 },
      ),
    )
    sec(
      '변동 후 초기 검사 결과 (결함 최대 10건)',
      recs(ngOf(after).slice(0, 10)),
    )
    sec(
      '영향 평가 및 판정',
      table(
        ['평가 항목', '평가 결과', '비고'],
        [
          [
            '불량률 변화',
            dRate === null
              ? '-'
              : `${signed(dRate, 'p')} (${rateTxt(tb)} → ${rateTxt(ta)})`,
            '',
          ],
          ['신규 결함 유형 발생', fresh.join(', ') || '없음', ''],
          ['후속 조치 필요 여부', '', ''],
        ],
        { widths: ['22%', '', '22%'] },
      ) +
        `<table class="kv"><tbody><tr><th>종합 판정</th><td>${chk(['적합', '조건부 적합', '부적합'])}</td><th>판정자</th><td></td></tr></tbody></table>`,
    )
    sec(
      '조치 및 확인',
      table(['조치 내용', '담당', '확인일', '확인자'], [], {
        blank: 2,
        cls: 'tall',
        widths: ['', '14%', '16%', '14%'],
      }),
    )
  } else if (kind === 'handover') {
    signCols = ['인계', '인수', '확인']
    withRev = false
    info = [
      ['문서번호', docNo],
      ['인계 일자', cDate],
      ['인계자', d.author],
      ['인수자', ''],
      ['대상 공정', d.placeLabel],
      ['대상 기간', period],
      ['근무조', ''],
      ['상태', status],
    ]
    const cites = (r.citations ?? []).filter((c) => 'task_id' in c)
    const open: OpenTask[] = cites.length
      ? cites.map((c) => ({
          task: String(c.task_id),
          iid: String(c.inspection_id),
          rec: d.rows.find((x) => x.id === Number(c.inspection_id)) ?? null,
        }))
      : d.rows.flatMap((x) =>
          x.task && x.task.status !== 'COMPLETED'
            ? [{ task: String(x.task.task_id), iid: String(x.id), rec: x }]
            : [],
        )
    const acts = d.rows
      .flatMap((x) => x.actions.map((a) => ({ x, a })))
      .sort((p, q) => (p.a.performed_at < q.a.performed_at ? 1 : -1))
      .slice(0, 10)
    sec(
      '인계 개요',
      table(
        ['구분', '내용'],
        [
          ['근무 중 특이 사항', ''],
          ['설비 · 공정 상태', ''],
          ['자재 · 소모품', ''],
        ],
        { cls: 'tall', widths: ['22%', ''] },
      ),
    )
    sec('검사 실적 요약', summary() + byProcess())
    sec(
      '미처리 TASK',
      table(
        ['TASK', '검사', '공정', '위치', '일시', '상태', '판정'],
        open.map((o) => [
          `T-${o.task}`,
          `W-${o.iid}`,
          o.rec?.proc ?? '-',
          o.rec?.where ?? '-',
          o.rec ? `${o.rec.date} ${o.rec.time}` : '-',
          o.rec?.task?.status ?? '-',
          o.rec ? stLabel(o.rec.st) : '-',
        ]),
        { min: 3 },
      ),
    )
    sec(
      '최근 조치 내역',
      table(
        ['일시', '검사코드', '조치 내용', '결과'],
        acts.map(({ x, a }) => [
          kst(a.performed_at).join(' '),
          x.code,
          a.content,
          a.result_status ?? '-',
        ]),
        { min: 3, widths: ['18%', '14%', '', '14%'] },
      ),
    )
    sec(
      '전달 사항',
      table(
        ['구분', '내용'],
        [
          ['주의 사항', ''],
          ['진행 중 조치', ''],
          ['기타', ''],
        ],
        { cls: 'tall', widths: ['22%', ''] },
      ),
    )
    sec(
      '인계 · 인수 확인',
      table(
        ['구분', '성명', '일시', '서명'],
        [
          ['인계자', d.author, cDate, ''],
          ['인수자', '', '', ''],
        ],
        { cls: 'sign-row' },
      ),
    )
  } else if (kind === 'nonconformance') {
    const ngCount = ngOf(targets).length || targets.length
    sec(
      '부적합 개요',
      kv([
        ['발생 일자', when(targets, period)],
        ['발생 공정', where(targets)],
        ['발견자', d.author],
        ['부적합 건수', `${ngCount}건`],
      ]) +
        `<table class="kv"><tbody><tr><th>부적합 등급</th><td>${chk(['중결함', '경결함'])}</td><th>처리 구분</th><td>${chk(['재작업', '수리', '폐기', '특채'])}</td></tr></tbody></table>`,
    )
    sec('대상 검사', recs(targets))
    sec('불량 내용 및 수량', defects(targets))
    sec(
      '원인 분석',
      table(
        ['구분', '분석 내용'],
        [
          ['작업자 (Man)', ''],
          ['설비 (Machine)', ''],
          ['자재 (Material)', ''],
          ['방법 (Method)', ''],
        ],
        { cls: 'tall', widths: ['22%', ''] },
      ),
    )
    sec(
      '시정 조치',
      table(['NO', '조치 내용', '담당', '완료 예정일', '완료일'], [], {
        min: 3,
        widths: ['7%', '', '12%', '15%', '15%'],
      }),
    )
    sec('재발 방지 대책', box('', 80))
    sec(
      '유효성 확인',
      `<table class="kv"><tbody><tr><th>확인일</th><td></td><th>확인자</th><td></td></tr><tr><th>확인 결과</th><td colspan="3">${chk(['유효', '미흡 (재조치)'])}</td></tr></tbody></table>`,
    )
  } else {
    withRev = false
    info = [
      ['문서번호', docNo],
      ['시행일', cDate],
      ['수신', ''],
      ['발신', d.author],
      ['참조', ''],
      ['제목', `부적합 통보 (${where(targets)})`],
      ['상태', status],
      ['회신 기한', ''],
    ]
    parts.push(
      '<p class="lead">아래와 같이 부적합 사항을 통보하오니, 원인 분석 및 시정 조치 후 회신 기한 내 회신하여 주시기 바랍니다.</p><p class="center">- 아 래 -</p>',
    )
    sec(
      '통보 내용',
      kv([
        ['발생 일자', when(targets, period)],
        ['발생 장소', where(targets)],
        ['통보 일자', cDate],
        ['통보자', d.author],
      ]),
    )
    sec('불량 내용 및 수량', defects(targets, true))
    sec('대상 검사', recs(targets))
    sec(
      '요구 사항',
      table(
        ['NO', '요구 조치', '회신 기한', '비고'],
        [
          [1, '원인 분석 및 시정 조치 계획 제출', '', ''],
          [2, '재발 방지 대책 수립', '', ''],
        ],
        { min: 3, widths: ['7%', '', '18%', '18%'] },
      ),
    )
    sec(
      '회신 (수신처 작성)',
      table(
        ['구분', '내용'],
        [
          ['조치 내용', ''],
          ['조치 완료일 / 담당자', ''],
        ],
        { cls: 'tall', widths: ['22%', ''] },
      ),
    )
    sec(
      '수신 확인',
      table(['수신 부서', '수신자', '확인일', '서명'], [['', '', '', '']], {
        cls: 'sign-row',
      }),
    )
    tail = '<p class="end">끝.</p>'
  }

  sec('초안 본문 (시스템 생성)', `<pre>${escHtml(d.body)}</pre>`)
  if (withRev) {
    const rev: unknown[][] = [[0, cDate, '최초 작성', d.author]]
    if (d.confirmed) rev.push([1, confirmedAt, '확정', d.confirmer])
    sec(
      '개정 이력',
      table(['Rev', '일자', '내용', '작성자'], rev, {
        blank: 1,
        widths: ['8%', '18%', '', '18%'],
      }),
    )
  }

  const sign = `<table class="sign"><thead><tr>${signCols.map((c) => `<th>${escHtml(c)}</th>`).join('')}</tr></thead><tbody><tr>${signVals.map((v) => `<td>${escHtml(v)}</td>`).join('')}</tr></tbody></table>`
  const head = `<div class="top"><div class="title"><div class="doc-kind">${escHtml(docNo)} · ${escHtml(status)}</div><h1>${escHtml(TITLE[kind])}</h1></div>${sign}</div>${kv(info)}<p class="purpose">${escHtml(PURPOSE[kind])}</p>`
  const css =
    '@page{size:A4;margin:14mm 14mm 18mm}*{box-sizing:border-box}' +
    "body{margin:0;font-family:'Malgun Gothic','맑은 고딕',Arial,sans-serif;color:#000;font-size:11px;line-height:1.6;-webkit-print-color-adjust:exact;print-color-adjust:exact}" +
    '@media screen{html{background:#d9d9d9}body{width:210mm;min-height:297mm;margin:16px auto;padding:14mm 14mm 18mm;background:#fff;box-shadow:0 2px 12px rgba(0,0,0,.35)}}' +
    '@media print{html{background:none}body{width:auto;min-height:0;margin:0;padding:0;box-shadow:none}}' +
    '.top{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;margin-bottom:10px}.title{flex:1}' +
    '.doc-kind{font-size:10px;color:#444;letter-spacing:1px}h1{margin:2px 0 0;font-size:24px;letter-spacing:6px;font-weight:700}' +
    'table{border-collapse:collapse;width:100%;margin:4px 0 12px}th,td{border:1px solid #000;padding:4px 6px;vertical-align:middle;text-align:left;word-break:break-all}' +
    'th{background:#f0f0f0;font-weight:600;text-align:center;white-space:nowrap}td.num{text-align:center;white-space:nowrap}thead{display:table-header-group}' +
    '.sign{width:auto;margin:0}.sign th{min-width:64px;height:22px;font-size:10px}.sign td{height:50px;text-align:center;font-size:10px;vertical-align:bottom;padding-bottom:3px}' +
    '.kv th{width:14%}.kv td{width:36%}.sign-row td{height:44px}' +
    'h2{font-size:13px;margin:14px 0 2px;padding:1px 0 1px 8px;border-left:4px solid #000;page-break-after:avoid}' +
    '.blank td{height:26px}.tall td{height:64px;vertical-align:top}.box{border:1px solid #000;padding:6px 8px;margin:4px 0 12px;white-space:pre-wrap}' +
    '.purpose{margin:0 0 8px;font-size:10.5px;color:#333}.note{font-size:9.5px;color:#444;margin:-8px 0 10px}' +
    '.lead{margin:8px 0 4px}.center{text-align:center;margin:6px 0 10px;letter-spacing:4px}.end{margin-top:14px;font-weight:700}' +
    'pre{white-space:pre-wrap;font:inherit;margin:4px 0 12px;border:1px solid #000;padding:8px;min-height:60px}section,section table{page-break-inside:avoid}'
  return (
    `<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>${escHtml(`${TITLE[kind]} ${docNo}`)}</title><style>${css}</style></head><body>${head}${parts.join('')}${tail}` +
    `<script>window.onload=()=>setTimeout(()=>window.print(),150)</scr` +
    `ipt></body></html>`
  )
}
