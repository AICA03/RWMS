import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { apiRequest } from '../api/client'
import { usePreview } from './PreviewContext'
import { dateOffset, isPreview, type Worker } from './data'
import { ReferenceView } from './ReferenceView'
import { renderReference } from './renderReference'
type Shift = {
  id: string
  no: string
  date: string
  start: string
  end: string
  overnight: boolean
  task: string
  scope: Worker['scope']
  example: boolean
}
const today = () =>
  new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
export default function WorkersPage() {
  const preview = usePreview()
  if (!isPreview())
    return (
      <p role="status">근무자 관리의 실제 데이터 연결을 준비하고 있습니다.</p>
    )
  if (!preview.data)
    return (
      <p role="status">{preview.error || '근무자 정보를 불러오고 있습니다.'}</p>
    )
  return <Workers />
}
function Workers() {
  const preview = usePreview(),
    data = preview.data!,
    navigate = useNavigate(),
    workers = data.users.filter((u) => u.role === 'worker')
  const [selected, setSelected] = useState(workers[0].no),
    [day, setDay] = useState(today),
    [month, setMonth] = useState(today().slice(0, 7)),
    [clock, setClock] = useState(''),
    [accountOpen, setAccountOpen] = useState(false),
    [shiftOpen, setShiftOpen] = useState(false),
    [notice, setNotice] = useNotice(),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false)
  const [shifts, setShifts] = useState<Shift[]>(() => {
    try {
      const value = JSON.parse(
        sessionStorage.getItem('react-v82-shifts') || 'null',
      )
      if (Array.isArray(value)) return value
    } catch {}
    return workers.flatMap((u, i) =>
      [0, 1].map((delta) => ({
        id: `example-${i}-${delta}`,
        no: u.no,
        date: dateOffset(today(), delta),
        start: i % 2 ? '10:00' : '09:00',
        end: i % 2 ? '19:00' : '18:00',
        overnight: false,
        task: '용접 품질 확인',
        scope: u.scope,
        example: true,
      })),
    )
  })
  const [inputs, setInputs] = useState<Record<string, string>>({
      wmNo: '',
      wmName: '',
      wmPassword: '',
      wmLine: 'A',
      wmShiftWorker: selected,
      wmShiftDate: day,
      wmShiftStart: '09:00',
      wmShiftEnd: '18:00',
      wmShiftTask: '',
    }),
    [procs, setProcs] = useState<string[]>([]),
    [overnight, setOvernight] = useState(false)
  useEffect(() => {
    const tick = () =>
      setClock(
        new Intl.DateTimeFormat('ko-KR', {
          timeZone: 'Asia/Seoul',
          year: 'numeric',
          month: 'long',
          day: 'numeric',
          weekday: 'short',
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
          hour12: false,
        }).format(new Date()) + ' KST',
      )
    tick()
    const timer = setInterval(tick, 1000)
    return () => clearInterval(timer)
  }, [])
  const html = useMemo(
    () =>
      renderReference('workers', {
        records: data.records,
        defects: data.defects,
        user: data.users.find((u) => u.role === 'admin'),
        users: data.users,
        selected,
        day,
        month,
        shifts,
        today: today(),
        clock,
        accountOpen,
        shiftOpen,
      }),
    [data, selected, day, month, shifts, clock, accountOpen, shiftOpen],
  )
  async function submit(form: string) {
    setError('')
    setNotice('')
    if (form === 'wmAccountForm') {
      if (
        !/^\d{8}$/.test(inputs.wmNo) ||
        data.users.some((u) => u.no === inputs.wmNo)
      ) {
        setError('중복되지 않는 8자리 사번을 입력해 주세요.')
        return
      }
      if (!inputs.wmName.trim() || /[<>&"']/.test(inputs.wmName)) {
        setError('이름을 확인해 주세요. < > & 따옴표는 사용할 수 없습니다.')
        return
      }
      if (inputs.wmPassword.length < 4 || !procs.length) {
        setError('비밀번호는 4자 이상, 담당 공정은 하나 이상 선택해 주세요.')
        return
      }
      setBusy(true)
      try {
        const account = await apiRequest<Worker>('/__preview/accounts', {
          method: 'POST',
          body: JSON.stringify({
            no: inputs.wmNo,
            name: inputs.wmName.trim(),
            password: inputs.wmPassword,
            scope: { [inputs.wmLine]: procs },
          }),
        })
        preview.addUser(account)
        setSelected(account.no)
        setAccountOpen(false)
        setInputs((f) => ({ ...f, wmNo: '', wmName: '', wmPassword: '' }))
        setProcs([])
        setNotice(account.name + ' 계정을 추가했습니다.', 'success')
      } catch (e) {
        setError(e instanceof Error ? e.message : '계정을 추가하지 못했습니다.')
      } finally {
        setBusy(false)
      }
    } else if (form === 'wmShiftForm') {
      const u = workers.find((u) => u.no === inputs.wmShiftWorker),
        date = inputs.wmShiftDate,
        start = inputs.wmShiftStart,
        end = inputs.wmShiftEnd,
        task = inputs.wmShiftTask.trim()
      if (
        !u ||
        !date ||
        !start ||
        !end ||
        !task ||
        (!overnight && end <= start) ||
        (overnight && end > start)
      ) {
        setError(
          '근무일·업무와 시간을 확인해 주세요. 야간 근무는 야간을 선택해 주세요.',
        )
        return
      }
      const range = (s: Shift) => [
        Date.parse(s.date + 'T' + s.start + ':00+09:00'),
        Date.parse(
          (s.overnight ? dateOffset(s.date, 1) : s.date) +
            'T' +
            s.end +
            ':00+09:00',
        ),
      ]
      const item: Shift = {
          id: crypto.randomUUID(),
          no: u.no,
          date,
          start,
          end,
          overnight,
          task,
          scope: u.scope,
          example: false,
        },
        [from, to] = range(item)
      if (
        shifts.some((s) => {
          const [a, b] = range(s)
          return s.no === u.no && from < b && a < to
        })
      ) {
        setError('해당 근무자의 기존 일정과 시간이 겹칩니다.')
        return
      }
      try {
        sessionStorage.setItem(
          'react-v82-shifts',
          JSON.stringify([...shifts, item]),
        )
      } catch {
        setError(
          '이 브라우저에서 저장할 수 없습니다. 저장 권한을 확인해 주세요.',
        )
        return
      }
      setShifts((s) => [...s, item])
      setSelected(u.no)
      setDay(date)
      setMonth(date.slice(0, 7))
      setShiftOpen(false)
      setNotice('근무 예정을 저장했습니다.', 'success')
    }
  }
  const fields = Object.fromEntries(
    Object.entries(inputs).map(([id, value]) => [
      id,
      { value, disabled: busy },
    ]),
  )
  fields.wmOvernight = { checked: overnight } as never
  for (const value of ['1', '2', '3'])
    fields['wmProc:' + value] = { checked: procs.includes(value) } as never
  fields.wmAccountError = {
    children: accountOpen ? error : '',
    role: 'alert',
  } as never
  fields.wmShiftError = {
    children: shiftOpen ? error : '',
    role: 'alert',
  } as never
  fields.wmStatus = { children: '', role: 'status' } as never
  return (
    <>
      <ReferenceView
        html={html}
        fields={fields}
        onChange={(e) => {
          const t = e.target as HTMLInputElement
          if (t.name === 'wmProc')
            setProcs((p) =>
              t.checked ? [...p, t.value] : p.filter((v) => v !== t.value),
            )
          else if (t.id === 'wmOvernight') setOvernight(t.checked)
          else setInputs((f) => ({ ...f, [t.id]: t.value }))
        }}
        onSubmit={(e) => {
          e.preventDefault()
          if (!busy) void submit((e.target as HTMLFormElement).id)
        }}
        onClick={(e) => {
          const t = e.target as Element,
            u = t.closest<HTMLElement>('[data-wm-user],[data-wm-tasks]'),
            d = t.closest<HTMLElement>('[data-wm-date]'),
            ev = t.closest<HTMLElement>('[data-wm-event]'),
            go = t.closest<HTMLElement>('[data-wm-go],[data-wkgo]')
          if (u) setSelected(u.dataset.wmUser || u.dataset.wmTasks!)
          if (d) {
            setDay(d.dataset.wmDate!)
            setMonth(d.dataset.wmDate!.slice(0, 7))
          }
          if (ev) {
            const s = shifts.find((s) => s.id === ev.dataset.wmEvent)!
            setSelected(s.no)
            setDay(s.date)
          }
          if (go)
            navigate(
              '/result?inspection_id=' + (go.dataset.wmGo || go.dataset.wkgo),
            )
          if (t.closest('#wmAddAccount')) {
            setAccountOpen(true)
            setError('')
          }
          if (t.closest('#wmCancelAccount')) {
            setAccountOpen(false)
            setError('')
            setInputs((f) => ({ ...f, wmPassword: '' }))
          }
          if (t.closest('#wmAddShift')) {
            setShiftOpen(true)
            setError('')
            setInputs((f) => ({
              ...f,
              wmShiftWorker: selected,
              wmShiftDate: day,
            }))
          }
          if (t.closest('#wmCancelShift')) {
            setShiftOpen(false)
            setError('')
          }
          if (t.closest('#wmPrev,#wmNext')) {
            const [y, m] = month.split('-').map(Number)
            setMonth(
              new Date(Date.UTC(y, m - 1 + (t.closest('#wmPrev') ? -1 : 1), 1))
                .toISOString()
                .slice(0, 7),
            )
          }
          if (t.closest('#wmToday')) {
            setDay(today())
            setMonth(today().slice(0, 7))
          }
        }}
      />
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </>
  )
}
