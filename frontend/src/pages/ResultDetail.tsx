// 상세 분석 결과 모달 — 10/1 이관본(v82 v4-3) ovDetail 구성 그대로.
// 폼 상태(판정·메모·사유)와 저장은 ResultPage 것을 그대로 받아 쓴다.
import { Fragment, useEffect, useState, type ReactNode } from 'react'
import { VoiceInput } from '../components/VoiceInput'
import { WordList } from '../components/WordList'
import { getSimilar, type SimilarOut } from '../api/inspections'
import {
  JUDGES,
  judgeModel,
  kst,
  MODEL_LABEL,
  stampNow,
  type Judge,
  type Bead,
  type DefectProbability,
  type Record_,
} from './result-model'

type Props = {
  r: Record_
  /** 오른쪽 패널에서 고른 비드 — 판정·사진·결함 수는 이 비드 기준 */
  bead: Bead
  top3: DefectProbability[]
  thresholdNote: string | null
  bar: (p: DefectProbability) => ReactNode
  autoOk: boolean
  judge: Judge | null
  setJudge: (j: Judge | null) => void
  memo: string
  setMemo: (m: string) => void
  reason: string
  setReason: (s: string) => void
  formMsg: string
  who: string
  busy: boolean
  setEdit: (e: boolean) => void
  onSave: () => void
  onZoom: () => void
  onClose: () => void
  similarCount: (k: string) => number
  onKnow: (k: string) => void
  onSimilar: (k: string) => void
}

export function ResultDetail(p: Props) {
  const { r, bead, top3, autoOk } = p
  // 판정 전 건은 처음부터 작성 모드, 기록이 있으면 '메모 수정'을 눌러야 열린다
  // 기록(memoAt)이 바뀌면 작성 모드가 저절로 닫히도록, 열었을 때의 기록 시각과 함께 기억한다 (effect 없이)
  const memoAt = r.memo?.at
  const [edit, setEdit] = useState<{ at?: string; on: boolean }>({ on: false })
  const dEdit = edit.on && edit.at === memoAt
  const setDEdit = (on: boolean) => setEdit({ at: memoAt, on })

  const editing = dEdit && !autoOk
  const pickRo = autoOk || !editing
  const picked = autoOk ? '정상' : (p.judge ?? r.memo?.judge ?? null)
  const key = top3[0]?.[0] ?? ''
  // 유사 사례 — 서버 검색(GET /api/inspections/{id}/similar). 11-06: 고정 데이터(PAST) 대체
  // 판정 id 별 결과를 들고 있다가 현재 판정과 다르면 '찾는 중'으로 본다 (effect 안에서 동기 setState 를 피함)
  const [sim, setSim] = useState<{
    id: number
    out: SimilarOut | null
    error: boolean
  } | null>(null)
  useEffect(() => {
    const c = new AbortController()
    getSimilar(r.id, 3, c.signal)
      .then((out) => setSim({ id: r.id, out, error: false }))
      .catch(() => {
        if (!c.signal.aborted) setSim({ id: r.id, out: null, error: true })
      })
    return () => c.abort()
  }, [r.id])
  const similar = sim?.id === r.id ? sim.out : null
  const simState: 'loading' | 'ok' | 'error' =
    sim?.id !== r.id ? 'loading' : sim.error ? 'error' : 'ok'
  /** 현장 지식 → 조치 기록 순으로 합쳐 카드 3장까지 */
  const similarCases = (() => {
    if (!similar) return []
    const know = similar.knowhow.map((k) => ({
      key: 'k' + k.knowhow_id,
      kind: 'knowhow' as const,
      head: k.title || k.content,
      caseId: `K-${k.knowhow_id}`,
      when: `${kst(k.created_at)[0]} · ${k.author_name}`,
      result: k.caution ? `주의 · ${k.caution}` : null,
      effective: false,
      similarity: k.similarity === null ? null : Math.round(k.similarity * 100),
    }))
    const acts = similar.actions.map((a) => ({
      key: 'a' + a.action_id,
      kind: 'action' as const,
      head: a.content,
      caseId: `W-${a.inspection_id}`,
      when: kst(a.performed_at).join(' '),
      result: a.result_status
        ? `${a.result_status}${a.effective ? ' · 효과 있음' : ''}`
        : null,
      effective: a.effective,
      similarity: null as number | null,
    }))
    return [...know, ...acts].slice(0, 3)
  })()
  const startEdit = () => {
    p.setEdit(true)
    setDEdit(true)
  }

  const heroNote = r.memo ? (
    <div className="rs-dt-note ok">
      <b>✓ 작업자 판정 완료</b>
      <span>
        {r.memo.judge} 확정 · {r.memo.at}
      </span>
    </div>
  ) : autoOk ? (
    <div className="rs-dt-note ok">
      <b>✓ 정상 · 자동 확정</b>
      <span>저장된 AI 판정 · 정상</span>
    </div>
  ) : (
    <div className="rs-dt-note hold">
      <b>! 작업자 판정 미완료</b>
      <span>최종 판단 후 조치해 주세요.</span>
    </div>
  )

  let memoBody: ReactNode
  if (editing) {
    memoBody = (
      <div className="rs-dt-edit">
        <textarea
          className="rs-dt-ta"
          maxLength={200}
          value={p.memo}
          onChange={(e) => p.setMemo(e.target.value)}
          placeholder="예) 기공 2건 확인. 가스 유량 18 → 20L/min 조정 후 재용접, 재검사 통과. (정식 명칭 사용)"
          aria-label="조치 메모"
          autoFocus
        />
        <div className="rs-dt-row">
          <span className="mono">{p.memo.length} / 200자</span>
          <VoiceInput
            disabled={p.busy}
            onText={(t) => p.setMemo(t.slice(0, 200))}
          />
        </div>
        <label className="rs-reason">
          판정 변경 사유{' '}
          <small>AI와 다르게 판정하거나 기존 판정을 변경할 때 입력</small>
          <textarea
            maxLength={500}
            value={p.reason}
            onChange={(e) => p.setReason(e.target.value)}
            placeholder="확인한 근거와 판정을 바꾼 이유를 입력하세요."
          />
        </label>
        <span className="rs-dt-stamp mono">
          작성자 {p.who} · 저장 시각 자동 기록 ({stampNow()})
        </span>
        {p.formMsg && <span className="rs-judge-msg">{p.formMsg}</span>}
      </div>
    )
  } else if (r.memo) {
    const m = r.memo
    memoBody = (
      <>
        <div className="rs-dt-mleft">
          <b className={judgeModel(m.judge)}>
            <i className="dot" />
            {m.judge}
          </b>
          <span className="mono">
            {m.at} · 작성 {m.by}
          </span>
          <span>
            {judgeModel(m.judge) === r.model
              ? '모델 판정 그대로 확정'
              : `${MODEL_LABEL[r.model]} → ${m.judge}(으)로 확정`}
          </span>
        </div>
        <div className="rs-dt-mright">
          <p>{m.text}</p>
          <div className="rs-dt-row">
            <span className="mono">{m.text.length} / 200자</span>
            <button type="button" className="rs-dt-link" onClick={startEdit}>
              메모 수정
            </button>
          </div>
        </div>
      </>
    )
  } else if (autoOk) {
    memoBody = (
      <>
        <div className="rs-dt-mleft">
          <b className="ok">
            <i className="dot" />
            정상 · 자동 확정
          </b>
          <span className="mono">시스템 자동 기록</span>
        </div>
        <div className="rs-dt-mright">
          <p>AI가 정상으로 판정해 이력에 자동 저장했습니다.</p>
        </div>
      </>
    )
  } else {
    memoBody = (
      <>
        <div className="rs-dt-mleft">
          <b className="muted">판정 전</b>
          <span className="mono">
            {r.date} {r.time}
          </span>
          <span>사람 판정 대기</span>
        </div>
        <div className="rs-dt-mright">
          <p className="muted">남긴 메모 없음</p>
          <div className="rs-dt-row">
            <span className="mono">0 / 200자</span>
            <button type="button" className="rs-dt-link" onClick={startEdit}>
              메모 남기기
            </button>
          </div>
        </div>
      </>
    )
  }

  return (
    <div
      className="rs-ov rs-dt-ov"
      role="dialog"
      aria-modal="true"
      aria-label="상세 분석 결과"
      onClick={p.onClose}
      onKeyDown={(e) => e.key === 'Escape' && p.onClose()}
    >
      <div className="rs-dt" onClick={(e) => e.stopPropagation()}>
        <div className="rs-dt-head">
          <div>
            <b>상세 분석 결과</b>
            <span className="mono id">{r.code}</span>
            <span className="sub">
              {r.where} · {r.date} {r.time}
            </span>
          </div>
          <button
            type="button"
            className="rs-dt-x"
            onClick={p.onClose}
            aria-label="닫기"
          >
            ×
          </button>
        </div>

        <div className={'rs-dt-hero ' + bead.model}>
          <div className="name">
            <i className="dot" />
            {MODEL_LABEL[bead.model]}
          </div>
          <div className="top">
            <small>주요 감지 결함</small>
            <span>
              {top3.map(([n, v], i) => (
                <Fragment key={n}>
                  {i > 0 && ' · '}
                  {n} {v}%
                </Fragment>
              ))}
            </span>
          </div>
          {heroNote}
        </div>

        <div className="rs-dt-cols">
          <div className="rs-dt-panel">
            {/* 11-05: 이미지 단일 채널로 확정 — 오디오·센서 탭 삭제 */}
            <div className="rs-dt-ph">분석 이미지</div>
            <div className="rs-dt-tabbody">
              {bead.image ? (
                <div className="rs-dt-img">
                  <img src={bead.image} alt={`${r.code} 용접부`} />
                  <button
                    type="button"
                    className="rs-dt-zoom"
                    onClick={p.onZoom}
                    aria-label="이미지 확대"
                  >
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                    >
                      <circle cx="11" cy="11" r="7" />
                      <path d="M21 21l-5-5M11 8v6M8 11h6" />
                    </svg>
                  </button>
                </div>
              ) : (
                <div className="rs-dt-img none">이미지 없음</div>
              )}
            </div>
          </div>

          <div className="rs-dt-rag">
            <div className="rs-dt-rh">
              <b>유사 사례 Top 3</b>
              <span>— 유사도 순</span>
              <em>과거 기록 · 참고용</em>
            </div>
            <div className="rs-dt-rsub">
              {similar && similar.defect_names.length > 0 ? (
                <>
                  <strong>
                    <WordList words={similar.defect_names} sep=" · " empty="" />
                  </strong>
                  와 비슷했던 과거 건에서 실제로 한 조치 — 가까운 순{' '}
                  <strong>{similarCases.length}건</strong>
                  <br />
                  추천 조치 후보 ·{' '}
                  <strong>{similar.recommendation ?? '없음'}</strong>{' '}
                  <span>(검색 결과 그대로 · LLM 아님)</span>
                </>
              ) : simState === 'loading' ? (
                '과거 사례를 찾는 중…'
              ) : simState === 'error' ? (
                '유사 사례를 불러오지 못했습니다.'
              ) : (
                '저장된 AI 판정에서 유사 사례 검색 대상 결함을 찾지 못했습니다.'
              )}
            </div>
            <div className="rs-dt-past">
              {similarCases.map((c, i) => (
                <div key={c.key} className="rs-dt-case">
                  <span className="mono no">0{i + 1}</span>
                  <div className="main">
                    <div className="head">{c.head}</div>
                    {c.caseId && (
                      <div className="prow">
                        <span>사례 ID</span>
                        <span className="mono">{c.caseId}</span>
                      </div>
                    )}
                    <div className="prow">
                      <span>{c.kind === 'knowhow' ? '작성' : '발생 일시'}</span>
                      <span className="mono">{c.when}</span>
                    </div>
                    {c.result && (
                      <div className="prow">
                        <span>결과</span>
                        <span className={c.effective ? 'res' : undefined}>
                          {c.result}
                        </span>
                      </div>
                    )}
                  </div>
                  <div className="side">
                    {c.similarity !== null && (
                      <span className="chip">유사도 {c.similarity}%</span>
                    )}
                    {c.kind === 'knowhow' ? (
                      <button
                        type="button"
                        className="chip link"
                        onClick={() => p.onKnow(c.caseId ?? '')}
                      >
                        현장 지식 {c.caseId}
                      </button>
                    ) : (
                      <button
                        type="button"
                        className="chip link"
                        onClick={() => p.onSimilar(key)}
                      >
                        유사 조치 {p.similarCount(key)}건
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {simState === 'ok' && similarCases.length === 0 && (
                <p className="rs-dt-empty">
                  아직 비슷한 과거 사례가 없습니다. 조치와 현장 지식이 쌓이면
                  여기에 나타납니다.
                </p>
              )}
            </div>
          </div>
        </div>

        <div className="rs-dt-low">
          <div className="rs-dt-panel defects">
            <div className="rs-dt-ph">
              주요 감지 결함
              <span>
                표시 기준 충족 {bead.over}종 / 전체 {bead.probs.length}종
              </span>
            </div>
            <div className="rs-dt-bars">
              {p.thresholdNote && (
                <span className="cutnote">{p.thresholdNote}</span>
              )}
              <div className="list">{bead.probs.map(p.bar)}</div>
            </div>
          </div>

          <div className="rs-dt-panel">
            <div className="rs-dt-ph">
              조치 메모
              <span className="mono">시각 자동 기록</span>
            </div>
            <div className={'rs-dt-verdict' + (pickRo ? ' ro' : '')}>
              <span>판정 결과</span>
              <div className="rs-picks">
                {JUDGES.map((j) => (
                  <button
                    key={j}
                    type="button"
                    className={'rs-pick ' + judgeModel(j)}
                    aria-pressed={picked === j}
                    disabled={pickRo}
                    onClick={() => p.setJudge(j)}
                  >
                    {j}
                  </button>
                ))}
              </div>
            </div>
            <div className="rs-dt-memo">{memoBody}</div>
          </div>
        </div>

        <div className="rs-dt-bottom">
          <div className="rs-dt-notice">
            ※ 분석 결과는 참고용이며, 최종 판단 및 조치는 작업자가 수행합니다.
          </div>
          <div className="rs-dt-foot">
            <button type="button" className="rs-dt-ghost" onClick={p.onClose}>
              닫기
            </button>
            {!autoOk &&
              (editing ? (
                <button
                  type="button"
                  className="rs-dt-main"
                  disabled={p.busy}
                  onClick={p.onSave}
                >
                  저장하기
                </button>
              ) : (
                <button
                  type="button"
                  className="rs-dt-main"
                  onClick={startEdit}
                >
                  {r.memo ? '조치 기록 수정' : '조치 기록하기'}
                </button>
              ))}
          </div>
        </div>
      </div>
    </div>
  )
}
