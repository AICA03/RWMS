import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import { useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { useSession } from '../auth/session'
import { usePreview } from './PreviewContext'
import { isPreview } from './data'
import { ReferenceView } from './ReferenceView'
import { renderReference } from './renderReference'
const defaults = {
  fFrom: '2026-09-05',
  fTo: '2026-09-07',
  fLine: '전체',
  fModel: '전체',
  fJudge: '전체',
  fDefect: '전체',
  fAct: '전체',
  fId: '',
}
export default function HistoryPage() {
  const { data, error } = usePreview(),
    { user } = useSession(),
    navigate = useNavigate(),
    [params] = useSearchParams()
  const [filters, setFilters] = useState({
      ...defaults,
      fJudge: params.get('judge') ?? '전체',
    }),
    [selection, setSelection] = useState<Record<string, boolean>>({}),
    [notice, setNotice] = useNotice()
  const account = data?.users.find((u) => u.no === user?.login_id)
  const html = useMemo(
    () =>
      data && account
        ? renderReference('history', {
            records: data.records,
            defects: data.defects,
            user: account,
            filters,
            selection,
          })
        : '',
    [data, account, filters, selection],
  )
  if (!isPreview())
    return (
      <p role="status">판정 이력의 실제 데이터 연결을 준비하고 있습니다.</p>
    )
  if (!data)
    return <p role="status">{error || '판정 이력을 불러오고 있습니다.'}</p>
  return (
    <>
      <ReferenceView
        html={html}
        onChange={(e) => {
          const t = e.target as HTMLInputElement
          if (t.id in defaults) setFilters((f) => ({ ...f, [t.id]: t.value }))
          if (t.id === 'chkAll') {
            const ids = Array.from(
              t
                .closest('#viewHistory')!
                .querySelectorAll<HTMLElement>('#rows tr[data-id]'),
            ).map((e) => e.dataset.id!)
            setSelection((s) => ({
              ...s,
              ...Object.fromEntries(ids.map((id) => [id, t.checked])),
            }))
          } else if (t.classList.contains('chk'))
            setSelection((s) => ({ ...s, [t.dataset.id!]: t.checked }))
        }}
        onClick={(e) => {
          const t = e.target as Element
          if (t.closest('input,select')) return
          if (t.closest('#reset,#reset2')) {
            setFilters(defaults)
            setSelection({})
            setNotice('')
            return
          }
          if (t.closest('#search')) {
            setNotice(
              filters.fFrom > filters.fTo
                ? '시작일과 종료일을 확인해 주세요.'
                : '',
              'warning',
            )
            return
          }
          if (t.closest('#csv')) {
            const n =
              Object.values(selection).filter(Boolean).length ||
              t.closest('#viewHistory')!.querySelectorAll('#rows tr').length
            setNotice(`CSV 내보내기 — ${n}건`)
            return
          }
          const row = t.closest<HTMLElement>('tr[data-id]')
          if (row) {
            navigate(
              '/result?inspection_id=' + encodeURIComponent(row.dataset.id!),
            )
            window.scrollTo(0, 0)
          }
        }}
      />
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </>
  )
}
