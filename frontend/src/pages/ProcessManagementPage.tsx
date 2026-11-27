import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from 'react'
import {
  DEFAULT_DEFECT_THRESHOLDS,
  DEFECT_THRESHOLD_CODES,
  DEFECT_THRESHOLD_NAMES,
  meetsDefectThreshold,
  saveDefectThresholds,
  useDefectThresholds,
  type DefectThresholdCode,
  type DefectThresholds,
} from '../api/defectThresholds'
import { useSession } from '../auth/session'
import { listProcesses, type ProcessOut } from '../api/inspections'
import { SIDES, type Side } from './side'
import {
  confirmAsk,
  useUnsavedGuard,
} from '../components/feedback/useUnsavedGuard'
import './ProcessManagementPage.css'

// 기본값에서 기준 미만 29%가 기준 이상 17%보다 뒤에 오는 예시다.
const EXAMPLE_SCORES: DefectThresholds = {
  C08: 0.17,
  C09: 0.26,
  C05: 0.24,
  C01: 0.29,
}
const exampleByScore = [...DEFECT_THRESHOLD_CODES].sort(
  (a, b) => EXAMPLE_SCORES[b] - EXAMPLE_SCORES[a],
)
const percent = (ratio: number) => Number((ratio * 100).toFixed(2))

function Preview({
  values,
  side,
  children,
}: {
  values: DefectThresholds
  side: Side
  children?: ReactNode
}) {
  return (
    <section className="pm-panel pm-preview" aria-labelledby="pm-preview-title">
      <h2 id="pm-preview-title">분석 결과 미리보기</h2>
      <p className="pm-description">{side} 공정 · 예시 검사 1건</p>
      {children}
      <p className="pm-legend">
        <i aria-hidden="true" /> 막대는 점수, 점선은 결함별 기준
      </p>
      {[true, false].map((over) => {
        const codes = exampleByScore.filter(
          (code) =>
            meetsDefectThreshold(EXAMPLE_SCORES[code], values[code]) === over,
        )
        return (
          <section className="pm-group" key={String(over)}>
            <h3>
              {over ? '기준 이상' : '기준 미만'} <span>{codes.length}건</span>
            </h3>
            {codes.length === 0 && <p className="pm-empty">해당 결함 없음</p>}
            {codes.map((code) => (
              <div
                className={'pm-chart-row' + (over ? ' over' : '')}
                key={code}
              >
                <strong>{DEFECT_THRESHOLD_NAMES[code]}</strong>
                <div
                  className="pm-track"
                  style={
                    { '--rs-threshold': percent(values[code]) } as CSSProperties
                  }
                  role="img"
                  aria-label={`기준 ${percent(values[code])}% · ${over ? '충족' : '미충족'}`}
                >
                  <span
                    style={{ width: percent(EXAMPLE_SCORES[code]) + '%' }}
                  />
                  <i />
                  <small className="cut-label" aria-hidden="true">
                    {percent(values[code])}%
                  </small>
                </div>
                <b>{percent(EXAMPLE_SCORES[code])}%</b>
              </div>
            ))}
          </section>
        )
      })}
    </section>
  )
}

export default function ProcessManagementPage() {
  const { user } = useSession()
  const { thresholds, status, error, reload } = useDefectThresholds(
    user?.user_id ?? null,
  )
  const [edits, setEdits] = useState<Partial<DefectThresholds>>({})
  const [scope, setScope] = useState<Side | 'all'>('RH')
  const [previewSide, setPreviewSide] = useState<Side>('RH')
  const [processes, setProcesses] = useState<ProcessOut[]>([])
  const [processError, setProcessError] = useState(false)
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const request = new AbortController()
    listProcesses(request.signal)
      .then((rows) => {
        if (!request.signal.aborted) {
          setProcesses(rows)
          setProcessError(
            !SIDES.every((side) => rows.some((row) => row.code === side)),
          )
        }
      })
      .catch(() => {
        if (!request.signal.aborted) setProcessError(true)
      })
    return () => request.abort()
  }, [retry, user?.user_id])
  const [saving, setSaving] = useState(false)
  const [savedMessage, setSavedMessage] = useState('')
  const [saveError, setSaveError] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)
  const pending = useRef(false)
  const bulk = scope === 'all'
  const targets = bulk ? SIDES : [scope]
  const preview = bulk ? previewSide : scope
  const confirmed = (side: Side) => {
    const process = processes.find((row) => row.code === side)
    return process && thresholds?.[process.process_id]
  }
  const baseFor = (side: Side) => confirmed(side) ?? DEFAULT_DEFECT_THRESHOLDS
  const base = baseFor(bulk ? 'RH' : scope)
  const values = { ...base, ...edits }
  const changed = DEFECT_THRESHOLD_CODES.filter(
    (code) =>
      edits[code] !== undefined &&
      targets.some((side) => edits[code] !== baseFor(side)[code]),
  )
  const ready =
    status === 'ready' &&
    !processError &&
    targets.every((side) => confirmed(side))
  const canSave = ready && user?.role === 'MANAGER' && !user.read_only

  function update(code: DefectThresholdCode, value: number) {
    setEdits((current) => {
      const next = { ...current }
      if (!bulk && value === base[code]) delete next[code]
      else next[code] = value
      return next
    })
    setSavedMessage('')
    setSaveError('')
  }

  async function chooseScope(next: Side | 'all') {
    if (next === scope || pending.current) return
    if (
      changed.length &&
      !(await confirmAsk('변경한 임계값을 취소하고 이동할까요?', {
        cancel: '계속 조정',
        confirm: '변경 취소 후 이동',
      }))
    )
      return
    setScope(next)
    if (next === 'all' && scope !== 'all') setPreviewSide(scope)
    setEdits({})
    setSavedMessage('')
    setSaveError('')
  }

  async function apply() {
    if (!user || !canSave || pending.current || !changed.length) return false
    pending.current = true
    setSaving(true)
    setSavedMessage('')
    setSaveError('')
    dialog.current?.close()
    try {
      const ids = processes
        .filter((row) => targets.includes(row.code))
        .map((row) => row.process_id)
      const patch = Object.fromEntries(
        changed.map((code) => [code, edits[code]]),
      )
      await saveDefectThresholds(user.user_id, ids, patch)
      setEdits({})
      setSavedMessage('서버에 임계값을 저장했습니다.')
      return true
    } catch (e) {
      setSaveError(
        e instanceof Error ? e.message : '임계값을 저장하지 못했습니다.',
      )
      return false
    } finally {
      pending.current = false
      setSaving(false)
    }
  }

  const dirty = Boolean(
    (thresholds && !user?.read_only && changed.length) || saving,
  )
  useUnsavedGuard(
    dirty,
    apply,
    async () =>
      !pending.current &&
      (await confirmAsk('변경한 임계값을 취소하고 이동할까요?', {
        cancel: '계속 조정',
        confirm: '변경 취소 후 이동',
      })),
  )

  return (
    <section className="pm-page" aria-labelledby="pm-title">
      <header className="pm-heading">
        <h1 id="pm-title">공정 관리</h1>
        <p>
          공정별 기준을 조정하거나 선택한 결함을 모든 공정에 일괄 적용합니다.
        </p>
      </header>
      <div className="pm-grid">
        <section
          className="pm-panel pm-editor"
          aria-labelledby="pm-editor-title"
          data-unsaved-region={dirty || undefined}
        >
          <h2 id="pm-editor-title">결함 임계값 설정</h2>
          <div className="pm-scope">
            <h3 id="pm-scope-title">대상 공정</h3>
            <div
              className="shift-picker process-picker"
              role="group"
              aria-labelledby="pm-scope-title"
            >
              {([...SIDES, 'all'] as const).map((side) => (
                <button
                  type="button"
                  key={side}
                  aria-pressed={side === scope}
                  disabled={saving}
                  onClick={() => void chooseScope(side)}
                >
                  {side === 'all' ? '전체 공정' : `${side} 공정`}
                </button>
              ))}
            </div>
          </div>
          <p className="pm-description">
            {bulk
              ? '선택한 결함의 기준만 RH·LH에 함께 적용합니다.'
              : '결함을 검출하는 데 필요한 최소 점수입니다.'}
          </p>
          {(status === 'error' ||
            saveError ||
            processError ||
            (status === 'ready' && processes.length > 0 && !ready)) && (
            <div className="pm-api-note">
              <p role="alert">
                {saveError ||
                  (processError
                    ? '대상 공정 목록을 확인할 수 없습니다.'
                    : error || '대상 공정의 임계값을 다시 조회해 주세요.')}{' '}
                {targets.every((side) => confirmed(side))
                  ? '다시 조회하면 서버에 적용된 기준을 확인할 수 있습니다.'
                  : '초기 기준으로 미리볼 수 있습니다. 서버 기준을 불러온 뒤 저장할 수 있습니다.'}
              </p>
              <button
                type="button"
                className="pm-secondary"
                onClick={() => {
                  setSaveError('')
                  setRetry((value) => value + 1)
                  void reload()
                }}
              >
                다시 조회
              </button>
            </div>
          )}
          {user?.read_only && (
            <p className="pm-api-note">
              읽기 전용 접속입니다. 변경한 값은 미리보기에서 확인할 수 있습니다.
            </p>
          )}
          <div className="pm-controls">
            {DEFECT_THRESHOLD_CODES.map((code) => {
              const initial = DEFAULT_DEFECT_THRESHOLDS[code]
              const value = values[code]
              const selected = Object.hasOwn(edits, code)
              const mixed =
                bulk && !selected && baseFor('RH')[code] !== baseFor('LH')[code]
              const guidance =
                value < initial
                  ? '기준을 낮추면 놓치는 결함이 줄 수 있습니다. 정상 용접까지 결함으로 잡아 재확인이 늘 수 있습니다.'
                  : value > initial
                    ? '기준을 높이면 정상 용접을 다시 확인하는 일이 줄 수 있습니다. 실제 결함을 놓칠 가능성이 커집니다.'
                    : ''
              return (
                <div className="pm-control" key={code}>
                  {bulk && (
                    <div className="pm-bulk-row">
                      <label>
                        <input
                          type="checkbox"
                          checked={selected}
                          disabled={saving}
                          aria-label={`${DEFECT_THRESHOLD_NAMES[code]} 일괄 변경`}
                          onChange={(event) => {
                            if (event.currentTarget.checked)
                              update(code, base[code])
                            else {
                              setEdits((old) => {
                                const next = { ...old }
                                delete next[code]
                                return next
                              })
                              setSaveError('')
                              setSavedMessage('')
                            }
                          }}
                        />{' '}
                        일괄 변경
                      </label>
                      <small>
                        RH {percent(baseFor('RH')[code])}% · LH{' '}
                        {percent(baseFor('LH')[code])}%
                      </small>
                    </div>
                  )}
                  <div className="pm-control-head">
                    <label htmlFor={'pm-' + code}>
                      {DEFECT_THRESHOLD_NAMES[code]}
                    </label>
                    <strong>
                      {mixed ? '공정별 상이' : `${percent(value)}%`}
                    </strong>
                  </div>
                  <input
                    id={'pm-' + code}
                    type="range"
                    min="0"
                    max="100"
                    step="1"
                    value={percent(value)}
                    disabled={saving || (bulk && !selected)}
                    style={
                      { '--pm-value': percent(value) + '%' } as CSSProperties
                    }
                    aria-valuetext={
                      mixed ? '공정별 상이' : percent(value) + '%'
                    }
                    aria-describedby={'pm-hint-' + code}
                    onChange={(event) =>
                      update(code, event.currentTarget.valueAsNumber / 100)
                    }
                  />
                  <div className="pm-scale">
                    <span>0%</span>
                    <span>초기 기준 {percent(initial)}%</span>
                    <span>100%</span>
                  </div>
                  <p
                    className="pm-hint"
                    id={'pm-hint-' + code}
                    aria-live="polite"
                    hidden={!guidance || (bulk && !selected)}
                  >
                    {guidance}
                  </p>
                </div>
              )
            })}
          </div>
          <div className="pm-actions">
            <span role="status">
              {saving
                ? '서버에 적용 중…'
                : savedMessage ||
                  (status === 'loading' || status === 'idle'
                    ? '서버 기준 조회 중…'
                    : changed.length
                      ? `${changed.length}개 기준 변경 중`
                      : '')}
            </span>
            <button
              type="button"
              className="pm-secondary"
              disabled={!Object.keys(edits).length || saving}
              onClick={() => {
                setEdits({})
                setSavedMessage('')
                setSaveError('')
              }}
            >
              변경 취소
            </button>
            <button
              type="button"
              className="pm-primary"
              disabled={!canSave || !changed.length || saving}
              onClick={() => dialog.current?.showModal()}
            >
              변경 확인
            </button>
          </div>
        </section>
        <Preview values={{ ...baseFor(preview), ...edits }} side={preview}>
          {bulk && (
            <label className="pm-preview-select">
              미리볼 공정
              <select
                value={previewSide}
                onChange={(event) =>
                  setPreviewSide(event.currentTarget.value as Side)
                }
              >
                {SIDES.map((side) => (
                  <option key={side}>{side}</option>
                ))}
              </select>
            </label>
          )}
        </Preview>
      </div>
      <dialog
        className="pm-dialog"
        ref={dialog}
        aria-labelledby="pm-confirm-title"
        aria-describedby="pm-confirm-impact"
      >
        <h2 id="pm-confirm-title">변경할 임계값 확인</h2>
        <p>
          {bulk ? '전체 공정' : `${scope} 공정`} · {changed.length}개 기준 변경
        </p>
        <dl className="pm-review">
          {changed.map((code) => (
            <div key={code}>
              <dt>{DEFECT_THRESHOLD_NAMES[code]}</dt>
              <dd>
                {bulk
                  ? `RH ${percent(baseFor('RH')[code])}% · LH ${percent(baseFor('LH')[code])}%`
                  : `${percent(base[code])}%`}{' '}
                → {percent(values[code])}%
              </dd>
            </div>
          ))}
        </dl>
        <p id="pm-confirm-impact">
          과거 검사의 AI 판정과 관련 집계도 새 기준으로 다시 계산합니다.
          작업자가 확정한 최종 판정과 조치 기록은 보존됩니다.
        </p>
        <div className="pm-actions">
          <button
            type="button"
            className="pm-secondary"
            onClick={() => dialog.current?.close()}
          >
            계속 조정
          </button>
          <button
            type="button"
            className="pm-primary"
            disabled={!canSave || !changed.length || saving}
            onClick={() => void apply()}
          >
            변경 적용
          </button>
        </div>
      </dialog>
    </section>
  )
}
