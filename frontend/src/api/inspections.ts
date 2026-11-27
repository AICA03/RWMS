// 분석 결과 화면이 쓰는 백엔드 계약. 응답 모양은 backend/app/schemas 와
// feature/prototype-api 의 api-bridge.ts(InspectionOut·TaskOut·CallOut)를 따른다.
// actions·completed_* 는 PR #10(2026-10-19) 이후 응답에 있으며, 그 전 서버와도 돌도록 선택 필드로 둔다.
import type { Language } from '../settings/settings'
import { ApiError, apiRequest, apiRequestWithHeaders } from './client'

export type DefectOut = {
  defect_code: string
  name: string
  probability: number
  is_over_threshold: boolean
  /** 판정 당시 이 결함에 적용한 기준(0~1). 이전 서버 응답에는 없다. */
  threshold?: number | null
}
export type ActionOut = {
  action_id: number
  inspection_id: number
  content: string
  result_status: string | null
  performed_by: number
  performed_at: string
}
/** 비드 1개의 판정 (API_REQUESTS.md 11절, 2026-10-28). 제품 1건 = 비드 5개 세트 */
export type BeadOut = {
  bead_no: number
  image_url: string | null
  status: 'NORMAL' | 'DEFECT' | 'HOLD'
  image_score: number | null
  defects: DefectOut[]
}
export type InspectionOut = {
  inspection_id: number
  process_id: number
  /** 판정한 샘플 ID — 현장 세트는 `field/<part_no>` */
  sample_id: string
  /** 판정의 좌우 = 공정 code (11-10 백엔드, 14절 R3). 서버가 부품 side 로 정한다 */
  side?: 'RH' | 'LH'
  /** 세트 판정 — 비드 하나라도 DEFECT 면 DEFECT, 아니면 하나라도 HOLD 면 HOLD */
  status: 'NORMAL' | 'DEFECT' | 'HOLD'
  threshold: number | null
  inspected_at: string
  /** 단일 사진 검사일 때 서버가 기록한 0부터 시작하는 사진 순번. */
  image_no?: number | null
  image_missing?: boolean
  image_score: number | null
  image_urls: string[]
  stub_note: string | null
  defects: DefectOut[]
  actions?: ActionOut[]
  /** 비드별 판정. 서버가 아직 안 주면(구 API) 화면은 세트 판정 1건을 비드 1개로 보여 준다 */
  beads?: BeadOut[]
}
export type TaskOut = {
  task_id: number
  inspection_id: number
  process_id: number
  status: string
  acknowledged_by: number | null
  acknowledged_at: string | null
  completed_at: string | null
}
export type CallOut = {
  call_id: number
  requested_by: number | null
  reason?: string | null
  bead_no?: number | null
  defect_code?: string | null
  inspection_id: number | null
  process_id: number
  requested_at: string
  seen_at: string | null
  completed_by?: number | null
  completed_at?: string | null
}
/** 공정 = RH · LH 2행 (11-10 백엔드, 14절 R1). process_id 1 = RH · 2 = LH */
export type ProcessOut = {
  process_id: number
  code: 'RH' | 'LH'
  name: string | null
}
export type UserOut = {
  user_id: number
  login_id: string
  name: string
  role: 'MANAGER' | 'WORKER'
  process_ids: number[]
  /** 계정 언어·허용 언어 (PR #55). 구 서버·모의 서버는 없을 수 있다 */
  language?: string
  allowed_languages?: string[]
}

const PAGE = 200
/** 전체 집계에 쓰는 목록은 서버의 전체 건수까지 200건씩 순서대로 읽는다. */
export async function listInspections(signal: AbortSignal) {
  const rows: InspectionOut[] = []
  for (let offset = 0; ; offset += PAGE) {
    const { data: page, headers } = await apiRequestWithHeaders<
      InspectionOut[]
    >(`/api/inspections?limit=${PAGE}&offset=${offset}`, { signal })
    rows.push(...page)
    const total = headers.get('X-Total-Count')
    if (page.length < PAGE || (total !== null && rows.length >= Number(total)))
      break
  }
  return rows
}
/** TASK·호출이 가리키는 판정을 한 건씩 동시에 요청하지 않는다. */
export async function getInspections(ids: number[], signal?: AbortSignal) {
  const unique = [...new Set(ids)]
  const rows: InspectionOut[] = []
  for (let offset = 0; offset < unique.length; offset += PAGE) {
    const batch = unique.slice(offset, offset + PAGE)
    rows.push(
      ...(await apiRequest<InspectionOut[]>(
        `/api/inspections?ids=${batch.join(',')}&limit=${PAGE}`,
        { signal },
      )),
    )
  }
  return rows
}
/** 이력 화면 서버 검색 (11-06, 백엔드 A2). 값 뜻은 backend/README 「11-06 추가」 표 */
export type InspectionQuery = {
  date_from?: string
  date_to?: string
  /** 좌우 필터 — 1 = RH · 2 = LH (11-10, 14절 R7. line_code 는 없어졌다) */
  process_id?: number
  status?: 'NORMAL' | 'DEFECT' | 'HOLD'
  final_judge?: 'NORMAL' | 'DEFECT' | 'HOLD' | 'NONE'
  action_status?: 'wait' | 'auto' | 'more' | 'done'
  defect_code?: string
  /** 작업 ID 부분 일치 — 서버는 숫자만 본다 */
  code?: string
  limit?: number
  offset?: number
}
export async function searchInspections(
  q: InspectionQuery,
  signal: AbortSignal,
) {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(q))
    if (v !== undefined && v !== '') sp.set(k, String(v))
  const { data, headers } = await apiRequestWithHeaders<InspectionOut[]>(
    '/api/inspections?' + sp,
    { signal },
  )
  return {
    rows: data,
    total: Number(headers.get('X-Total-Count') ?? data.length),
  }
}
export const listNewInspections = (sinceId: number, signal: AbortSignal) =>
  apiRequest<InspectionOut[]>(`/api/inspections?since_id=${sinceId}`, {
    signal,
  })
export const getInspection = (id: number, signal?: AbortSignal) =>
  apiRequest<InspectionOut>(`/api/inspections/${id}`, { signal })
// ── 유사 사례 (backend RAG 3종 ①, 11-03 · 프론트 연결 11-06) ──
export type SimilarKnowhowOut = {
  knowhow_id: number
  title: string | null
  content: string
  caution: string | null
  defect_codes: string[]
  author_name: string
  created_at: string
  /** 코사인 유사도 0~1. 임베딩 모델이 없으면 null (결함 코드 필터만) */
  similarity: number | null
}
export type SimilarActionOut = {
  action_id: number
  inspection_id: number
  content: string
  content_language: string | null
  result_status: string | null
  /** 재검사 결과가 정상·부분 개선 */
  effective: boolean
  performed_by: number
  performed_at: string
  defect_codes: string[]
}
export type SimilarOut = {
  inspection_id: number
  defect_codes: string[]
  defect_names: string[]
  knowhow: SimilarKnowhowOut[]
  actions: SimilarActionOut[]
  /** 가장 가까운 현장 지식의 실제 조치, 없으면 효과 있던 최근 조치. LLM 아님 */
  recommendation: string | null
}
/** 상세 보기 「유사 사례 Top 3」. 정상 판정은 세 목록이 비어 온다 */
export const getSimilar = (id: number, limit: number, signal?: AbortSignal) =>
  apiRequest<SimilarOut>(`/api/inspections/${id}/similar?limit=${limit}`, {
    signal,
  }).then((result) => ({
    ...result,
    defect_names: result.defect_names.filter(
      (_, i) => result.defect_codes[i] !== 'C10',
    ),
    defect_codes: result.defect_codes.filter((code) => code !== 'C10'),
  }))
export const listProcesses = (signal: AbortSignal) =>
  apiRequest<ProcessOut[]>('/api/processes', { signal })
export const listUsers = (signal: AbortSignal) =>
  apiRequest<UserOut[]>('/api/users', { signal })
export const listTasks = (signal?: AbortSignal) =>
  apiRequest<TaskOut[]>('/api/tasks', { signal })
export const listCalls = (signal?: AbortSignal) =>
  apiRequest<CallOut[]>('/api/calls', { signal })

/** 조치 기록 저장(FR-06). 판정은 content 머리에, 재검사 결과는 result_status 에 담는다 (api-bridge 와 같은 규칙). */
export function saveAction(
  inspectionId: number,
  judge: string,
  text: string,
  reason: string,
) {
  const resultStatus =
    judge === '정상' ? 'NORMAL' : judge === '추가 검사 필요' ? 'SAME' : null
  const body: { content: string; result_status?: string } = {
    content:
      `[판정:${judge}] ${text.trim() || '(메모 없음)'}` +
      (reason ? `\n[변경 사유] ${reason}` : ''),
  }
  if (resultStatus) body.result_status = resultStatus
  return apiRequest<ActionOut>(`/api/inspections/${inspectionId}/actions`, {
    method: 'POST',
    showServerError: true,
    timeoutMs: 40_000,
    body: JSON.stringify(body),
  })
}
export const acknowledgeTask = (taskId: number) =>
  apiRequest<TaskOut>(`/api/tasks/${taskId}/acknowledge`, { method: 'PATCH' })
export const createCall = (processId: number, inspectionId: number) =>
  apiRequest<CallOut>('/api/calls', {
    method: 'POST',
    body: JSON.stringify({
      process_id: processId,
      inspection_id: inspectionId,
    }),
  })
export const markCallSeen = (callId: number) =>
  apiRequest<CallOut>(`/api/calls/${callId}/seen`, { method: 'PATCH' })
export const markCallCompleted = (callId: number) =>
  apiRequest<CallOut>(`/api/calls/${callId}/complete`, { method: 'PATCH' })

// ── 통계 (backend/app/schemas/stats.py) ──
export type StatsOut = {
  date_from: string
  date_to: string
  total: number
  normal: number
  defect: number
  hold: number
  pending_tasks: number
  defects: { defect_code: string; name: string; count: number }[]
  daily: { date: string; normal: number; defect: number; hold: number }[]
}
export type StatsFilter = {
  process_id?: number
  user_id?: number
}
/** 기간 통계. 사람 최종 판정(basis=final) 기준, 공정(RH·LH)·작업자(담당 공정)로 좁힐 수 있다. */
export const getStats = (
  from: string,
  to: string,
  signal: AbortSignal,
  filter: StatsFilter = {},
) => {
  const q = new URLSearchParams({
    date_from: from,
    date_to: to,
    basis: 'final',
  })
  for (const [k, v] of Object.entries(filter))
    if (v !== undefined) q.set(k, String(v))
  return apiRequest<StatsOut>('/api/stats?' + q, { signal })
}

// ── 근무자 관리 (backend/app/api/users.py, 관리자만) ──
export type UserCreate = {
  login_id: string
  name: string
  password: string
  process_ids: number[]
}
export const createUser = (input: UserCreate) =>
  apiRequest<UserOut>('/api/users', {
    method: 'POST',
    body: JSON.stringify(input),
  })
export const updateUserProcesses = (userId: number, processIds: number[]) =>
  apiRequest<UserOut>(`/api/users/${userId}`, {
    method: 'PATCH',
    body: JSON.stringify({ process_ids: processIds }),
  })
/** 관리자가 작업자의 허용·기본 언어를 저장 (PATCH /api/users/{id}, 10절). language 는 allowed_languages 안이어야 422 가 안 난다 */
export const updateUserLanguage = (
  userId: number,
  input: { language: Language; allowed_languages: Language[] },
) =>
  apiRequest<UserOut>(`/api/users/${userId}`, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })

// ── 현장 지식 (backend/app/api/knowhow.py, FR-09) ──
export type KnowhowOut = {
  knowhow_id: number
  author_id: number
  /** 요청 중인 필드 — 있으면 작성자 이름으로 쓴다 */
  author_name?: string
  title: string | null
  content: string
  conditions: Record<string, string> | null
  defect_codes: string[] | null
  created_at: string
  /** 요청 중인 필드 — 작성 언어. 없으면 한국어로 본다 */
  source_lang?: Language
  /** 요청 중인 필드 — 언어별 번역(공지와 같은 방식). 없는 칸은 원문을 보여 준다 */
  translations?: Partial<Record<Language, KnowhowText>> | null
  /** 11-06 · 직접 올린 현장 사진(최대 5장, 올린 순). `conditions.photos`(data URL) 대신 쓴다 */
  photos?: KnowhowPhotoOut[]
}
export type KnowhowPhotoOut = { photo_id: number; url: string }
/** 번역되는 글 칸. situation·judgment·caution·other 는 conditions 안의 같은 키 */
export type KnowhowText = {
  title?: string
  content?: string
  situation?: string
  judgment?: string
  caution?: string
  other?: string
}
export type KnowhowCreate = {
  title: string
  content: string
  conditions: Record<string, string>
  defect_codes: string[]
  /** 본인 또는 관리자. 생략하면 등록은 본인, 수정은 기존 작성자를 유지한다. */
  author_id?: number
}
export const listKnowhow = (signal: AbortSignal) =>
  apiRequest<KnowhowOut[]>('/api/knowhow', { signal })
export const createKnowhow = (input: KnowhowCreate) =>
  apiRequest<KnowhowOut>('/api/knowhow', {
    method: 'POST',
    timeoutMs: 40_000,
    body: JSON.stringify(input),
  })

// ── 보고서 (backend/app/api/reports.py, 관리자만) ──
export type ReportOut = {
  report_id: number
  report_type:
    'QUALITY' | 'PERFORMANCE' | 'CHANGE' | 'NONCONFORMANCE' | 'NOTICE'
  period_from: string | null
  period_to: string | null
  draft_content: string
  final_content: string | null
  citations: Record<string, unknown>[] | null
  confirmed_by: number | null
  confirmed_at: string | null
  created_at: string
}
export const listReports = (signal: AbortSignal) =>
  apiRequest<ReportOut[]>('/api/reports', { signal })
export const getReport = (id: number) =>
  apiRequest<ReportOut>(`/api/reports/${id}`)
/** 품질 보고서 초안 — 서버(report_agent)가 집계와 초안 글을 만든다 */
export const createQualityReport = (from: string, to: string) =>
  apiRequest<ReportOut>('/api/reports/quality', {
    method: 'POST',
    timeoutMs: 130_000,
    body: JSON.stringify({ period_from: from, period_to: to }),
  })
export const confirmReport = (id: number, finalContent: string) =>
  apiRequest<ReportOut>(`/api/reports/${id}/confirm`, {
    method: 'PATCH',
    body: JSON.stringify({ final_content: finalContent }),
  })

// ── 백엔드에 요청한 API (frontend/API_REQUESTS.md). 서버가 아직 없으면 404/405 → isUnsupported 로 안내만 띄운다 ──
export const isUnsupported = (e: unknown) =>
  e instanceof ApiError && (e.status === 404 || e.status === 405)
/** STT 서버는 있지만 음성 인식 키가 없을 때(503) — 화면은 브라우저 내장 인식으로 넘어간다 */
export const isSttUnavailable = (e: unknown) =>
  isUnsupported(e) || (e instanceof ApiError && e.status === 503)
export const UNSUPPORTED_MESSAGE =
  '서버에 아직 없는 기능입니다. 백엔드 API 요청 문서(frontend/API_REQUESTS.md)를 참고하세요.'
export const updateKnowhow = (id: number, input: KnowhowCreate) =>
  apiRequest<KnowhowOut>(`/api/knowhow/${id}`, {
    method: 'PATCH',
    timeoutMs: 40_000,
    body: JSON.stringify(input),
  })
export const deleteKnowhow = (id: number) =>
  apiRequest<void>(`/api/knowhow/${id}`, { method: 'DELETE' })
/** 현장 지식 사진 1장 올리기 (11-06, 백엔드 A3). jpg·png · 5MB · 글당 5장. 409 다 참 / 413 크기 / 415 형식 */
export const uploadKnowhowPhoto = (id: number, blob: Blob, name: string) => {
  const body = new FormData()
  body.append('file', blob, name)
  return apiRequest<KnowhowPhotoOut>(`/api/knowhow/${id}/photos`, {
    method: 'POST',
    body,
  })
}
export const deleteKnowhowPhoto = (id: number, photoId: number) =>
  apiRequest<void>(`/api/knowhow/${id}/photos/${photoId}`, {
    method: 'DELETE',
  })
/** 모든 사용자가 읽는 이름 목록(요청 중). 없으면 관리자만 /api/users 를 쓴다 */
export const listUserNames = (signal: AbortSignal) =>
  apiRequest<
    {
      user_id: number
      login_id: string
      name: string
      role?: UserOut['role']
    }[]
  >('/api/users/names', { signal })

/** 내 계정 설정 저장(요청 중 · frontend/API_REQUESTS.md 7절). 지금은 언어만. 서버에 없으면 404/405 */
// ── 전체 공지 (요청 중 · frontend/API_REQUESTS.md 8절). 관리자가 쓰고 작업자 이전 근무 요약 팝업 맨 위에 보인다.
// 게시 기간(ends_at)이 지나거나 관리자가 내리면(closed_at) 게시가 끝나고, 지난 공지는 목록에 남는다. 게시 중인 공지는 하나만.
export type NoticeOut = {
  notice_id: number
  content: string
  created_by: number
  created_by_name?: string
  created_at: string
  /** 게시 종료 예정(ISO). null 이면 무기한 */
  ends_at: string | null
  /** 관리자가 직접 내린 시각. null 이면 안 내림 */
  closed_at: string | null
  /** 서버가 외부 번역 API 로 만든 번역(작업자 언어별). 실패하면 빈 값 (API_REQUESTS.md 8절, 10-26) */
  translations?: Partial<Record<Language, string>> | null
}
/** 게시 중인 공지. 없으면 null (서버가 204). 로그인한 누구나 */
export const getCurrentNotice = (signal?: AbortSignal) =>
  apiRequest<NoticeOut | undefined>('/api/notices/current', { signal }).then(
    (n) => n ?? null,
  )
/** 지난 공지 포함 목록, 최신순. 로그인한 누구나 */
export const listNotices = (signal?: AbortSignal) =>
  apiRequest<NoticeOut[]>('/api/notices', { signal })
/** 관리자. 새 공지를 올리면 게시 중이던 공지는 내려간다 */
export const createNotice = (input: {
  content: string
  ends_at: string | null
}) =>
  apiRequest<NoticeOut>('/api/notices', {
    method: 'POST',
    timeoutMs: 40_000,
    body: JSON.stringify(input),
  })
/** 관리자. 게시 중인 공지를 지금 내린다 */
export const closeNotice = (id: number) =>
  apiRequest<NoticeOut>(`/api/notices/${id}/close`, { method: 'PATCH' })

export const updateMe = (input: { language: Language }) =>
  apiRequest<unknown>('/api/users/me', {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
/** 로그인한 본인 비밀번호 변경. 현재 비밀번호가 틀리면 400 */
export const changePassword = (input: {
  current_password: string
  new_password: string
}) =>
  apiRequest<void>('/api/users/me/password', {
    method: 'POST',
    body: JSON.stringify(input),
  })

// ── 시연 조작(상단 바 「시연 · 새 결과 도착」). 단건 도착은 POST /api/inspections, 연속은 /api/stream/* (FR-05)
export type StreamStatusOut = {
  running: boolean
  interval_sec: number
  limit: number | null
  judged: number
  last_inspection_id: number | null
  started_at: string | null
  stopped_at: string | null
  error: string | null
}
export const getStreamStatus = (signal?: AbortSignal) =>
  apiRequest<StreamStatusOut>('/api/stream/status', { signal })
export const startStream = (body: {
  interval_sec: number
  limit: number
  process_ids?: number[]
}) =>
  apiRequest<StreamStatusOut>('/api/stream/start', {
    method: 'POST',
    body: JSON.stringify(body),
  })
export const stopStream = () =>
  apiRequest<StreamStatusOut>('/api/stream/stop', { method: 'POST' })
/** 단건 판정 생성(시연). 서버가 모델을 돌려 판정을 만들고, 결함·보류면 TASK 도 만든다 */
export const createInspection = (body: {
  sample_id: string
  process_id: number
}) =>
  apiRequest<InspectionOut>('/api/inspections', {
    method: 'POST',
    body: JSON.stringify(body),
  })

export type ReportKind =
  'quality' | 'performance' | 'change' | 'nonconformance' | 'notice'
export type ReportRequest = {
  period_from?: string
  period_to?: string
  process_id?: number
  inspection_ids?: number[]
  params?: Record<string, string | number>
}
export const createReport = (kind: ReportKind, body: ReportRequest) =>
  apiRequest<ReportOut>(`/api/reports/${kind}`, {
    method: 'POST',
    timeoutMs: 130_000,
    body: JSON.stringify(body),
  })
export const saveReportDraft = (id: number, draftContent: string) =>
  apiRequest<ReportOut>(`/api/reports/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({ draft_content: draftContent }),
  })
// 초안 삭제 (백엔드 요청 중, BACKEND_SHARE_2026-10-22.md). 확정본은 서버가 거절한다
export const deleteReport = (id: number) =>
  apiRequest<void>(`/api/reports/${id}`, { method: 'DELETE' })

export type ShiftOut = {
  shift_id: number
  user_id: number
  date: string
  start: string
  end: string
  overnight: boolean
  task: string
  created_at: string
}
export const listShifts = (from: string, to: string, signal: AbortSignal) =>
  apiRequest<ShiftOut[]>(
    '/api/shifts?' + new URLSearchParams({ date_from: from, date_to: to }),
    { signal },
  )
export const createShift = (input: Omit<ShiftOut, 'shift_id' | 'created_at'>) =>
  apiRequest<ShiftOut>('/api/shifts', {
    method: 'POST',
    body: JSON.stringify(input),
  })
export const deleteShift = (id: number) =>
  apiRequest<void>(`/api/shifts/${id}`, { method: 'DELETE' })

// ── 음성 → 글 (STT). 백엔드 담당이 공유한 stt_mvp(POST /stt/transcribe, OpenAI gpt-4o-mini-transcribe)를 쓴다.
// 팀 규칙대로 /api 아래에 두는 것을 요청했다(frontend/API_REQUESTS.md 6절) — Vite 프록시가 /api 만 넘기기 때문.
// 응답 {text, model}. 키가 없으면 503, 오디오가 아니면 415, 5MB 초과 413, OpenAI 실패 502.
export type TranscriptOut = {
  text: string
  model?: string
  confidence?: number
}

export const STT_PATH = '/api/stt/transcribe'
export async function transcribeAudio(blob: Blob) {
  const form = new FormData()
  form.append(
    'audio',
    blob,
    'memo.' + (blob.type.includes('wav') ? 'wav' : 'webm'),
  )
  return apiRequest<TranscriptOut>(STT_PATH, {
    method: 'POST',
    body: form,
    timeoutMs: 40_000,
  })
}
