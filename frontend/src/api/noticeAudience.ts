import { ApiError, apiRequest } from './client'
import {
  createNotice,
  getCurrentNotice,
  isUnsupported,
  listNotices,
  type NoticeOut,
} from './inspections'

/** null = 전체. RH와 LH를 모두 지정한 경우에도 공정 지정 공지로 유지한다. */
export type NoticeAudience = number[] | null
export type BoardNotice = NoticeOut & { target_process_ids: NoticeAudience }
export type NoticeBoard = { scoped: boolean; notices: BoardNotice[] }
const scopedPath = '/api/notices/scoped'

export function noticeAudienceLabel(ids: NoticeAudience): string {
  if (ids === null) return '전체 공지'
  return [ids.includes(1) && 'RH', ids.includes(2) && 'LH']
    .filter(Boolean)
    .join(' · ')
}

function validTargets(ids: unknown): ids is number[] {
  return (
    Array.isArray(ids) &&
    ids.length > 0 &&
    new Set(ids).size === ids.length &&
    ids.every((id) => id === 1 || id === 2)
  )
}

function checkedRows(rows: BoardNotice[]): BoardNotice[] {
  const invalid = () =>
    new ApiError(502, '공지 대상을 확인할 수 없습니다. 다시 조회해 주세요.')
  if (!Array.isArray(rows)) throw invalid()
  const unique = new Map<number, BoardNotice>()
  for (const n of rows) {
    if (
      !n ||
      !Number.isInteger(n.notice_id) ||
      (n.target_process_ids !== null && !validTargets(n.target_process_ids))
    )
      throw invalid()
    const previous = unique.get(n.notice_id)
    if (!previous) unique.set(n.notice_id, n)
    else if (
      !sameNoticeAudience(previous.target_process_ids, n.target_process_ids)
    )
      throw invalid()
  }
  return [...unique.values()]
}

export const isActiveNotice = (n: NoticeOut) =>
  !n.closed_at && (!n.ends_at || Date.parse(n.ends_at) > Date.now())

export function sameNoticeAudience(a: NoticeAudience, b: NoticeAudience) {
  if (a === null || b === null) return a === b
  return a.length === b.length && a.every((id) => b.includes(id))
}

// 구 응답에는 대상 필드가 없다. 전환 중인 서버가 보내는 명시적 대상은 덮어쓰지 않는다.
const legacyGlobal = (n: NoticeOut): BoardNotice =>
  checkedRows([{ target_process_ids: null, ...n }])[0]

/** 대상 지정 전용 주소가 없는 서버에서만 기존 전체 공지 목록을 사용한다. */
export async function getNoticeBoard(
  signal?: AbortSignal,
): Promise<NoticeBoard> {
  try {
    const rows = await apiRequest<BoardNotice[]>(scopedPath, { signal })
    return { scoped: true, notices: checkedRows(rows) }
  } catch (e) {
    if (!isUnsupported(e)) throw e
    return {
      scoped: false,
      notices: checkedRows((await listNotices(signal)).map(legacyGlobal)),
    }
  }
}

export async function postBoardNotice(
  scoped: boolean,
  target_process_ids: NoticeAudience,
  input: { content: string; ends_at: string | null },
): Promise<BoardNotice> {
  if (target_process_ids !== null && !validTargets(target_process_ids))
    throw new ApiError(422, '공지 대상을 선택해 주세요.')
  if (!scoped) {
    if (target_process_ids !== null)
      throw new ApiError(405, '공정별 공지 게시 기능은 서버 반영 전입니다.')
    return legacyGlobal(await createNotice(input))
  }
  // 기존 POST는 추가 필드를 무시하고 전체에 게시하므로 이 요청을 재전송하지 않는다.
  const notice = await apiRequest<BoardNotice>(scopedPath, {
    method: 'POST',
    timeoutMs: 40_000,
    body: JSON.stringify({ ...input, target_process_ids }),
  })
  checkedRows([notice])
  if (!sameNoticeAudience(notice.target_process_ids, target_process_ids))
    throw new ApiError(
      502,
      '게시된 공지의 대상이 다릅니다. 목록을 다시 확인해 주세요.',
    )
  return notice
}

/** 서버가 로그인한 작업자의 담당 범위를 적용한다. 작업자에게 전체 이력 조회를 요청하지 않는다. */
export async function getCurrentNotices(
  processIds: number[],
  signal?: AbortSignal,
): Promise<BoardNotice[]> {
  try {
    const rows = await apiRequest<BoardNotice[]>(scopedPath + '/current', {
      signal,
    })
    return checkedRows(rows).filter(
      (n) =>
        isActiveNotice(n) &&
        (n.target_process_ids === null ||
          n.target_process_ids.some((id) => processIds.includes(id))),
    )
  } catch (e) {
    if (!isUnsupported(e)) throw e
    const n = await getCurrentNotice(signal)
    if (!n || !isActiveNotice(n)) return []
    const notice = legacyGlobal(n)
    return notice.target_process_ids === null ||
      notice.target_process_ids.some((id) => processIds.includes(id))
      ? [notice]
      : []
  }
}
