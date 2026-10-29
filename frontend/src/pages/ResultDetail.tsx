// 상세 분석 결과 모달 — 10/1 이관본(v82 v4-3) ovDetail 구성 그대로.
// 폼 상태(판정·메모·사유)와 저장은 ResultPage 것을 그대로 받아 쓴다.
import { Fragment, useState, type ReactNode } from 'react'
import { VoiceInput } from '../components/VoiceInput'
import {
  JUDGES,
  judgeModel,
  MODEL_LABEL,
  stampNow,
  type Judge,
  type Bead,
  type Record_,
} from './result-model'

type Props = {
  r: Record_
  /** 오른쪽 패널에서 고른 비드 — 판정·사진·결함 수는 이 비드 기준 */
  bead: Bead
  top3: [string, number][]
  rest: [string, number][]
  bar: (p: [string, number]) => ReactNode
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

// 유사 사례 — v4-3 PAST·PAST_REC 그대로 (검색 연결 전 고정 데이터)
const PAST_REC: Record<string, string> = {
  스패터: '토치 각도·CTWD 재조정',
  기공: '모재 표면 유분 제거 · 실드가스 노즐 청소',
  과용입: '루트 갭 재측정 · 지그 재고정',
  언더컷: '토치 각도 보정 · 위빙 폭 축소',
}
const PAST: Record<string, { sim: number; text: string; tags: string[] }[]> = {
  스패터: [
    {
      sim: 94,
      text: '토치 각도·CTWD 재조정 후 재용접 — 이후 같은 라인 재발 없음',
      tags: ['K-001', 'SIMILAR'],
    },
    {
      sim: 91,
      text: '가스 유량 18 → 20L/min 상향 후 재용접 — 뒤 3건 정상',
      tags: ['W-1031', '08-28 · A라인'],
    },
    {
      sim: 87,
      text: '같은 라인 앞 3건 함께 재검사 — 2건에서 동일 결함 확인',
      tags: ['W-0987', '08-14 · A라인'],
    },
  ],
  기공: [
    {
      sim: 93,
      text: '가스 유량 상향 + 모재 표면 유분 제거 후 재용접',
      tags: ['K-002', 'SIMILAR'],
    },
    {
      sim: 88,
      text: '토치 실드가스 노즐 청소 — 이후 5건 정상',
      tags: ['W-1019', '08-21 · A라인'],
    },
  ],
  과용입: [
    {
      sim: 92,
      text: '용접 전류 10A 하향 후 재용접 — 용입 깊이 기준 내 복귀',
      tags: ['K-004', 'SIMILAR'],
    },
    {
      sim: 85,
      text: '용접 속도 상향으로 입열량 조정',
      tags: ['W-1002', '08-11 · B라인'],
    },
  ],
  언더컷: [
    {
      sim: 90,
      text: '토치 각도 보정 + 위빙 폭 축소 후 재용접',
      tags: ['K-005', 'SIMILAR'],
    },
  ],
}

const TABS = ['이미지', '오디오', '센서'] as const

export function ResultDetail(p: Props) {
  const { r, bead, top3, rest, autoOk } = p
  const [tab, setTab] = useState<(typeof TABS)[number]>('이미지')
  const [probs, setProbs] = useState(false)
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
  const pastKey = PAST[key] ? key : '스패터'
  const past = PAST[pastKey]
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
      <span>기준을 넘은 결함 0건</span>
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
            onText={(t) =>
              p.setMemo(
                ((p.memo ? p.memo.trimEnd() + ' ' : '') + t).slice(0, 200),
              )
            }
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
          <p>기준을 넘은 결함 0건. 사람 조치 없이 이력만 저장했습니다.</p>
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
            <div className="rs-dt-ph">분석 이미지 및 채널 결과</div>
            <div className="rs-dt-tabs">
              {TABS.map((t) => (
                <button
                  key={t}
                  type="button"
                  className={tab === t ? 'on' : ''}
                  aria-pressed={tab === t}
                  onClick={() => setTab(t)}
                >
                  {tab === t && '✓ '}
                  {t}
                  {t !== '이미지' && (
                    <small className="rs-dt-badge">준비 중</small>
                  )}
                </button>
              ))}
            </div>
            <div className="rs-dt-tabbody">
              {tab === '이미지' ? (
                bead.image ? (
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
                )
              ) : (
                <div className="rs-dt-img none">
                  <b>
                    {tab === '오디오'
                      ? '오디오 분석'
                      : '센서 분석 · 실시간 그래프'}
                  </b>
                  <span>2차 개발 예정 — 1차는 이미지 단일 채널로 판정</span>
                </div>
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
              <strong>
                {top3.map(([n, v], i) => (
                  <Fragment key={n}>
                    {i > 0 && ' · '}
                    {n} {v}%
                  </Fragment>
                ))}
              </strong>
              와 비슷했던 과거 건에서 실제로 한 조치 — 가까운 순{' '}
              <strong>{past.length}건</strong>
              <br />
              추천 조치 후보 · <strong>{PAST_REC[pastKey]}</strong>{' '}
              <span>(설정값 추천 없음)</span>
            </div>
            <div className="rs-dt-past">
              {past.map((c, i) => {
                const [head, result] = c.text.split(' — ')
                return (
                  <div key={i} className="rs-dt-case">
                    <span className="mono no">0{i + 1}</span>
                    <div className="main">
                      <div className="head">{head}</div>
                      {c.tags.map((t) =>
                        /^W-\d+/.test(t) ? (
                          <div key={t} className="prow">
                            <span>사례 ID</span>
                            <span className="mono">{t}</span>
                          </div>
                        ) : /^\d{2}-\d{2}/.test(t) ? (
                          <div key={t} className="prow">
                            <span>발생 일시</span>
                            <span className="mono">{t}</span>
                          </div>
                        ) : null,
                      )}
                      {result && (
                        <div className="prow">
                          <span>결과</span>
                          <span className="res">{result}</span>
                        </div>
                      )}
                    </div>
                    <div className="side">
                      <span className="chip">유사도 {c.sim}%</span>
                      {c.tags.map((t) =>
                        /^K-/.test(t) ? (
                          <button
                            key={t}
                            type="button"
                            className="chip link"
                            onClick={() => p.onKnow(t)}
                          >
                            현장 지식 {t}
                          </button>
                        ) : t === 'SIMILAR' ? (
                          <button
                            key={t}
                            type="button"
                            className="chip link"
                            onClick={() => p.onSimilar(pastKey)}
                          >
                            유사 조치 {p.similarCount(pastKey)}건
                          </button>
                        ) : null,
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        </div>

        <div className="rs-dt-low">
          <div className="rs-dt-panel defects">
            <div className="rs-dt-ph">
              주요 감지 결함
              <span>
                기준 초과 {bead.over}건 / 전체 {bead.probs.length}종
              </span>
            </div>
            <div className="rs-dt-bars">
              <span className="cutnote">판단 기준 {r.cut}%</span>
              <div className="list">{top3.map(p.bar)}</div>
              <button
                type="button"
                className="rs-dt-more"
                aria-expanded={probs}
                onClick={() => setProbs(!probs)}
              >
                전체 결함 {bead.probs.length}종 보기 {probs ? '▴' : '▾'}
              </button>
              {probs && (
                <div className="rs-dt-rest">
                  <small>결함별 독립 확률 · 표시 기준 {r.cut}%</small>
                  {rest.map(p.bar)}
                </div>
              )}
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

        <div className="rs-dt-notice">
          ※ 분석 결과는 참고용이며, 최종 판단 및 조치는 작업자가 수행합니다.
          <span>
            이상 점수 {r.score.toFixed(2)} · 분석 시간 00:00:06 · 모델 v2.3.1 ·
            표시 기준 {r.cut}%
          </span>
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
              <button type="button" className="rs-dt-main" onClick={startEdit}>
                {r.memo ? '조치 기록 수정' : '조치 기록하기'}
              </button>
            ))}
        </div>
      </div>
    </div>
  )
}
