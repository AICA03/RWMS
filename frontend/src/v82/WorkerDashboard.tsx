import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import { useMemo, useState } from 'react'
import { useSession } from '../auth/session'
import { usePreview } from './PreviewContext'
import { dateOffset, isPreview } from './data'
import { ReferenceView } from './ReferenceView'
import { renderReference } from './renderReference'
export default function WorkerDashboard() {
  const { data, error } = usePreview(),
    { user } = useSession(),
    account = data?.users.find((u) => u.no === user?.login_id)
  const dates = data?.records.map((r) => r.date).sort() ?? [],
    first = dates[0] ?? '',
    last = dates.at(-1) ?? ''
  const [shift, setShift] = useState('all'),
    [fields, setFields] = useState<Record<string, string>>({
      dashPeriod: 'all',
      defectPeriod: 'all',
    }),
    [range, setRange] = useState<string[]>([]),
    [defectRange, setDefectRange] = useState<string[]>([]),
    [notice, setNotice] = useNotice(),
    [hover, setHover] = useState<{ index: number } | null>(null)
  const html = useMemo(
    () =>
      data && account
        ? renderReference('dashboard', {
            records: data.records,
            defects: data.defects,
            user: account,
            shift,
            from: range[0] || first,
            to: range[1] || last,
            defectFrom: defectRange[0] || first,
            defectTo: defectRange[1] || last,
            hover,
          })
        : '',
    [data, account, shift, range, defectRange, first, last, hover],
  )
  if (!isPreview())
    return (
      <p role="status">작업자 통계의 실제 데이터 연결을 준비하고 있습니다.</p>
    )
  if (!data)
    return <p role="status">{error || '작업자 통계를 불러오고 있습니다.'}</p>
  const values = {
    dashFrom: first,
    dashTo: last,
    defectFrom: first,
    defectTo: last,
    ...fields,
  }
  const updateHover = (target: EventTarget) => {
    if (!(target instanceof Element)) return
    const zone = target.closest('.date-zone')
    if (zone) {
      const zones = Array.from(
        target.closest('#trendChart')!.querySelectorAll('.date-zone'),
      )
      const index = zones.indexOf(zone)
      setHover((h) => (h?.index === index ? h : { index }))
    }
  }
  function preset(key: string, value: string) {
    const prefix = key === 'dashPeriod' ? 'dash' : 'defect'
    let from = first
    if (value === 'today') from = last
    if (value === '7') from = dateOffset(last, -6)
    if (value === '30') from = dateOffset(last, -29)
    if (value === 'month') from = last.slice(0, 7) + '-01'
    if (value === 'week')
      from = dateOffset(
        last,
        -((new Date(last + 'T12:00:00').getDay() + 6) % 7),
      )
    setFields((f) => ({
      ...f,
      [key]: value,
      ...(value === 'custom'
        ? {}
        : { [prefix + 'From']: from, [prefix + 'To']: last }),
    }))
  }
  return (
    <>
      <ReferenceView
        html={html}
        fields={Object.fromEntries(
          Object.entries(values).map(([id, value]) => [id, { value }]),
        )}
        onChange={(e) => {
          const t = e.target as HTMLInputElement
          if (t.id.endsWith('Period')) preset(t.id, t.value)
          else
            setFields((f) => ({
              ...f,
              [t.id]: t.value,
              [t.id.startsWith('dash') ? 'dashPeriod' : 'defectPeriod']:
                'custom',
            }))
        }}
        onSubmit={(e) => {
          e.preventDefault()
          const defect =
              (e.target as HTMLFormElement).id === 'defectPeriodForm',
            prefix = defect ? 'defect' : 'dash',
            from = values[(prefix + 'From') as keyof typeof values],
            to = values[(prefix + 'To') as keyof typeof values]
          if (!from || !to || from > to) {
            setNotice('시작일이 종료일보다 늦습니다.', 'warning')
            return
          }
          setNotice('')
          ;(defect ? setDefectRange : setRange)([from, to])
          setHover(null)
        }}
        onClick={(e) => {
          const t = (e.target as Element).closest<HTMLElement>('[data-shift]')
          if (t) {
            setShift(t.dataset.shift!)
            setHover(null)
          }
        }}
        onMouseOver={(e) => updateHover(e.target)}
        onFocus={(e) => updateHover(e.target)}
        onMouseLeave={() => setHover(null)}
        onBlur={() => setHover(null)}
      />
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </>
  )
}
