import { apiRequest } from '../api/client'
export type Row = {
  id: string
  date: string
  time: string
  line: string
  proc: string
  st: 'ok' | 'ng' | 'hold'
  p: Record<string, number>
  memo: { judge: string; at: string; by?: string; text: string } | null
  model: 'ok' | 'ng' | 'hold'
  read?: boolean
  score?: number
  conf?: number
  confirmed?: { by: string; at: string }
  callAdmin?: {
    by: string
    at: string
    demo?: boolean
    completed?: { by: string; at: string }
  }
}
export type Worker = {
  no: string
  name: string
  role: string
  scope: Record<string, string[]> | null
}
export type Snapshot = {
  records: Row[]
  users: Worker[]
  defects: string[]
  cut: number
}
export type Counts = { total: number; ok: number; ng: number; hold: number }
export type Stats = {
  date_from: string
  date_to: string
  total: number
  normal: number
  defect: number
  hold: number
  pending_tasks: number
  defects: { name: string; defect_code: string; count: number }[]
  daily: { date: string; normal: number; defect: number; hold: number }[]
}
export const isPreview = () =>
  document.querySelector('meta[name="ui-preview"]')?.getAttribute('content') ===
  'v82'
export const dateOffset = (date: string, days: number) => {
  const d = new Date(date + 'T12:00:00Z')
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}
export const count = (rows: Row[]): Counts => ({
  total: rows.length,
  ok: rows.filter((r) => r.st === 'ok').length,
  ng: rows.filter((r) => r.st === 'ng').length,
  hold: rows.filter((r) => r.st === 'hold').length,
})
export const statsCount = (s: Stats): Counts => ({
  total: s.total,
  ok: s.normal,
  ng: s.defect,
  hold: s.hold,
})
export const statsQuery = (from: string, to: string, signal: AbortSignal) =>
  apiRequest<Stats>(
    '/api/stats?' + new URLSearchParams({ date_from: from, date_to: to }),
    { signal },
  )
export const escapeHtml = (v: unknown) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (c) =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[
        c
      ]!,
  )
export const labels = { ok: '정상', ng: '결함', hold: '판단 보류' }
