// 판정 이력 새 행 도착 (2026-11-10, 모션 시안 D)
// 새 판정을 두 경로로 안다: ① DemoControls 가 띄우는 window 'wd:inspection' 이벤트(즉시) ② POLL_MS 마다 최신 1건 id 조회(연속 도착·다른 PC).
// 알게 되면 incoming 을 켜서 표 위 2px 선이 그어지고, version 을 올려 HistoryPage 가 다시 조회한다.
// 다시 받은 행 중 이전에 없던 id 가 "새 행"이며 ARRIVE_MS 동안 isNew(id) 가 true → CSS 가 끼어들기·색 식기를 그린다.
// 스타일은 design/history.css. 롤백: 이 파일·history.css·BeadPeek.tsx 삭제 + HistoryPage.tsx 의 11-10 표시 줄 원복.
import { useCallback, useEffect, useRef, useState } from 'react'
import { searchInspections } from '../api/inspections'

const POLL_MS = 5000
/** 새 행 강조가 끝나는 시간(ms). history.css 의 hs-row-cool 길이 + 시작 지연보다 조금 길게 */
export const ARRIVE_MS = 2800

export function useHistoryArrival(rowIds: number[]) {
  const [version, setVersion] = useState(0)
  const [incoming, setIncoming] = useState(false)
  const [fresh, setFresh] = useState<Set<number>>(() => new Set())
  const known = useRef<Set<number> | null>(null)
  const latest = useRef<number>(0)
  // 도착 신호(bump) 뒤 첫 목록 변화만 "새 행"으로 본다. 첫 로딩·필터·페이지 변경은 목록이 통째로 바뀌므로 여기서 걸러진다 (11-10 수정)
  const pending = useRef(false)
  const reduced =
    typeof matchMedia !== 'undefined' &&
    matchMedia('(prefers-reduced-motion: reduce)').matches

  const bump = useCallback(() => {
    pending.current = true
    setIncoming(true)
    setVersion((v) => v + 1)
  }, [])

  // ① 시연 조작의 단건 도착
  useEffect(() => {
    const onNew = (e: Event) => {
      const id = (e as CustomEvent<{ inspection_id?: number }>).detail
        ?.inspection_id
      if (id) latest.current = Math.max(latest.current, id)
      bump()
    }
    window.addEventListener('wd:inspection', onNew)
    return () => window.removeEventListener('wd:inspection', onNew)
  }, [bump])

  // ② 최신 id 폴링 — 바뀌었을 때만 다시 조회
  useEffect(() => {
    const c = new AbortController()
    const t = window.setInterval(async () => {
      try {
        const r = await searchInspections({ limit: 1 }, c.signal)
        const id = r.rows[0]?.inspection_id ?? 0
        if (latest.current === 0) latest.current = id
        else if (id > latest.current) {
          latest.current = id
          bump()
        }
      } catch {
        /* 다음 주기에 다시 */
      }
    }, POLL_MS)
    return () => {
      window.clearInterval(t)
      c.abort()
    }
  }, [bump])

  // 행 목록이 바뀌면, 도착 신호 뒤일 때만 새 id 를 찾는다. 그 밖의 변화(첫 로딩·필터·페이지)는 기준만 갱신한다
  const key = rowIds.join(',')
  useEffect(() => {
    const ids = key ? key.split(',').map(Number) : []
    const prev = known.current
    known.current = new Set(ids)
    if (!pending.current || !prev) return
    pending.current = false
    const added = ids.filter((id) => !prev.has(id))
    setIncoming(false)
    if (!added.length || reduced) return
    setFresh((s) => new Set([...s, ...added]))
    const t = window.setTimeout(
      () =>
        setFresh((s) => {
          const n = new Set(s)
          added.forEach((id) => n.delete(id))
          return n
        }),
      ARRIVE_MS,
    )
    return () => window.clearTimeout(t)
  }, [key, reduced])

  // 선이 그어진 채 조회가 오래 걸리거나 새 행이 이 페이지에 없으면 선을 거두고, 다음 목록 변화를 새 행으로 오판하지 않게 신호도 지운다
  useEffect(() => {
    if (!incoming) return
    const t = window.setTimeout(() => {
      setIncoming(false)
      pending.current = false
    }, 4000)
    return () => window.clearTimeout(t)
  }, [incoming])

  const isNew = useCallback((id: number) => fresh.has(id), [fresh])
  return { version, incoming, isNew }
}
