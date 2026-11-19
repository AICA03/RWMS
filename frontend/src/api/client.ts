export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export class ApiTimeoutError extends ApiError {
  constructor() {
    super(0, '서버 응답 대기 시간이 초과되었습니다.')
    this.name = 'ApiTimeoutError'
  }
}

type ApiRequestOptions = RequestInit & {
  showServerError?: boolean
  timeoutMs?: number
}

const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
const expiredListeners = new Set<() => void>()
export function onSessionExpired(listener: () => void) {
  expiredListeners.add(listener)
  return () => {
    expiredListeners.delete(listener)
  }
}

/** HttpOnly 쿠키는 브라우저가 관리한다. 토큰이나 비밀번호를 저장하지 않는다. */
/** 본문과 응답 헤더를 함께 돌려준다 — 목록 API 의 `X-Total-Count`(전체 건수) 를 읽을 때 (11-06) */
export async function apiRequestWithHeaders<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<{ data: T; headers: Headers }> {
  const { showServerError, timeoutMs = 15_000, ...requestOptions } = options
  const headers = new Headers(options.headers)
  if (options.body && !(options.body instanceof FormData))
    headers.set('Content-Type', 'application/json')
  const timeout = AbortSignal.timeout(timeoutMs)
  const signal = options.signal
    ? AbortSignal.any([options.signal, timeout])
    : timeout
  let response: Response
  try {
    response = await fetch(`${baseUrl}${path}`, {
      ...requestOptions,
      headers,
      signal,
      credentials: 'include',
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    if (timeout.aborted) throw new ApiTimeoutError()
    throw new ApiError(
      0,
      '서버에 연결할 수 없습니다. 연결 상태를 확인하고 다시 시도해 주세요.',
    )
  }
  if (!response.ok) {
    if (response.status === 401 && path !== '/api/auth/login')
      expiredListeners.forEach((listener) => listener())
    const messages: Record<number, string> = {
      401:
        path === '/api/auth/login'
          ? '사번 또는 비밀번호가 맞지 않습니다.'
          : '로그인이 만료되었습니다. 다시 로그인해 주세요.',
      403: '이 작업에 대한 권한이 없습니다.',
      404: '요청한 정보를 찾을 수 없습니다.',
      422: '입력한 내용을 확인해 주세요.',
    }
    let serverMessage: string | undefined
    if (
      showServerError &&
      (response.status === 502 || response.status === 503)
    ) {
      const body = await response.json().catch(() => null)
      if (typeof body?.detail === 'string' && body.detail.trim())
        serverMessage = body.detail
    }
    // 읽기 전용 접속(발표용 링크)의 저장 시도 — 「권한 없음」이 아니라 읽기 전용임을 알린다 (11-19)
    if (response.status === 403) {
      const body = await response.json().catch(() => null)
      if (
        typeof body?.detail === 'string' &&
        body.detail.startsWith('읽기 전용')
      )
        serverMessage = '읽기 전용 접속입니다. 내용을 바꿀 수 없습니다.'
    }
    throw new ApiError(
      response.status,
      serverMessage ??
        messages[response.status] ??
        '요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.',
    )
  }
  if (response.status === 204)
    return { data: undefined as T, headers: response.headers }
  try {
    return { data: (await response.json()) as T, headers: response.headers }
  } catch (error) {
    if (options.signal?.aborted) throw error
    if (timeout.aborted) throw new ApiTimeoutError()
    throw new ApiError(
      response.status,
      '서버 응답을 확인할 수 없습니다. 다시 시도해 주세요.',
    )
  }
}
export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  return (await apiRequestWithHeaders<T>(path, options)).data
}
