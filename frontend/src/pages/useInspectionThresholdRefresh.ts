import {
  useEffect,
  useRef,
  useState,
  type Dispatch,
  type SetStateAction,
} from 'react'
import { getInspections, type InspectionOut } from '../api/inspections'

/** 기준 변경 후에는 캐시된 판정의 AI 결과만 다시 읽는다. 도착 알림·조치 입력은 별도 흐름이다. */
export function useInspectionThresholdRefresh<
  T extends { inspections: InspectionOut[] },
>(
  data: T | null,
  setData: Dispatch<SetStateAction<T | null>>,
  userId?: number,
) {
  const cached = useRef(data)
  useEffect(() => {
    cached.current = data
  }, [data])
  const [revision, setRevision] = useState(0)
  const affected = useRef<Set<number> | null>(new Set())
  useEffect(() => {
    if (userId === undefined) return
    affected.current = new Set()
    const invalidate = (event: Event) => {
      const ids = (event as CustomEvent<number[]>).detail
      affected.current =
        Array.isArray(ids) && affected.current
          ? new Set([...affected.current, ...ids])
          : null
      setRevision((n) => n + 1)
    }
    window.addEventListener('wd:defect-thresholds-applied', invalidate)
    return () =>
      window.removeEventListener('wd:defect-thresholds-applied', invalidate)
  }, [userId])

  const ready = !!data
  useEffect(() => {
    if (!revision || !ready || userId === undefined) return
    const scope = affected.current
    const ids =
      cached.current?.inspections
        .filter((row) => !scope || scope.has(row.process_id))
        .map((row) => row.inspection_id) ?? []
    if (!ids.length) {
      affected.current = new Set()
      return
    }
    const controller = new AbortController()
    async function refresh() {
      try {
        const rows = await getInspections(ids, controller.signal)
        if (controller.signal.aborted) return
        if (affected.current === scope) affected.current = new Set()
        const byId = new Map(rows.map((row) => [row.inspection_id, row]))
        setData(
          (current) =>
            current && {
              ...current,
              inspections: current.inspections.map((row) => {
                const updated = byId.get(row.inspection_id)
                if (!updated) return row
                return {
                  ...row,
                  status: updated.status,
                  defects: updated.defects,
                  beads: updated.beads,
                  threshold: updated.threshold,
                  image_score: updated.image_score,
                }
              }),
            },
        )
      } catch {
        if (!controller.signal.aborted)
          window.addEventListener('focus', refresh, { once: true })
      }
    }
    void refresh()
    return () => {
      controller.abort()
      window.removeEventListener('focus', refresh)
    }
  }, [ready, revision, userId, setData])
}
