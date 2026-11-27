// 분석 결과 화면의 표시용 변환. API 응답을 화면 단위 레코드로 바꾸고 판정·조치 문구를 만든다.
import { asSide, sideOfProcess, type Side } from './side'
import {
  DEFECT_THRESHOLD_CODES,
  DEFECT_THRESHOLD_NAMES,
  isDefectThresholdCode,
  meetsDefectThreshold,
  type DefectThresholds,
} from '../api/defectThresholdValues'
import type {
  ActionOut,
  BeadOut,
  CallOut,
  DefectOut,
  InspectionOut,
  ProcessOut,
  TaskOut,
} from '../api/inspections'

export type Model = 'ok' | 'ng' | 'hold'
export type Judge = '정상' | '결함' | '추가 검사 필요'
export const JUDGES: Judge[] = ['정상', '결함', '추가 검사 필요']

// 원본 HTML(reference-v43.html)의 DEFECTS 순서와 DCODE 대응
const CODE2KO: Record<string, string> = {
  ...DEFECT_THRESHOLD_NAMES,
  C02: '스패터',
  C03: '언더컷',
  C04: '오버랩',
  C06: '과용입',
  C07: '융합 불량',
  C10: '작업 누락',
  C11: '편용접',
}
export const callRequester = (
  call: Pick<CallOut, 'requested_by'>,
  users: Record<number, string>,
) =>
  call.requested_by === null
    ? '자동 호출'
    : users[call.requested_by] || `#${call.requested_by}`

export const callDefect = (call: CallOut) =>
  call.defect_code ? (CODE2KO[call.defect_code] ?? call.defect_code) : null

/** 같은 작업에 호출이 여러 개면 미완료 호출, 같은 상태면 최근 호출을 대표로 쓴다. */
export function callsByInspection(calls: CallOut[]) {
  const indexed: Record<number, CallOut> = {}
  for (const call of calls) {
    if (call.inspection_id === null) continue
    const prior = indexed[call.inspection_id]
    if (
      !prior ||
      (prior.completed_at && !call.completed_at) ||
      (!!prior.completed_at === !!call.completed_at &&
        call.call_id > prior.call_id)
    ) {
      indexed[call.inspection_id] = call
    }
  }
  return indexed
}
/** 결함 이름 → 코드 (이력 서버 검색 `defect_code` 용, 11-06) */
export const KO2CODE: Record<string, string> = Object.fromEntries(
  Object.entries(CODE2KO).map(([c, n]) => [n, c]),
)
/** 통계와 이력 필터에 사용하는 네 가지 결함 */
export const DEFECT_ORDER = ['기공', '과볼록', '용락', '크레이터 균열']
const STATUS_MODEL: Record<InspectionOut['status'], Model> = {
  NORMAL: 'ok',
  DEFECT: 'ng',
  HOLD: 'hold',
}
export const MODEL_LABEL: Record<Model, string> = {
  ok: '정상',
  ng: '결함',
  hold: '판단 보류',
}
/** 작업자 판정 → 상태 */
export const judgeModel = (judge: string): Model =>
  judge === '정상' ? 'ok' : judge === '결함' ? 'ng' : 'hold'

export type Memo = {
  judge: string
  text: string
  reason: string
  by: string
  at: string
}
/** 원점수에서 기준 충족 여부를 결정한 다음 화면에서 쓰는 백분율로 변환한다. */
export type DefectProbability = [
  name: string,
  percent: number,
  thresholdPercent: number,
  over: boolean,
]
/** 비드 1개의 표시용 레코드 */
export type Bead = {
  no: number
  image: string | null
  model: Model
  score: number
  probs: DefectProbability[]
  over: number
}
export type Record_ = {
  id: number
  code: string
  /** 서버 sample_id (field/<part_no>). RH/LH 통계용 */
  sampleId: string
  processId: number
  line: string
  proc: string
  /** 공정 RH/LH (11-09, 부품표 우선 · side.ts) */
  side: Side
  where: string
  date: string
  time: string
  model: Model
  st: Model
  score: number
  probs: DefectProbability[]
  over: number
  image: string | null
  /** 비드 5개 세트. 구 API 면 세트 판정 하나를 비드 1개로 */
  beads: Bead[]
  memo: Memo | null
  actions: ActionOut[]
  task: TaskOut | null
  call: CallOut | null
}

const pad = (n: number) => (n < 10 ? '0' : '') + n
/** ISO 시각 → ['2026-09-28', '15:09'] (KST) */
export function kst(iso: string): [string, string] {
  const t = new Date(new Date(iso).getTime() + 9 * 3600 * 1000)
  return [
    `${t.getUTCFullYear()}-${pad(t.getUTCMonth() + 1)}-${pad(t.getUTCDate())}`,
    `${pad(t.getUTCHours())}:${pad(t.getUTCMinutes())}`,
  ]
}
export const stampNow = () =>
  new Date().toLocaleString('sv-SE', { timeZone: 'Asia/Seoul' }).slice(0, 16)
export const md = (date: string) => `${+date.slice(5, 7)}/${+date.slice(8, 10)}`

/** 조치 내용 '[판정:결함] 메모\n[변경 사유] …' 를 판정·메모·사유로 나눈다 */
export function parseContent(content: string) {
  const m = /^\[판정:([^\]]+)\]\s*/.exec(content || '')
  let rest = m ? content.slice(m[0].length) : content
  let reason = ''
  const r = /\n\[변경 사유\]\s*([\s\S]*)$/.exec(rest)
  if (r) {
    reason = r[1].trim()
    rest = rest.slice(0, r.index)
  }
  return { judge: m ? m[1] : null, text: rest.trim(), reason }
}

export type Lookup = {
  processes: Record<number, ProcessOut>
  users: Record<number, string>
  tasks: Record<number, TaskOut>
  calls: Record<number, CallOut>
}
function appliedThreshold(defect?: DefectOut): number | null {
  const value = defect?.threshold
  return typeof value === 'number' && value >= 0 && value <= 1 ? value : null
}

/** 판정 당시 기준이 있으면 반올림된 응답 점수로 서버 판정을 다시 계산하지 않는다. */
function probsOf(
  defects: DefectOut[] | undefined,
  recordedThreshold: number,
  thresholds: DefectThresholds | null,
): DefectProbability[] {
  const byCode = new Map((defects ?? []).map((d) => [d.defect_code, d]))
  const rows = DEFECT_THRESHOLD_CODES.map((code) => {
    const defect = byCode.get(code)
    const applied = appliedThreshold(defect)
    const threshold = applied ?? thresholds?.[code] ?? recordedThreshold
    const probability = defect?.probability ?? 0
    const over =
      !!defect &&
      (thresholds && applied === null
        ? meetsDefectThreshold(probability, threshold)
        : (defect.is_over_threshold ??
          meetsDefectThreshold(probability, threshold)))
    return { name: CODE2KO[code], probability, threshold, over }
  })
  for (const d of byCode.values()) {
    // 편용접 등은 서버가 검출한 경우만 보인다. 오버랩과 제외 코드는 판정 대상에서 빠진다.
    if (
      isDefectThresholdCode(d.defect_code) ||
      d.defect_code === 'C04' ||
      d.defect_code === 'C10' ||
      !d.is_over_threshold
    )
      continue
    rows.push({
      name: CODE2KO[d.defect_code] || d.name,
      probability: d.probability,
      threshold: appliedThreshold(d) ?? recordedThreshold,
      over: true,
    })
  }
  return rows
    .sort(
      (a, b) =>
        Number(b.over) - Number(a.over) || b.probability - a.probability,
    )
    .map(({ name, probability, threshold, over }) => [
      name,
      Number((probability * 100).toFixed(2)),
      Number((threshold * 100).toPrecision(15)),
      over,
    ])
}
function toBead(
  b: BeadOut,
  recordedThreshold: number,
  thresholds: DefectThresholds | null,
): Bead {
  const probs = probsOf(b.defects, recordedThreshold, thresholds)
  return {
    no: b.bead_no,
    image: b.image_url,
    model: STATUS_MODEL[b.status] || 'hold',
    score: b.image_score ?? 0,
    probs,
    over: probs.filter(([, , , over]) => over).length,
  }
}
export function toRecord(
  x: InspectionOut,
  look: Lookup,
  thresholds: DefectThresholds | null = null,
): Record_ {
  const pr = look.processes[x.process_id]
  // 11-11: 좌우는 서버가 준다(판정의 side, 없으면 공정 code). line·proc 은 옛 「라인·공정 번호」 자리라 같은 값으로 채운다
  const side: Side = asSide(x.side) ?? (pr ? sideOfProcess(pr) : 'RH')
  const line = side
  const proc = side
  const [date, time] = kst(x.inspected_at)
  const recordedThreshold = x.threshold ?? 0.8
  const probs = probsOf(x.defects, recordedThreshold, thresholds)
  const beads: Bead[] = x.beads?.length
    ? x.beads.map((b) => toBead(b, recordedThreshold, thresholds))
    : [
        toBead(
          {
            bead_no: 1,
            image_url: x.image_urls?.[0] || null,
            status: x.status,
            image_score: x.image_score,
            defects: x.defects,
          },
          recordedThreshold,
          thresholds,
        ),
      ]
  const actions = x.actions || []
  const last = actions.length ? actions[actions.length - 1] : null
  let memo: Memo | null = null
  if (last) {
    const c = parseContent(last.content)
    memo = {
      judge: c.judge || (last.result_status === 'NORMAL' ? '정상' : '결함'),
      text: c.text || '(메모 없음)',
      reason: c.reason,
      by: look.users[last.performed_by] || `#${last.performed_by}`,
      at: kst(last.performed_at).join(' '),
    }
  }
  const model = STATUS_MODEL[x.status] || 'hold'
  return {
    id: x.inspection_id,
    code: `W-${x.inspection_id}`,
    sampleId: x.sample_id,
    processId: x.process_id,
    line,
    proc,
    side,
    where: side,
    date,
    time,
    model,
    st: memo ? judgeModel(memo.judge) : model,
    score: x.image_score ?? 0,
    probs,
    over: probs.filter(([, , , over]) => over).length,
    image: x.image_urls?.[0] || beads[0].image,
    beads,
    memo,
    actions,
    task: look.tasks[x.inspection_id] || null,
    call: look.calls[x.inspection_id] || null,
  }
}

/** 최근 판정·이력에서 쓰는 처리 상태 문구 */
export function actOf(r: Record_) {
  if (!r.memo) return r.model === 'ok' ? '자동 완료' : '판정 대기'
  // 11-12: 판정만 하고 조치 메모를 비운 결함·추가 검사는 아직 조치 전이다. 정상 판정은 조치할 것이 없어 완료
  if (r.memo.judge !== '정상' && r.memo.text === '(메모 없음)')
    return '조치 대기'
  if (r.memo.judge === '추가 검사 필요') return '추가 검사'
  return '조치 완료'
}
export const callPending = (c: CallOut | null) => !!c && !c.completed_at
/** 처리 대기 큐: 작업자는 조치 없는 결함·보류, 관리자는 미완료 호출 (원본 queue() 와 같다) */
export function queueOf(records: Record_[], manager: boolean) {
  return records
    .filter((r) =>
      manager ? callPending(r.call) : r.model !== 'ok' && !r.memo,
    )
    .sort((a, b) => a.id - b.id)
}
