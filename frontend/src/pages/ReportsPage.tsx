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
    const w = window.open('', '_blank', 'width=980,height=900')
    if (!w) {
      setNotice(
        '팝업이 차단되었습니다. 브라우저의 팝업 허용을 확인해 주세요.',
        'warning',
      )
      return
    }
    const esc = (v: string) =>
      v.replace(
        /[&<>"']/g,
        (c) =>
          ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;',
          })[c]!,
      )
    const title = TITLE[KIND_OF_TYPE[current.report_type] ?? 'quality']
    const period = current.period_from
      ? `${current.period_from} — ${current.period_to}`
      : kst(current.created_at)[0]
    w.document.write(
      `<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>${esc(title)}</title><style>@page{size:A4;margin:16mm}body{font-family:Arial,'Malgun Gothic',sans-serif;color:#111;font-size:12px;line-height:1.7}h1{margin:0 0 8px;font-size:22px}pre{white-space:pre-wrap;font:inherit}</style></head><body><h1>${esc(title)}</h1><p>R-${current.report_id} · ${esc(period)} · ${confirmed ? '확정' : '초안'}</p><pre>${esc(text)}</pre><script>window.onload=()=>setTimeout(()=>window.print(),150)</scr` +
        `ipt></body></html>`,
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
              <strong>아직 생성된 초안이 없습니다.</strong>
              위에서 작성 조건을 정하고 <b>AI 초안 생성</b>을 눌러 주세요.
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
                    초안 저장
                  </button>
                )}
                <button type="button" className="mvp3-btn" onClick={print}>
                  인쇄 · PDF 저장
                </button>
                {!confirmed && (
                  <button
                    type="button"
                    className="mvp3-btn primary"
                    disabled={busy}
                    onClick={confirm}
                  >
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
            <span className="mvp3-muted">{history.length}건</span>
          </div>
          <div className="mvp3-history-list">
            {history.length ? (
              history.map((r) => (
                <button
                  key={r.report_id}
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
                    {r.period_from
                      ? `${r.period_from} — ${r.period_to} · `
                      : ''}
                    {kst(r.created_at).join(' ')}
                  </span>
                </button>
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
