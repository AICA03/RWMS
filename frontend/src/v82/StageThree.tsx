import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { Link, NavLink, useSearchParams } from 'react-router'
import { useSession } from '../auth/session'
import { usePreview } from './PreviewContext'
import { count, escapeHtml, isPreview, labels, type Row } from './data'
import './stage-three.css'
import {
  reportTemplates,
  reportBody,
  reportInitialFields,
  templateDownload,
  type ReportTemplate,
  type ReportFields,
} from './reportTemplates'
import { ReportForm, QualityDetail } from './ReportForm'

type Knowledge = {
  id: string
  title: string
  defect: string
  source: string
  conditions: string
  content: string
  caution: string
  author: string
  date: string
}
type Draft = {
  id: string
  kind: 'quality' | 'handover'
  template?: ReportTemplate
  purpose?: string
  fields?: ReportFields
  title: string
  from: string
  to: string
  scope: string
  rows: Row[]
  knowledge: Knowledge[]
  body: string
  created: string
  confirmed?: string
  by?: string
}
type Store = {
  knowledge: Knowledge[]
  docs: Draft[]
  add: (k: Knowledge) => void
  save: (d: Draft) => void
  error: string
}
const Context = createContext<Store>({
  knowledge: [],
  docs: [],
  add: () => {},
  save: () => {},
  error: '',
})
const now = () =>
  new Date().toLocaleString('sv-SE', { timeZone: 'Asia/Seoul' }).slice(0, 16)
function seed(rows: Row[]): Knowledge[] {
  return rows
    .filter((r) => r.memo)
    .slice(0, 4)
    .map((r, i) => ({
      id: 'KH-' + String(i + 1).padStart(3, '0'),
      title:
        i === 0
          ? '복수 결함 발생 시 확인 요청과 재촬영'
          : i === 1
            ? '스패터 발생 구간의 토치·가스 조건 확인'
            : r.id + ' 조치 시 확인할 사항',
      defect: Object.entries(r.p).sort((a, b) => b[1] - a[1])[0][0],
      source: r.id,
      conditions: r.line + ' ' + r.proc + '공정 · 상세 조건은 원본 기록 참고',
      content: r.memo!.text,
      caution:
        '다음 작업에서는 원본 조치 기록과 실제 설비 조건을 함께 확인하세요. 재검사 결과가 없으면 개선 효과를 단정하지 않습니다.',
      author: r.memo!.by || '시연 작업자',
      date: r.memo!.at,
    }))
}
export function StageThreeProvider({ children }: { children: ReactNode }) {
  const { user } = useSession(),
    preview = usePreview(),
    key = 'fp-stage3-preview-v1-' + user?.login_id
  const [saved, setSaved] = useState<{
      knowledge: Knowledge[] | null
      docs: Draft[]
    }>(() => {
      try {
        const v = JSON.parse(sessionStorage.getItem(key) || 'null')
        if (v && Array.isArray(v.knowledge) && Array.isArray(v.docs)) return v
      } catch {}
      return { knowledge: null, docs: [] }
    }),
    [error, setError] = useState('')
  const knowledge = saved.knowledge ?? seed(preview.data?.records ?? [])
  function persist(next: typeof saved) {
    setSaved(next)
    try {
      sessionStorage.setItem(key, JSON.stringify(next))
      setError('')
    } catch {
      setError(
        '브라우저 저장 공간이 부족합니다. 현재 화면에서는 유지되지만 새로고침하면 변경이 사라질 수 있습니다.',
      )
    }
  }
  return (
    <Context.Provider
      value={{
        knowledge,
        docs: saved.docs,
        error,
        add: (k) => persist({ knowledge: [k, ...knowledge], docs: saved.docs }),
        save: (d) =>
          persist({
            knowledge,
            docs: [d, ...saved.docs.filter((x) => x.id !== d.id)],
          }),
      }}
    >
      {children}
    </Context.Provider>
  )
}
function useRows() {
  const { user } = useSession(),
    { data } = usePreview()
  const account = data?.users.find((u) => u.no === user?.login_id)
  return (
    data?.records.filter(
      (r) =>
        user?.role === 'MANAGER' ||
        account?.scope?.[r.line[0]]?.includes(r.proc),
    ) ?? []
  )
}
function Stage({ children }: { children: ReactNode }) {
  const { error } = useContext(Context)
  return (
    <section className="stage3">
      <div className="s3-preview">
        <span className="s3-dot" />
        미리보기 · 예시 데이터로 구성한 화면입니다. 저장·확정은 이 브라우저
        탭에만 반영됩니다.
      </div>
      {error && <p role="alert">{error}</p>}
      {children}
    </section>
  )
}
function Gate({ children }: { children: ReactNode }) {
  const { data, error } = usePreview()
  if (!isPreview())
    return (
      <section className="page-placeholder">
        <h1>화면 준비 중</h1>
        <p>
          노하우·문서 화면은 별도 미리보기에서 확인할 수 있습니다. 실제 API는
          아직 연결하지 않았습니다.
        </p>
      </section>
    )
  if (!data)
    return <p role="status">{error || '미리보기를 불러오는 중입니다.'}</p>
  return children
}
function Source({ row }: { row: Row }) {
  return (
    <Link className="s3-source" to={'/result?inspection_id=' + row.id}>
      <span>
        <strong>{row.id}</strong>
        <small>
          {row.line} {row.proc}공정 · {row.date}
        </small>
      </span>
      <span className={'s3-state ' + row.st}>{labels[row.st]}</span>
      <span aria-hidden="true">→</span>
    </Link>
  )
}
function useDirty(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return
    const leave = (e: BeforeUnloadEvent) => {
      e.preventDefault()
    }
    const click = (e: MouseEvent) => {
      const t = e.target as Element
      if (
        t.closest('a[href],#logoutBtn,.back-button') &&
        !confirm('저장하지 않은 내용이 있습니다. 이 화면에서 나갈까요?')
      ) {
        e.preventDefault()
        e.stopImmediatePropagation()
      }
    }
    window.addEventListener('beforeunload', leave)
    document.addEventListener('click', click, true)
    return () => {
      window.removeEventListener('beforeunload', leave)
      document.removeEventListener('click', click, true)
    }
  }, [dirty])
}
export function KnowhowPage() {
  return (
    <Gate>
      <Knowhow />
    </Gate>
  )
}
function Knowhow() {
  const store = useContext(Context),
    rows = useRows(),
    { data } = usePreview(),
    { user } = useSession(),
    [params] = useSearchParams()
  const items = store.knowledge.filter((k) =>
      rows.some((r) => r.id === k.source),
    ),
    [selected, setSelected] = useState(params.get('id') || items[0]?.id || ''),
    [query, setQuery] = useState(''),
    [defect, setDefect] = useState(''),
    [creating, setCreating] = useState(false),
    [notice, setNotice] = useNotice()
  const [form, setForm] = useState({
    title: '',
    source: '',
    defect: '',
    conditions: '',
    content: '',
    caution: '',
  })
  const filtered = items.filter(
      (k) =>
        (!defect || k.defect === defect) &&
        [k.title, k.content, k.source, k.author]
          .join(' ')
          .toLowerCase()
          .includes(query.toLowerCase()),
    ),
    active = items.find((k) => k.id === selected) ?? items[0],
    source = rows.find((r) => r.id === active?.source),
    changed = Object.values(form).some(Boolean)
  useDirty(creating && changed)
  function field(name: keyof typeof form, value: string) {
    setForm((f) => ({ ...f, [name]: value }))
  }
  function cancel() {
    if (changed && !confirm('작성한 내용을 저장하지 않고 닫을까요?')) return
    setCreating(false)
    setForm({
      title: '',
      source: '',
      defect: '',
      conditions: '',
      content: '',
      caution: '',
    })
  }
  return (
    <Stage>
      <div className="s3-heading">
        <div>
          <h1>현장 노하우</h1>
          <p>작업의 경험을 남기고, 다음 공정의 판단에 활용합니다.</p>
        </div>
        <button
          className="s3-primary"
          onClick={() => {
            setCreating(true)
            setNotice('')
          }}
        >
          노하우 등록
        </button>
      </div>
      <div className="s3-filter">
        <label className="s3-grow">
          노하우 검색
          <input
            type="search"
            placeholder="제목, 작업 ID, 작성자, 조치 내용"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <label>
          관련 결함
          <select
            aria-label="관련 결함"
            value={defect}
            onChange={(e) => setDefect(e.target.value)}
          >
            <option value="">전체 결함</option>
            {data!.defects.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
        <span className="s3-filter-count">
          검색 결과 <strong>{filtered.length}</strong>건
        </span>
      </div>
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
      <div className="s3-knowledge-layout">
        <aside className="s3-list" aria-label="노하우 목록">
          <div className="s3-section-title">
            <h2>축적된 노하우</h2>
            <span>{items.length}건</span>
          </div>
          {filtered.length ? (
            filtered.map((k) => (
              <button
                className={
                  's3-knowledge-item ' +
                  (!creating && active?.id === k.id ? 'selected' : '')
                }
                key={k.id}
                aria-pressed={!creating && active?.id === k.id}
                onClick={() => {
                  if (
                    creating &&
                    changed &&
                    !confirm('작성 중인 내용을 닫고 다른 노하우를 볼까요?')
                  )
                    return
                  setCreating(false)
                  setSelected(k.id)
                }}
              >
                <span className="s3-item-meta">
                  <span className="s3-tag">{k.defect}</span>
                  <span>{k.id}</span>
                </span>
                <strong>{k.title}</strong>
                <p>{k.content}</p>
                <small>
                  {k.source} · {k.author}
                </small>
              </button>
            ))
          ) : (
            <div className="s3-empty">
              <h3>검색 결과가 없습니다</h3>
              <p>다른 검색어나 결함을 선택해 주세요.</p>
              <button
                onClick={() => {
                  setQuery('')
                  setDefect('')
                }}
              >
                필터 초기화
              </button>
            </div>
          )}
        </aside>
        <article className="s3-panel s3-knowledge-detail">
          {creating ? (
            <form
              onSubmit={(e) => {
                e.preventDefault()
                if (!form.title.trim() || !form.content.trim()) return
                const id = 'KH-' + crypto.randomUUID().slice(0, 8)
                store.add({ ...form, id, author: user!.name, date: now() })
                setSelected(id)
                setCreating(false)
                setForm({
                  title: '',
                  source: '',
                  defect: '',
                  conditions: '',
                  content: '',
                  caution: '',
                })
                setQuery('')
                setDefect('')
                setNotice(
                  '노하우를 저장했습니다. 문서 생성 시 근거로 선택할 수 있습니다.',
                  'success',
                )
              }}
            >
              <div className="s3-section-title">
                <h2>노하우 등록</h2>
                <span>작성자 {user?.name}</span>
              </div>
              <p className="s3-muted">
                실제 경험과 조치 내용을 적어 주세요. 결과를 확인하지 않았다면
                효과를 단정하지 않습니다.
              </p>
              <label>
                제목{' '}
                <input
                  autoFocus
                  required
                  maxLength={100}
                  value={form.title}
                  onChange={(e) => field('title', e.target.value)}
                  placeholder="어떤 상황에서 도움이 되는 경험인가요?"
                />
              </label>
              <div className="s3-form-grid">
                <label>
                  관련 작업
                  <select
                    required
                    aria-label="관련 작업"
                    value={form.source}
                    onChange={(e) => field('source', e.target.value)}
                  >
                    <option value="">작업 선택</option>
                    {rows.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.id} · {r.line} {r.proc}공정
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  관련 결함
                  <select
                    required
                    aria-label="관련 결함"
                    value={form.defect}
                    onChange={(e) => field('defect', e.target.value)}
                  >
                    <option value="">결함 선택</option>
                    {data!.defects.map((d) => (
                      <option key={d}>{d}</option>
                    ))}
                  </select>
                </label>
              </div>
              <label>
                작업 조건{' '}
                <input
                  maxLength={300}
                  value={form.conditions}
                  onChange={(e) => field('conditions', e.target.value)}
                  placeholder="공정, 소재, 설비 조건 등 확인된 내용"
                />
              </label>
              <label>
                조치 경험{' '}
                <textarea
                  required
                  rows={5}
                  maxLength={2000}
                  value={form.content}
                  onChange={(e) => field('content', e.target.value)}
                  placeholder="어떤 현상을 확인했고, 어떤 조치를 했나요?"
                />
              </label>
              <label>
                주의사항{' '}
                <textarea
                  rows={3}
                  maxLength={1000}
                  value={form.caution}
                  onChange={(e) => field('caution', e.target.value)}
                  placeholder="다음 작업자가 확인해야 할 점"
                />
              </label>
              <div className="s3-actions">
                <button type="button" onClick={cancel}>
                  취소
                </button>
                <button className="s3-primary">노하우 저장</button>
              </div>
            </form>
          ) : active ? (
            <>
              <div className="s3-item-meta">
                <span className="s3-tag">{active.defect}</span>
                <span>{active.id}</span>
              </div>
              <h2 className="s3-detail-title">{active.title}</h2>
              <p className="s3-muted">
                {active.author} · {active.date}
              </p>
              <div className="s3-rule" />
              <h3>관련 작업</h3>
              {source && <Source row={source} />}
              <h3>작업 조건</h3>
              <p>{active.conditions || '기록된 조건이 없습니다.'}</p>
              <h3>조치 경험</h3>
              <p className="s3-prose">{active.content}</p>
              <h3>다음 작업자를 위한 주의사항</h3>
              <p className="s3-caution">
                {active.caution || '기록된 주의사항이 없습니다.'}
              </p>
              <div className="s3-actions">
                <span className="s3-muted">
                  노하우 저장은 판정·TASK 상태를 변경하지 않습니다.
                </span>
                {user?.role === 'MANAGER' && (
                  <Link
                    className="s3-primary"
                    to={'/handover?knowledge=' + active.id}
                  >
                    인수인계에 활용 →
                  </Link>
                )}
              </div>
            </>
          ) : (
            <div className="s3-empty">
              <h2>첫 노하우를 남겨 보세요</h2>
              <p>관련 작업과 조치 경험을 연결해 기록할 수 있습니다.</p>
            </div>
          )}
        </article>
      </div>
    </Stage>
  )
}
function summarize(kind: Draft['kind'], rows: Row[], knowledge: Knowledge[]) {
  const c = count(rows),
    pending = rows.filter((r) => r.model !== 'ok' && !r.memo)
  return kind === 'quality'
    ? `선택 기간에 검사 ${c.total}건이 기록되었습니다. 정상 ${c.ok}건, 결함 ${c.ng}건, 판단 보류 ${c.hold}건입니다.\n\n${pending.length}건은 작업자의 조치 기록 확인이 필요합니다. 결함 발생 조건과 조치 내용은 오른쪽 원본 기록을 확인해 주세요.\n\n${knowledge.length ? `선택한 현장 노하우 ${knowledge.length}건을 참고 자료로 첨부했습니다.` : '관련 노하우가 선택되지 않았습니다.'}\n재검사 결과가 충분하지 않아 조치 성공률은 판단할 수 없습니다.`
    : `조치 기록이 없는 확인 대상 ${pending.length}건을 다음 근무자가 확인해야 합니다.\n\n${
        pending
          .slice(0, 5)
          .map(
            (r) =>
              `${r.id} · ${r.line} ${r.proc}공정 — ${labels[r.st]}, 원본 분석 결과 확인 필요`,
          )
          .join('\n') || '선택 범위에 조치 기록이 없는 확인 대상이 없습니다.'
      }\n\n${knowledge.length ? '참고할 현장 노하우\n' + knowledge.map((k) => `${k.id} · ${k.title}\n${k.caution || k.content}`).join('\n\n') : '선택된 노하우가 없습니다. 현장 주의사항은 직접 확인해 작성해 주세요.'}\n\n인수인계 문서 확정과 TASK 완료는 별도입니다. 조치 기록만으로 실제 작업 완료를 판단하지 않습니다.`
}
function download(doc: Draft) {
  const c = count(doc.rows),
    html = `<!doctype html><html lang="ko"><meta charset="UTF-8"><title>${escapeHtml(doc.title)}</title><style>body{font:16px/1.7 sans-serif;color:#17212b;max-width:850px;margin:50px auto;padding:24px}h1{font-size:28px}pre{white-space:pre-wrap;font:inherit}section{border-top:1px solid #bbb;margin-top:28px}small{color:#555}@media print{body{margin:0}}</style><h1>${escapeHtml(doc.title)}</h1><p>미리보기 예시 데이터 · 실제 품질 문서가 아닙니다.</p><p>${escapeHtml(doc.from)} ~ ${escapeHtml(doc.to)} · ${escapeHtml(doc.scope)}</p><p>검사 ${c.total}건 / 정상 ${c.ok} / 결함 ${c.ng} / 판단 보류 ${c.hold}</p>${doc.kind === 'quality' ? templateDownload(doc.template ?? 'quality', doc.fields ?? {}, doc.rows, doc.purpose ?? '') : ''}<pre>${escapeHtml(doc.body)}</pre><section><h2>근거 기록</h2><p>${doc.rows.map((r) => escapeHtml(r.id)).join(', ')}</p>${doc.knowledge.map((k) => `<h3>${escapeHtml(k.id + ' ' + k.title)}</h3><p>${escapeHtml(k.content)}</p>`).join('')}</section><small>확정: ${escapeHtml(doc.by)} · ${escapeHtml(doc.confirmed)}</small></html>`,
    url = URL.createObjectURL(
      new Blob([html], { type: 'text/html;charset=utf-8' }),
    ),
    a = document.createElement('a')
  a.href = url
  a.download = doc.kind + '-' + doc.id + '.html'
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export function DocumentsPage({ kind }: { kind: Draft['kind'] }) {
  return (
    <Gate>
      <Documents key={kind} kind={kind} />
    </Gate>
  )
}
function Documents({ kind }: { kind: Draft['kind'] }) {
  const store = useContext(Context),
    rows = useRows(),
    { user } = useSession(),
    [params] = useSearchParams(),
    latest =
      rows
        .map((r) => r.date)
        .sort()
        .at(-1) || '2026-09-07'
  const [from, setFrom] = useState(latest.slice(0, 8) + '01'),
    [to, setTo] = useState(latest),
    [scope, setScope] = useState('전체 공정'),
    [template, setTemplate] = useState<ReportTemplate>('quality'),
    [purpose, setPurpose] = useState(reportTemplates.quality.purpose),
    [fields, setFields] = useState<ReportFields>({}),
    [period, setPeriod] = useState('custom'),
    [chosen, setChosen] = useState<string[]>(
      params.get('knowledge') ? [params.get('knowledge')!] : [],
    ),
    [current, setCurrent] = useState<Draft | null>(null),
    [body, setBody] = useState(''),
    [reviewed, setReviewed] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [notice, setNotice] = useNotice()
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current)
    },
    [],
  )
  const eligible = store.knowledge.filter((k) =>
      rows.some((r) => r.id === k.source),
    ),
    filtered = rows.filter(
      (r) =>
        r.date >= from &&
        r.date <= to &&
        (scope === '전체 공정' || r.line + ' ' + r.proc + '공정' === scope),
    ),
    shown = current?.rows ?? filtered,
    c = count(shown),
    pending = shown.filter((r) => r.model !== 'ok' && !r.memo),
    saved = store.docs.filter((d) => d.kind === kind),
    dirty =
      !!current &&
      !current.confirmed &&
      (body !== current.body ||
        JSON.stringify(fields) !== JSON.stringify(current.fields ?? {}))
  const activeTemplate = current?.template ?? (current ? 'quality' : template)
  useDirty(dirty)
  const frequencies = useMemo(() => {
    const names = Array.from(new Set(shown.flatMap((r) => Object.keys(r.p))))
    return names
      .map((name) => ({ name, n: shown.filter((r) => r.p[name] >= 80).length }))
      .filter((x) => x.n)
      .sort((a, b) => b.n - a.n)
      .slice(0, 5)
  }, [shown])
  const dates = Array.from(new Set(shown.map((r) => r.date))).sort(),
    daily = dates.map((date) => ({
      date,
      ...count(shown.filter((r) => r.date === date)),
    })),
    max = Math.max(1, ...daily.map((d) => d.total))
  function generate() {
    if (dirty && !confirm('저장하지 않은 수정을 닫고 새 초안을 만들까요?'))
      return
    setError('')
    if (!from || !to || from > to) {
      setError('시작일과 종료일을 확인해 주세요.')
      return
    }
    if (!filtered.length) {
      setError('선택한 기간·공정에 기록이 없습니다. 조건을 변경해 주세요.')
      return
    }
    if (kind === 'quality' && !purpose.trim()) {
      setError('작성 목적을 입력해 주세요.')
      return
    }
    if (
      kind === 'quality' &&
      ['nonconformance', 'notice'].includes(template) &&
      !filtered.some((r) => r.st === 'ng')
    ) {
      setError(
        '선택한 범위에 결함 판정이 없습니다. 판단 보류는 불량으로 확정하지 않습니다.',
      )
      return
    }
    setBusy(true)
    setNotice('')
    timer.current = setTimeout(() => {
      const knowledge = eligible.filter((k) => chosen.includes(k.id)),
        snapshot = structuredClone(filtered),
        d: Draft = {
          id: 'DOC-' + crypto.randomUUID().slice(0, 8),
          kind,
          title:
            kind === 'quality'
              ? reportTemplates[template].title
              : '공정 인수인계',
          ...(kind === 'quality'
            ? {
                template,
                purpose: purpose.trim(),
                fields: reportInitialFields(template, snapshot),
              }
            : {}),
          from,
          to,
          scope,
          rows: snapshot,
          knowledge: structuredClone(knowledge),
          body:
            kind === 'quality'
              ? reportBody(template, snapshot, purpose.trim())
              : summarize(kind, snapshot, knowledge),
          created: now(),
        }
      store.save(d)
      setCurrent(d)
      setFields(d.fields ?? {})
      setBody(d.body)
      setReviewed(false)
      setBusy(false)
      setNotice(
        '예시 기록으로 초안을 구성했습니다. 내용과 근거를 검토해 주세요.',
      )
    }, 450)
  }
  function open(d: Draft) {
    if (dirty && !confirm('저장하지 않은 수정을 닫고 문서를 열까요?')) return
    setCurrent(d)
    setFields(d.fields ?? {})
    setBody(d.body)
    setReviewed(false)
    setNotice('')
  }
  function save(confirming = false) {
    if (!current) return
    if (!body.trim()) {
      setError('문서 내용을 입력해 주세요.')
      return
    }
    if (
      fields.target?.trim() &&
      (!Number.isFinite(Number(fields.target)) ||
        Number(fields.target) < 0 ||
        Number(fields.target) > 100)
    ) {
      setError('불량률 목표는 0~100 사이의 숫자로 입력해 주세요.')
      return
    }
    const d = {
      ...current,
      body,
      fields: structuredClone(fields),
      ...(confirming ? { confirmed: now(), by: user!.name } : {}),
    }
    store.save(d)
    setCurrent(d)
    setError('')
    setNotice(
      confirming
        ? '문서를 확정했습니다. TASK 상태는 변경되지 않습니다.'
        : '초안 수정을 저장했습니다.',
      'success',
    )
  }
  const settings = (
    <>
      <section
        className={
          kind === 'quality' ? 's3-panel s3-report-settings' : 's3-panel'
        }
      >
        <div className="s3-section-title">
          <h2>작성 범위</h2>
          {kind === 'quality' && (
            <span>01 범위 선택 · 02 초안 검토 · 03 확정 및 내려받기</span>
          )}
        </div>
        <div className="s3-settings-grid">
          {kind === 'quality' && (
            <>
              <label>
                보고서 종류
                <select
                  aria-label="보고서 종류"
                  value={template}
                  onChange={(e) => {
                    const v = e.target.value as ReportTemplate
                    setTemplate(v)
                    setPurpose(reportTemplates[v].purpose)
                  }}
                >
                  {Object.entries(reportTemplates).map(([key, t]) => (
                    <option key={key} value={key}>
                      {t.title}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                작성 목적
                <textarea
                  aria-label="작성 목적"
                  rows={2}
                  maxLength={500}
                  value={purpose}
                  onChange={(e) => setPurpose(e.target.value)}
                />
              </label>
            </>
          )}
          <label>
            기간 설정
            <select
              aria-label="기간 설정"
              value={period}
              onChange={(e) => {
                setPeriod(e.target.value)
                if (e.target.value === 'week') {
                  const d = new Date(latest + 'T12:00:00Z')
                  d.setUTCDate(d.getUTCDate() - 6)
                  setFrom(d.toISOString().slice(0, 10))
                  setTo(latest)
                }
                if (e.target.value === 'month') {
                  setFrom(latest.slice(0, 8) + '01')
                  setTo(latest)
                }
              }}
            >
              <option value="custom">직접 기간 지정</option>
              <option value="week">예시 최근 7일</option>
              <option value="month">예시 기준 월 누적</option>
            </select>
          </label>
          <label>
            시작일
            <input
              type="date"
              value={from}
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
              onChange={(e) => {
                setTo(e.target.value)
                setPeriod('custom')
              }}
            />
          </label>
          <label>
            라인·공정
            <select
              aria-label="라인·공정"
              value={scope}
              onChange={(e) => setScope(e.target.value)}
            >
              <option>전체 공정</option>
              {Array.from(
                new Set(rows.map((r) => r.line + ' ' + r.proc + '공정')),
              )
                .sort()
                .map((s) => (
                  <option key={s}>{s}</option>
                ))}
            </select>
          </label>
        </div>
        <details className="s3-settings-knowledge">
          <summary>참고할 노하우 선택 · {chosen.length}건</summary>
          <div className="s3-knowledge-picker">
            {eligible.map((k) => (
              <label className="s3-check" key={k.id}>
                <input
                  type="checkbox"
                  checked={chosen.includes(k.id)}
                  onChange={(e) =>
                    setChosen((a) =>
                      e.target.checked
                        ? [...a, k.id]
                        : a.filter((x) => x !== k.id),
                    )
                  }
                />
                <span>
                  {k.title}
                  <small>
                    {k.id} · {k.defect}
                  </small>
                </span>
              </label>
            ))}
          </div>
        </details>
        <div className="s3-settings-bottom">
          <p className="s3-muted">
            현재 조건의 기록 <strong>{filtered.length}건</strong>
          </p>
          <button
            className="s3-primary s3-full"
            onClick={generate}
            disabled={busy}
          >
            {busy
              ? '초안 구성 중…'
              : current
                ? '새 초안 만들기'
                : '초안 만들기'}
          </button>
        </div>
        <p className="s3-footnote">
          예시 기록으로 구성합니다. 실제 AI 생성은 연결 전입니다. 종류·목적·범위
          변경은 새 초안에 적용됩니다.
        </p>
      </section>
    </>
  )
  const history = (
    <>
      <section className="s3-panel">
        <div className="s3-section-title">
          <h2>작성 이력</h2>
          <span>{saved.length}건</span>
        </div>
        {saved.length ? (
          saved.map((d) => (
            <button
              className={
                's3-history-item ' + (current?.id === d.id ? 'selected' : '')
              }
              key={d.id}
              onClick={() => open(d)}
            >
              <strong>
                {d.title}
                <br />
                {d.from.slice(5)} — {d.to.slice(5)} · {d.scope}
              </strong>
              <span>
                {d.confirmed ? '확정' : '초안'} · {d.created.slice(5)}
              </span>
            </button>
          ))
        ) : (
          <p className="s3-muted">작성한 문서가 여기에 남습니다.</p>
        )}
      </section>
    </>
  )
  return (
    <Stage>
      <div className="s3-heading">
        <div>
          <h1>{kind === 'quality' ? '보고서 작성' : '공정 인수인계'}</h1>
          <p>
            {kind === 'quality'
              ? '누적된 품질 기록을 모아, 근거 있는 보고서로 정리합니다.'
              : '다음 근무자가 확인할 작업과 현장의 경험을 함께 전달합니다.'}
          </p>
        </div>
        <span className="s3-muted">생성·검토·확정</span>
      </div>
      <nav className="s3-tabs" aria-label="문서 종류">
        <NavLink to="/reports">품질 보고서</NavLink>
        <NavLink to="/handover">공정 인수인계</NavLink>
      </nav>
      {kind === 'quality' && settings}
      <div
        className={
          's3-doc-layout' + (kind === 'quality' ? ' s3-report-layout' : '')
        }
      >
        {kind !== 'quality' && (
          <aside className="s3-doc-controls">
            {settings}
            {history}
          </aside>
        )}
        <article className="s3-document" aria-busy={busy}>
          <div className="s3-doc-top">
            <span>{current?.id || '새 문서'}</span>
            <span
              className={'s3-tag ' + (current?.confirmed ? 'confirmed' : '')}
            >
              {current?.confirmed ? '확정' : current ? '검토 중' : '생성 전'}
            </span>
          </div>
          <h2>
            {kind === 'quality'
              ? (current?.title ?? reportTemplates[template].title)
              : '다음 근무자를 위한 인수인계'}
          </h2>
          <p className="s3-muted">
            {current
              ? `${current.from} — ${current.to} · ${current.scope}`
              : kind === 'quality'
                ? '위에서 종류와 기간을 선택한 뒤 초안 만들기를 눌러 주세요.'
                : '왼쪽에서 작성 범위를 선택하고 초안을 만들어 주세요.'}
          </p>
          {kind === 'quality' && (
            <p className="s3-report-purpose">
              {current?.purpose ?? reportTemplates[activeTemplate].purpose}
            </p>
          )}
          {kind === 'quality' && (
            <>
              <dl className="s3-document-meta">
                <div>
                  <dt>문서 번호</dt>
                  <dd>{current?.id || '초안 생성 시 부여'}</dd>
                </div>
                <div>
                  <dt>작성 일시</dt>
                  <dd>{current?.created || '생성 전'}</dd>
                </div>
                <div>
                  <dt>대상 기간</dt>
                  <dd>
                    {current?.from ?? from} — {current?.to ?? to}
                  </dd>
                </div>
                <div>
                  <dt>대상 공정</dt>
                  <dd>{current?.scope ?? scope}</dd>
                </div>
              </dl>
              <p className="s3-form-reference">
                참고 양식 · {reportTemplates[activeTemplate].source}
              </p>
            </>
          )}
          <div className="s3-rule" />
          {kind === 'quality' && activeTemplate !== 'quality' ? (
            <ReportForm
              template={activeTemplate}
              fields={current ? fields : {}}
              readOnly={!current || !!current.confirmed}
              rows={shown}
              onChange={(key, value) => {
                setFields((f) => ({ ...f, [key]: value }))
                setReviewed(false)
              }}
            />
          ) : kind === 'quality' ? (
            <>
              <h3>품질 현황</h3>
              <dl className="s3-counts">
                <div>
                  <dt>전체 검사</dt>
                  <dd>
                    {c.total}
                    <small>건</small>
                  </dd>
                </div>
                <div>
                  <dt>정상</dt>
                  <dd className="ok">{c.ok}</dd>
                </div>
                <div>
                  <dt>결함</dt>
                  <dd className="ng">{c.ng}</dd>
                </div>
                <div>
                  <dt>판단 보류</dt>
                  <dd className="hold">{c.hold}</dd>
                </div>
              </dl>
              <div className="s3-chart-grid">
                <section>
                  <h3>일별 판정 추이</h3>
                  <div
                    className="s3-trend"
                    role="img"
                    aria-label={daily
                      .map(
                        (d) =>
                          `${d.date}: 정상 ${d.ok}, 결함 ${d.ng}, 보류 ${d.hold}`,
                      )
                      .join('; ')}
                  >
                    {daily.map((d) => (
                      <div key={d.date} className="s3-trend-column">
                        <small>{d.total}</small>
                        <div
                          className="s3-trend-stack"
                          style={{ height: Math.max(2, (d.total / max) * 96) }}
                          title={`${d.date} 정상 ${d.ok} / 결함 ${d.ng} / 보류 ${d.hold}`}
                        >
                          <i
                            style={{ flex: d.hold, background: 'var(--hold)' }}
                          />
                          <i style={{ flex: d.ng, background: 'var(--ng)' }} />
                          <i style={{ flex: d.ok, background: 'var(--ok)' }} />
                        </div>
                        <span>{d.date.slice(5).replace('-', '/')}</span>
                      </div>
                    ))}
                  </div>
                  <p className="s3-footnote">
                    정상 · 결함 · 판단 보류 / 건수 기준
                  </p>
                </section>
                <section>
                  <h3>주요 결함 빈도</h3>
                  {frequencies.length ? (
                    frequencies.map((f) => (
                      <div className="s3-frequency" key={f.name}>
                        <span>{f.name}</span>
                        <div>
                          <i
                            style={{
                              width: (f.n / frequencies[0].n) * 100 + '%',
                            }}
                          />
                        </div>
                        <strong>{f.n}</strong>
                      </div>
                    ))
                  ) : (
                    <p className="s3-muted">
                      해당 범위의 기준 초과 결함이 없습니다.
                    </p>
                  )}
                  <p className="s3-footnote">
                    표시 기준 80% 이상 · 한 작업에 여러 결함 포함
                  </p>
                </section>
              </div>
              <QualityDetail rows={shown} />
            </>
          ) : (
            <>
              <div className="s3-section-title">
                <h3>다음 근무자가 확인할 작업</h3>
                <strong className="hold">{pending.length}건</strong>
              </div>
              <p className="s3-muted">
                예시 데이터에서 조치 기록이 없는 결함·보류 작업입니다. 실제 TASK
                완료 여부와는 다를 수 있습니다.
              </p>
              <div className="s3-pending">
                {pending.length ? (
                  pending.map((r) => <Source key={r.id} row={r} />)
                ) : (
                  <p className="s3-muted">현재 범위에 확인 대상이 없습니다.</p>
                )}
              </div>
              <h3>최근 조치 기록</h3>
              {shown
                .filter((r) => r.memo)
                .slice(0, 2)
                .map((r) => (
                  <div className="s3-action-record" key={r.id}>
                    <Link to={'/result?inspection_id=' + r.id}>
                      {r.id} · {r.line} {r.proc}공정
                    </Link>
                    <p>{r.memo!.text}</p>
                  </div>
                ))}
            </>
          )}
          <div className="s3-section-title">
            <h3>
              {kind === 'quality'
                ? activeTemplate === 'quality'
                  ? '주요 변화와 검토 의견'
                  : '발생 내용·추가 검토 의견'
                : '교대 전달 사항'}
            </h3>
            {current && (
              <span>
                {current.confirmed ? '확정된 내용' : '직접 수정할 수 있습니다'}
              </span>
            )}
          </div>
          {current ? (
            <label className="s3-editor-label">
              <span className="s3-sr-only">문서 내용</span>
              <textarea
                className="s3-editor"
                rows={kind === 'quality' ? 8 : 10}
                maxLength={12000}
                readOnly={!!current.confirmed}
                value={body}
                onChange={(e) => {
                  setBody(e.target.value)
                  setReviewed(false)
                }}
              />
            </label>
          ) : (
            <div className="s3-empty-draft">
              <h3>근거를 먼저 확인하고, 초안을 완성하세요.</h3>
              <p>
                초안을 만들면 선택한 기록의 요약이 여기에 표시됩니다.
                <br />
                검토 후 수정한 내용을 저장하고 문서를 확정할 수 있습니다.
              </p>
            </div>
          )}
          <p className="s3-data-gap">
            데이터 부족 · 재검사 결과와 검증된 성공률은 포함되어 있지 않습니다.
          </p>
          {error && (
            <p className="s3-error" role="alert">
              {error}
            </p>
          )}
          <NoticeToast notice={notice} onClose={() => setNotice('')} />
          {current && (
            <footer className="s3-doc-footer">
              {current.confirmed ? (
                <>
                  <p>
                    확정자 <strong>{current.by}</strong> · {current.confirmed}
                  </p>
                  <button
                    className="s3-primary"
                    onClick={() => download(current)}
                  >
                    문서 내려받기 (.html)
                  </button>
                </>
              ) : (
                <>
                  <label className="s3-check">
                    <input
                      type="checkbox"
                      checked={reviewed}
                      onChange={(e) => setReviewed(e.target.checked)}
                    />
                    <span>내용과 근거를 검토했습니다.</span>
                  </label>
                  <div className="s3-actions">
                    <button onClick={() => save()} disabled={!dirty}>
                      초안 저장
                    </button>
                    <button
                      className="s3-primary"
                      disabled={!reviewed || !body.trim() || busy}
                      onClick={() => save(true)}
                    >
                      검토 완료 · 확정
                    </button>
                  </div>
                </>
              )}
            </footer>
          )}
        </article>
        <aside className="s3-evidence">
          {kind === 'quality' && (
            <>
              <section className="s3-review-guide">
                <h2>보고서 작성 순서</h2>
                <ol>
                  <li>위에서 종류·기간·공정을 선택합니다.</li>
                  <li>초안을 만들고 집계·조치 기록을 확인합니다.</li>
                  <li>확인 필요한 항목과 검토 의견을 작성합니다.</li>
                  <li>내용을 검토한 뒤 확정하고 내려받습니다.</li>
                </ol>
                {current &&
                  reportTemplates[activeTemplate].fields.length > 0 && (
                    <p className="s3-footnote">
                      추가 작성 항목 ·{' '}
                      {
                        reportTemplates[activeTemplate].fields.filter(
                          (f) => !fields[f.key]?.trim(),
                        ).length
                      }
                      개 미입력
                    </p>
                  )}
                <a
                  href="https://app.notion.com/p/3df1122f259380b0b56bfc709c75a3e4"
                  target="_blank"
                  rel="noreferrer"
                >
                  참고 양식 모음 ↗
                </a>
              </section>
              <div className="s3-report-history">{history}</div>
            </>
          )}
          <h2>근거 기록</h2>
          <p className="s3-muted">
            {current
              ? '생성 시점의 기록을 기준으로 작성된 문서입니다.'
              : '선택 범위에서 확인할 수 있는 기록입니다.'}
          </p>
          <details open>
            <summary>
              작업 기록 <span>{shown.length}건</span>
            </summary>
            <div className="s3-evidence-records">
              {shown.slice(0, 12).map((r) => (
                <Source key={r.id} row={r} />
              ))}
              {shown.length > 12 && (
                <p className="s3-footnote">
                  전체 {shown.length}건 중 최근 12건 표시
                </p>
              )}
            </div>
          </details>
          <details open>
            <summary>
              현장 노하우{' '}
              <span>
                {
                  (
                    current?.knowledge ??
                    eligible.filter((k) => chosen.includes(k.id))
                  ).length
                }
                건
              </span>
            </summary>
            {(
              current?.knowledge ??
              eligible.filter((k) => chosen.includes(k.id))
            ).map((k) => (
              <Link
                className="s3-evidence-knowledge"
                to={'/knowhow?id=' + k.id}
                key={k.id}
              >
                <small>
                  {k.id} · {k.defect}
                </small>
                <strong>{k.title}</strong>
                <span>원본 노하우 보기 →</span>
              </Link>
            ))}
            <Link className="s3-text-link" to="/knowhow">
              노하우 찾아보기 →
            </Link>
          </details>
          <div className="s3-evidence-note">
            <h3>검토할 때 확인하세요</h3>
            <p>기록의 기간과 공정이 맞는지 확인하세요.</p>
            <p>
              노하우의 조치 경험이 현재 설비 조건에도 해당하는지 확인하세요.
            </p>
            <p>확인할 수 없는 효과나 수치는 추가하지 않습니다.</p>
          </div>
        </aside>
      </div>
    </Stage>
  )
}
