// 보고서(FR-08·FR-17). reference-v43.html 의 #viewReports 배치를 따르되 내용은 서버 계약(backend/app/api/reports.py)대로 만든다.
//   품질 보고서: 기간 선택 → POST /api/reports/quality(서버가 집계·초안 글 생성) → 초안 수정 → PATCH /api/reports/{id}/confirm
//   인수인계: POST /api/reports/handover → 수정 → 확정.  최근 보고서: GET /api/reports, 선택 시 GET /api/reports/{id}
// 원본의 불량·부적합/부적합 통보/목표 대비 실적 보고서, 대표 사례 선택, 구역별 수정은 서버 계약에 없어 두지 않았다 — HANDOFF [확인 필요].
import { useEffect, useState } from 'react'
import { ApiError } from '../api/client'
import {
  confirmReport,
  createHandoverReport,
  createQualityReport,
  getReport,
  listReports,
  type ReportOut,
} from '../api/inspections'
import { useSession } from '../auth/session'
import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import { kst } from './result-model'
import './mvp3.css'
import './ReportsPage.css'

type Kind = 'QUALITY' | 'HANDOVER'
const TITLE: Record<Kind, string> = {
  QUALITY: '품질 현황 보고서',
  HANDOVER: '인수인계 자료',
}
const PURPOSE: Record<Kind, string> = {
  QUALITY: '선택 기간의 검사·정상·결함·보류 현황과 품질 추세를 검토합니다.',
  HANDOVER:
    '미처리 TASK와 최근 조치·관련 현장 지식을 다음 근무자에게 넘깁니다.',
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
  `${fallback}${e instanceof ApiError ? ` (${e.status})` : ''}: ${e instanceof Error ? e.message : String(e)}`

export default function ReportsPage() {
  const { user } = useSession()
  const [kind, setKind] = useState<Kind>('QUALITY')
  const [from, setFrom] = useState(() => offset(todayKst(), -6))
  const [to, setTo] = useState(todayKst)
  const [formError, setFormError] = useState('')
  const [history, setHistory] = useState<ReportOut[] | null>(null)
  const [loadError, setLoadError] = useState('')
  const [current, setCurrent] = useState<ReportOut | null>(null)
  // 편집 중인 본문. 보고서가 바뀌면 그 보고서의 확정본(없으면 초안)으로 되돌린다
  const [edit, setEdit] = useState<{ id: number; text: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useNotice()
  useEffect(() => {
    const c = new AbortController()
    listReports(c.signal)
      .then(setHistory)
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

  async function generate() {
    if (kind === 'QUALITY' && (!from || !to || from > to)) {
      setFormError('시작일과 종료일을 확인해 주세요.')
      return
    }
    setFormError('')
    setBusy(true)
    try {
      const r =
        kind === 'QUALITY'
          ? await createQualityReport(from, to)
          : await createHandoverReport()
      setHistory((h) => [r, ...(h ?? [])])
      setCurrent(r)
      setEdit(null)
      setNotice('초안을 생성했습니다. 내용을 검토한 뒤 확정하세요.', 'success')
    } catch (e) {
      setNotice(errorText(e, '초안 생성 실패'), 'error')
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
    if (
      dirty &&
      !window.confirm('수정 중인 내용이 있습니다. 다른 보고서를 열까요?')
    )
      return
    try {
      const r = await getReport(id)
      setCurrent(r)
      setEdit(null)
      setKind(r.report_type)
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
    const title = TITLE[current.report_type]
    const period = current.period_from
      ? `${current.period_from} — ${current.period_to}`
      : kst(current.created_at)[0]
    w.document.write(
      `<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>${esc(title)}</title><style>@page{size:A4;margin:16mm}body{font-family:Arial,'Malgun Gothic',sans-serif;color:#111;font-size:12px;line-height:1.7}h1{margin:0 0 8px;font-size:22px}pre{white-space:pre-wrap;font:inherit}</style></head><body><h1>${esc(title)}</h1><p>R-${current.report_id} · ${esc(period)} · ${confirmed ? '확정' : '초안'}</p><pre>${esc(text)}</pre><script>window.onload=()=>setTimeout(()=>window.print(),150)</scr' + 'ipt></body></html>`,
    )
    w.document.close()
  }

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

  return (
    <section id="viewReports" className="mvp3-view is-on">
      <header className="mvp3-page-head">
        <div>
          <h1>보고서</h1>
          <p>
            누적 품질 데이터와 미처리 작업을 바탕으로 서버가 초안을 만들고, 검토
            후 확정합니다.
          </p>
        </div>
      </header>
      <div className="mvp3-report-groups">
        {(['QUALITY', 'HANDOVER'] as Kind[]).map((k) => (
          <button
            key={k}
            type="button"
            className="mvp3-type-card"
            aria-pressed={kind === k}
            onClick={() => setKind(k)}
          >
            <strong>{k === 'QUALITY' ? '정기 품질 보고' : '인수인계'}</strong>
            <span>{PURPOSE[k]}</span>
          </button>
        ))}
      </div>
      <section className="mvp3-panel">
        <div className="mvp3-section-title">
          <h2>작성 조건</h2>
        </div>
        <div className="mvp3-config-grid">
          <label>
            보고서 종류
            <input value={TITLE[kind]} readOnly />
          </label>
          {kind === 'QUALITY' ? (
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
          ) : (
            <label className="wide">
              대상
              <input
                value="현재 미처리 TASK · 최근 조치 · 관련 현장 지식 (서버가 집계)"
                readOnly
              />
            </label>
          )}
          <label className="full">
            작성 목적
            <textarea value={PURPOSE[kind]} readOnly rows={2} />
          </label>
        </div>
        <div className="mvp3-config-footer">
          <span className="mvp3-muted" role="alert">
            {formError ||
              (kind === 'QUALITY'
                ? '초안은 서버가 선택 기간의 판정 집계로 만듭니다 · 생성 뒤 본문을 수정해 확정할 수 있습니다'
                : '초안은 서버가 미처리 TASK와 조치 기록으로 만듭니다 · 생성 뒤 본문을 수정해 확정할 수 있습니다')}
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
          {!current ? (
            <div className="mvp3-empty">
              <strong>아직 생성된 초안이 없습니다.</strong>
              위에서 작성 조건을 정하고 <b>AI 초안 생성</b>을 눌러 주세요.
            </div>
          ) : (
            <>
              <div className="mvp3-doc-head">
                <div>
                  <h2>{TITLE[current.report_type]}</h2>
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
                  <p>{PURPOSE[current.report_type]}</p>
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
              {current.citations && current.citations.length > 0 && (
                <details className="mvp3-evidence">
                  <summary>근거 {current.citations.length}건</summary>
                  <div className="mvp3-evidence-body">
                    {current.citations.map((c, i) => (
                      <div key={i} className="mvp3-evidence-row">
                        {Object.entries(c)
                          .map(([k, v]) => `${k}: ${String(v)}`)
                          .join(' · ')}
                      </div>
                    ))}
                  </div>
                </details>
              )}
              <div className="mvp3-doc-actions">
                <span className="mvp3-muted" style={{ marginRight: 'auto' }}>
                  {confirmed
                    ? '확정된 보고서는 읽기 전용입니다.'
                    : '수정 내용은 확정할 때 서버에 저장됩니다.'}
                </span>
                {dirty && (
                  <button
                    type="button"
                    className="mvp3-btn"
                    onClick={() => setEdit(null)}
                  >
                    초안으로 되돌리기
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
                    {TITLE[r.report_type]} · {r.confirmed_at ? '확정' : '초안'}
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
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </section>
  )
}
