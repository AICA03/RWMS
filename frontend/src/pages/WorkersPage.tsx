// S-11 근무자 관리(FR-26). reference-v43.html 의 #ovWorkers 를 선언형 React 로 옮기고 실제 API 에 연결했다.
// 계정 목록·추가·담당 공정 수정은 /api/users·/api/processes, 미처리 TASK 는 /api/inspections 로 센다.
// 근무 예정(캘린더)은 요청한 /api/shifts(frontend/API_REQUESTS.md)를 먼저 쓰고, 서버에 없으면 원본처럼 이 브라우저 탭(sessionStorage)에 둔다.
import { SIDES, sideOfProcess, sidesText, type Side } from './side'
import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { ApiError } from '../api/client'
import {
  createShift,
  createUser,
  deleteShift,
  isUnsupported,
  listInspections,
  listShifts,
  listProcesses,
  listUsers,
  updateUserLanguage,
  updateUserProcesses,
  type InspectionOut,
  type ProcessOut,
  type ShiftOut,
  type UserOut,
} from '../api/inspections'
import { NoticeToast } from '../components/feedback/NoticeToast'
import { useNotice } from '../components/feedback/useNotice'
import {
  confirmAsk,
  confirmDiscard,
  useUnsavedGuard,
} from '../components/feedback/useUnsavedGuard'
import { toRecord, type Lookup, type Record_ } from './result-model'
import {
  LANGUAGE_EN,
  LANGUAGE_LABEL,
  LANGUAGES,
  languageName,
  type Language,
} from '../settings/settings'
import {
  getWorkerLanguage,
  languageOfUser,
  rememberWorkerLanguage,
  type WorkerLanguage,
} from './workerLanguages'
import './WorkersPage.css'

const PAGE = 10

const SHIFT_KEY = 'fp-workers-shifts'
type Shift = {
  id: string
  userId: number
  date: string
  start: string
  end: string
  overnight: boolean
  task: string
  scopeText: string
  lineB: boolean
  example: boolean
}
const today = () =>
  new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date())
const offset = (date: string, days: number) => {
  const d = new Date(date + 'T12:00:00Z')
  d.setUTCDate(d.getUTCDate() + days)
  return d.toISOString().slice(0, 10)
}
const dots = (date: string) => date.replaceAll('-', '.')
const errorText = (e: unknown, fallback: string) =>
  e instanceof ApiError && e.status === 409
    ? '이미 등록된 사번입니다.'
    : e instanceof Error
      ? e.message
      : fallback

export default function WorkersPage() {
  const navigate = useNavigate()
  const [data, setData] = useState<{
    users: UserOut[]
    processes: ProcessOut[]
    inspections: InspectionOut[]
  } | null>(null)
  const [loadError, setLoadError] = useState('')
  const [notice, setNotice] = useNotice()
  useEffect(() => {
    const c = new AbortController()
    Promise.all([
      listUsers(c.signal),
      listProcesses(c.signal),
      listInspections(c.signal),
    ])
      .then(([users, processes, inspections]) => {
        // 서버가 정한 언어를 캐시에 — 설정 팝업·화면 언어가 같은 값을 보게
        for (const u of users)
          rememberWorkerLanguage(u.login_id, languageOfUser(u))
        setData({ users, processes, inspections })
      })
      .catch((e) => {
        if (!c.signal.aborted)
          setLoadError(
            e instanceof Error
              ? e.message
              : '근무자 정보를 불러오지 못했습니다.',
          )
      })
    return () => c.abort()
  }, [])
  const processes = data?.processes ?? []
  const users = data?.users ?? []
  const workers = users.filter((u) => u.role === 'WORKER')
  const procOf = (id: number) => processes.find((p) => p.process_id === id)
  /** 담당 범위 문구 — 'RH' · 'LH' · 'RH · LH' (11-09, side.ts 임시 A=RH·B=LH) */
  const scopeText = (u: UserOut) => {
    if (u.role === 'MANAGER') return '전체'
    const procs = u.process_ids
      .map(procOf)
      .filter((p): p is NonNullable<typeof p> => !!p)
    return sidesText(procs) || '담당 없음'
  }
  /** side 하나 → 그 공정 id (11-10 백엔드 전환 뒤 공정은 RH·LH 2행이라 정확히 1개 — 작업자 공정이 1개가 아니면 서버가 422) */
  const idsOfSide = (side: Side) =>
    processes.filter((p) => sideOfProcess(p) === side).map((p) => p.process_id)
  const sideOfIds = (ids: number[]): Side | null =>
    SIDES.find((s) => idsOfSide(s).some((id) => ids.includes(id))) ?? null
  const records = useMemo(() => {
    if (!data) return []
    const look: Lookup = { processes: {}, users: {}, tasks: {}, calls: {} }
    for (const p of data.processes) look.processes[p.process_id] = p
    return data.inspections.map((x) => toRecord(x, look))
  }, [data])
  const pendingOf = (u: UserOut): Record_[] =>
    u.role === 'MANAGER'
      ? []
      : records.filter(
          (r) =>
            r.model !== 'ok' && !r.memo && u.process_ids.includes(r.processId),
        )

  // ── 선택·날짜·시계 ──
  const [selectedId, setSelectedId] = useState<number | null>(null)
  // 계정 표 페이지 넘김(11-05): 계정이 200건 넘게 쌓여 끝없이 길어지는 문제. 이력 화면과 같은 10건/쪽
  const [page, setPage] = useState(1)
  const pageCount = Math.max(1, Math.ceil(users.length / PAGE))
  const current = Math.min(page, pageCount)
  const shownUsers = users.slice((current - 1) * PAGE, current * PAGE)
  const pages: (number | '…')[] = []
  for (let n = 1, last = 0; n <= pageCount; n++) {
    if (n !== 1 && n !== pageCount && Math.abs(n - current) > 1) continue
    if (last && n - last > 1) pages.push('…')
    pages.push(n)
    last = n
  }
  const selected =
    users.find((u) => u.user_id === selectedId) ??
    workers[0] ??
    users[0] ??
    null
  const [day, setDay] = useState(today)
  const [month, setMonth] = useState(() => today().slice(0, 7))
  const [clock, setClock] = useState('')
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
    const timer = window.setInterval(tick, 1000)
    return () => window.clearInterval(timer)
  }, [])

  // ── 근무 예정: 서버(/api/shifts) 우선, 없으면 브라우저 탭 보관 ──
  const [shifts, setShifts] = useState<Shift[] | null>(null)
  const [server, setServer] = useState<
    ShiftOut[] | 'unsupported' | 'error' | null
  >(null)
  useEffect(() => {
    if (!data) return
    const c = new AbortController()
    listShifts('2000-01-01', '2100-12-31', c.signal)
      .then(setServer)
      .catch((e) => {
        if (c.signal.aborted) return
        setServer(isUnsupported(e) ? 'unsupported' : 'error')
        if (!isUnsupported(e))
          setNotice(
            e instanceof Error ? e.message : '근무 예정을 불러오지 못했습니다.',
            'error',
          )
      })
    return () => c.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data])
  const serverMode = Array.isArray(server)
  const fromServer = (x: ShiftOut): Shift => {
    const u = users.find((v) => v.user_id === x.user_id)
    return {
      id: 's' + x.shift_id,
      userId: x.user_id,
      date: x.date,
      start: x.start,
      end: x.end,
      overnight: x.overnight,
      task: x.task,
      scopeText: u ? scopeText(u) : '',
      lineB: !!u?.process_ids.some((id) => procOf(id)?.code === 'LH'),
      example: false,
    }
  }
  const shiftList = useMemo<Shift[]>(() => {
    if (Array.isArray(server)) return server.map(fromServer)
    if (server === 'error') return []
    if (shifts) return shifts
    if (!data || server === null) return []
    try {
      const saved = JSON.parse(sessionStorage.getItem(SHIFT_KEY) || 'null')
      if (Array.isArray(saved)) return saved
    } catch {
      /* 저장소를 못 읽으면 예시로 */
    }
    return workers.flatMap((u, i) =>
      [0, 1].map((delta) => ({
        id: `example-${u.user_id}-${delta}`,
        userId: u.user_id,
        date: offset(today(), delta),
        start: i % 2 ? '10:00' : '09:00',
        end: i % 2 ? '19:00' : '18:00',
        overnight: false,
        task: '용접 품질 확인',
        scopeText: scopeText(u),
        lineB: u.process_ids.some((id) => procOf(id)?.code === 'LH'),
        example: true,
      })),
    )
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shifts, data, server])
  const saveShifts = (next: Shift[]) => {
    try {
      sessionStorage.setItem(SHIFT_KEY, JSON.stringify(next))
    } catch {
      setNotice(
        '이 브라우저에서 저장할 수 없습니다. 저장 권한을 확인해 주세요.',
        'error',
      )
      return false
    }
    setShifts(next)
    return true
  }
  const nameOf = (id: number) =>
    users.find((u) => u.user_id === id)?.name ?? `#${id}`

  // ── 계정 추가 폼 ──
  const [accountOpen, setAccountOpen] = useState(false)
  const [account, setAccount] = useState({
    no: '',
    name: '',
    password: '',
    line: 'RH' as Side,
  })
  const [accountError, setAccountError] = useState('')
  const accountFormRef = useRef<HTMLFormElement>(null)
  const accountLeavePending = useRef(false)
  const accountDirty =
    accountOpen &&
    (account.no !== '' ||
      account.name !== '' ||
      account.password !== '' ||
      account.line !== 'RH')
  function cancelAccount() {
    setAccount({ no: '', name: '', password: '', line: 'RH' })
    setAccountOpen(false)
    setAccountError('')
  }
  const [busy, setBusy] = useState(false)
  async function submitAccount(e: FormEvent) {
    e.preventDefault()
    const no = account.no.trim(),
      name = account.name.trim()
    if (!/^\d{8}$/.test(no) || users.some((u) => u.login_id === no)) {
      setAccountError('중복되지 않는 8자리 사번을 입력해 주세요.')
      return
    }
    if (!name || /[<>&"']/.test(name)) {
      setAccountError(
        '이름을 확인해 주세요. < > & 따옴표는 사용할 수 없습니다.',
      )
      return
    }
    const ids = idsOfSide(account.line)
    if (account.password.length < 4 || !ids.length) {
      setAccountError('비밀번호는 4자 이상, 담당 공정을 선택해 주세요.')
      return
    }
    setBusy(true)
    try {
      const created = await createUser({
        login_id: no,
        name,
        password: account.password,
        process_ids: ids,
      })
      setData((d) => (d ? { ...d, users: [...d.users, created] } : d))
      setSelectedId(created.user_id)
      setAccount({ no: '', name: '', password: '', line: 'RH' })
      setAccountOpen(false)
      setAccountError('')
      setNotice(`${created.name} 계정을 추가했습니다.`, 'success')
    } catch (err) {
      setAccountError(errorText(err, '계정을 추가하지 못했습니다.'))
    } finally {
      setBusy(false)
    }
  }

  // ── 화면 언어 (서버 저장: PATCH /api/users/{id} language·allowed_languages, PR #55) ──
  // 표·상세는 서버 응답의 두 필드를 그대로 보고, 구 서버라 필드가 없으면 workerLanguages 시드
  const langOf = (u: UserOut) =>
    languageOfUser(u) ?? getWorkerLanguage(u.login_id)
  const [editLang, setEditLang] = useState<WorkerLanguage | null>(null)
  // 마지막 허용 언어는 끌 수 없고, 기본 언어를 끄면 남은 첫 언어가 기본이 된다
  function toggleLang(k: Language) {
    if (!editLang) return
    const has = editLang.allow.includes(k)
    if (has && editLang.allow.length === 1) return
    const allow = LANGUAGES.filter((x) =>
      x === k ? !has : editLang.allow.includes(x),
    )
    setEditLang({
      allow,
      def: allow.includes(editLang.def) ? editLang.def : allow[0],
    })
  }
  async function saveLang(): Promise<boolean> {
    if (!selected || !editLang || busy) return false
    setBusy(true)
    try {
      const updated = await updateUserLanguage(selected.user_id, {
        language: editLang.def,
        allowed_languages: editLang.allow,
      })
      rememberWorkerLanguage(updated.login_id, languageOfUser(updated))
      setData((d) =>
        d
          ? {
              ...d,
              users: d.users.map((u) =>
                u.user_id === updated.user_id ? updated : u,
              ),
            }
          : d,
      )
      setEditLang(null)
      setNotice('화면 언어를 계정에 저장했습니다.', 'success')
      return true
    } catch (err) {
      setNotice(errorText(err, '화면 언어를 저장하지 못했습니다.'), 'error')
      return false
    } finally {
      setBusy(false)
    }
  }
  const langChip = (k: Language) => (
    <span key={k} className="wm-lang-chip">
      {LANGUAGE_LABEL[k]}
      {LANGUAGE_EN[k] && <small>{LANGUAGE_EN[k]}</small>}
    </span>
  )

  // ── 담당 공정 수정 (PATCH /api/users/{id}) ──
  const [editScope, setEditScope] = useState<number[] | null>(null)
  async function saveScope(): Promise<boolean> {
    if (!selected || !editScope || busy) return false
    if (!editScope.length) {
      setNotice('담당 공정을 하나 이상 선택해 주세요.', 'warning')
      return false
    }
    setBusy(true)
    try {
      const updated = await updateUserProcesses(selected.user_id, editScope)
      setData((d) =>
        d
          ? {
              ...d,
              users: d.users.map((u) =>
                u.user_id === updated.user_id ? updated : u,
              ),
            }
          : d,
      )
      setEditScope(null)
      setNotice('담당 공정을 저장했습니다.', 'success')
      return true
    } catch (err) {
      setNotice(errorText(err, '담당 공정을 저장하지 못했습니다.'), 'error')
      return false
    } finally {
      setBusy(false)
    }
  }

  // ── 근무 예정 폼 ──
  const [shiftOpen, setShiftOpen] = useState(false)
  const [shift, setShift] = useState({
    userId: 0,
    date: '',
    start: '09:00',
    end: '18:00',
    task: '',
    overnight: false,
  })
  const [shiftError, setShiftError] = useState('')
  const [shiftBase, setShiftBase] = useState('')
  const sameSet = (a: readonly unknown[], b: readonly unknown[]) =>
    a.length === b.length && a.every((x) => b.includes(x))
  const scopeDirty =
    !!selected &&
    editScope !== null &&
    !sameSet(editScope, selected.process_ids)
  const langDirty =
    !!selected &&
    editLang !== null &&
    (editLang.def !== langOf(selected).def ||
      !sameSet(editLang.allow, langOf(selected).allow))
  const editDirty = scopeDirty || langDirty
  const shiftDirty = shiftOpen && JSON.stringify(shift) !== shiftBase
  const dirty = editDirty || shiftDirty
  async function saveEdits() {
    if (scopeDirty && !(await saveScope())) return false
    if (langDirty && !(await saveLang())) return false
    return true
  }
  async function saveChanges() {
    if (!(await saveEdits())) return false
    return !shiftDirty || (await submitShift())
  }
  async function confirmLeave() {
    if (accountLeavePending.current) return false
    accountLeavePending.current = true
    try {
      if (
        accountDirty &&
        !(await confirmAsk(
          '작성 중인 계정 정보가 있습니다.',
          {
            cancel: '계속 작성',
            confirm: '저장하지 않고 이동',
            primary: 'cancel',
          },
          '이동하면 입력한 내용이 사라지며, 계정은 생성되지 않습니다.',
        ))
      ) {
        accountFormRef.current?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
        return false
      }
      if (!(await confirmDiscard(dirty, saveChanges))) return false
      if (accountDirty) cancelAccount()
      return true
    } finally {
      accountLeavePending.current = false
    }
  }
  useUnsavedGuard(dirty || accountDirty, saveChanges, confirmLeave)
  // 등록 폼이 화면 아래에 떠서 안 보임 → 열리면 폼으로 스크롤.
  // 폰 가로모드는 화면이 낮아 폼 맨 위를 화면 위에 붙이고(기존 그대로), 웹은 상단바에 가리지 않게 화면 가운데로 (11-12 웹 추가)
  const shiftFormRef = useRef<HTMLFormElement>(null)
  useEffect(() => {
    if (!shiftOpen) return
    const phone = window.matchMedia(
      '(max-width: 900px) and (pointer: coarse) and (orientation: landscape)',
    ).matches
    shiftFormRef.current?.scrollIntoView({
      behavior: 'smooth',
      block: phone ? 'start' : 'center',
    })
  }, [shiftOpen])
  function openShift() {
    const next = {
      userId: selected?.user_id ?? workers[0]?.user_id ?? 0,
      date: day,
      start: '09:00',
      end: '18:00',
      task: '',
      overnight: false,
    }
    setShift(next)
    setShiftError('')
    setShiftBase(JSON.stringify(next))
    setShiftOpen(true)
  }
  async function submitShift(e?: FormEvent): Promise<boolean> {
    e?.preventDefault()
    if (!e && shiftFormRef.current && !shiftFormRef.current.reportValidity())
      return false
    const u = workers.find((w) => w.user_id === shift.userId)
    const task = shift.task.trim()
    if (
      !u ||
      !shift.date ||
      !shift.start ||
      !shift.end ||
      !task ||
      (!shift.overnight && shift.end <= shift.start) ||
      (shift.overnight && shift.end > shift.start)
    ) {
      setShiftError(
        '근무일·업무와 시간을 확인해 주세요. 야간 근무는 야간을 선택해 주세요.',
      )
      return false
    }
    const range = (s: Shift) => [
      Date.parse(`${s.date}T${s.start}:00+09:00`),
      Date.parse(
        `${s.overnight ? offset(s.date, 1) : s.date}T${s.end}:00+09:00`,
      ),
    ]
    const item: Shift = {
      id: 'shift-' + Date.now(),
      userId: u.user_id,
      date: shift.date,
      start: shift.start,
      end: shift.end,
      overnight: shift.overnight,
      task,
      scopeText: scopeText(u),
      lineB: u.process_ids.some((id) => procOf(id)?.code === 'LH'),
      example: false,
    }
    const [from, to] = range(item)
    if (
      shiftList.some((s) => {
        const [a, b] = range(s)
        return s.userId === u.user_id && from < b && a < to
      })
    ) {
      setShiftError('해당 근무자의 기존 일정과 시간이 겹칩니다.')
      return false
    }
    if (server === 'error') {
      setShiftError(
        '근무 예정을 불러오지 못해 저장할 수 없습니다. 새로고침해 주세요.',
      )
      return false
    }
    if (serverMode) {
      try {
        const created = await createShift({
          user_id: u.user_id,
          date: item.date,
          start: item.start,
          end: item.end,
          overnight: item.overnight,
          task: item.task,
        })
        setServer((s) => (Array.isArray(s) ? [...s, created] : s))
      } catch (err) {
        setShiftError(
          err instanceof Error
            ? err.message
            : '근무 예정을 저장하지 못했습니다.',
        )
        return false
      }
    } else if (!saveShifts([...shiftList, item])) return false
    setSelectedId(u.user_id)
    setDay(item.date)
    setMonth(item.date.slice(0, 7))
    setShiftOpen(false)
    setNotice('근무 예정을 저장했습니다.', 'success')
    return true
  }

  // 11-10 근무 예정 삭제: 서버 모드는 DELETE /api/shifts/{id}, 아니면 브라우저 탭 보관분에서 뺀다
  async function removeShift(s: Shift) {
    if (
      !(await confirmAsk(
        `${nameOf(s.userId)} ${s.date} ${s.start}–${s.end}\n근무 예정을 삭제할까요?`,
      ))
    )
      return
    if (serverMode) {
      const id = Number(s.id.slice(1))
      try {
        await deleteShift(id)
      } catch (err) {
        setNotice(
          err instanceof Error
            ? err.message
            : '근무 예정을 삭제하지 못했습니다.',
          'error',
        )
        return
      }
      setServer((v) =>
        Array.isArray(v) ? v.filter((x) => x.shift_id !== id) : v,
      )
    } else if (!saveShifts(shiftList.filter((x) => x.id !== s.id))) return
    setNotice('근무 예정을 삭제했습니다.', 'success')
  }

  if (loadError)
    return (
      <section className="wm-state" role="alert">
        <p>{loadError}</p>
        <p>서버 연결을 확인한 뒤 새로고침해 주세요.</p>
      </section>
    )
  if (!data || !selected)
    return (
      <p className="wm-state" role="status">
        {data ? '등록된 계정이 없습니다.' : '근무자 정보를 불러오고 있습니다.'}
      </p>
    )

  // 캘린더
  const [year, mon] = month.split('-').map(Number)
  const first = month + '-01'
  const weekday = new Date(first + 'T12:00:00Z').getUTCDay()
  const daysInMonth = new Date(Date.UTC(year, mon, 0)).getUTCDate()
  const cells = Math.ceil((weekday + daysInMonth) / 7) * 7
  const todayStr = today()
  const dayShifts = shiftList
    .filter((s) => s.date === day)
    .sort((a, b) => a.start.localeCompare(b.start))
  const ownShifts = dayShifts.filter((s) => s.userId === selected.user_id)
  const pending = pendingOf(selected)
  const moveMonth = (n: number) =>
    setMonth(new Date(Date.UTC(year, mon - 1 + n, 1)).toISOString().slice(0, 7))
  const shiftRow = (s: Shift) => (
    <div
      key={s.id}
      className="wm-shift-row"
      style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}
    >
      <div style={{ flex: 1, minWidth: 0 }}>
        <strong>{nameOf(s.userId)}</strong> · {s.start}–
        {s.overnight ? '다음 날 ' : ''}
        {s.end}
        <small>
          {s.scopeText} · {s.task}
          {s.example ? ' · 시연 예시' : ''}
        </small>
      </div>
      <button
        type="button"
        style={{ padding: '4px 10px', minHeight: 28, flexShrink: 0 }}
        onClick={() => removeShift(s)}
      >
        삭제
      </button>
    </div>
  )

  return (
    <div id="ovWorkers" className="wm-page" aria-labelledby="wmTitle">
      <div className="wm-page-body">
        <div className="wm-heading">
          <div>
            <h2 id="wmTitle">근무자 관리</h2>
            <p>계정을 선택하고 담당 업무와 근무 일정을 확인하세요.</p>
          </div>
          <div className="wm-heading-end">
            <span id="wmClock">{clock}</span>
          </div>
        </div>
        <div className="wm-content">
          <section className="wm-accounts">
            <div className="wm-section-head">
              <div>
                <h3>근무자 계정</h3>
                <p>
                  등록 계정 {users.length}개 · 작업자 {workers.length}명
                </p>
              </div>
              <div style={{ display: 'flex', gap: 8 }}>
                <button
                  type="button"
                  className="wm-primary"
                  onClick={() => setAccountOpen(true)}
                >
                  + 계정 추가
                </button>
              </div>
            </div>
            {accountOpen && (
              <form
                ref={accountFormRef}
                className="wm-form"
                data-unsaved-region={accountDirty || undefined}
                onSubmit={submitAccount}
              >
                <h3>근무자 계정 추가</h3>
                <div className="wm-fields">
                  <label>
                    사번
                    <input
                      required
                      inputMode="numeric"
                      pattern="[0-9]{8}"
                      maxLength={8}
                      placeholder="8자리 사번"
                      value={account.no}
                      onChange={(e) =>
                        setAccount({ ...account, no: e.target.value })
                      }
                    />
                  </label>
                  <label>
                    이름
                    <input
                      required
                      maxLength={30}
                      placeholder="근무자 이름"
                      value={account.name}
                      onChange={(e) =>
                        setAccount({ ...account, name: e.target.value })
                      }
                    />
                  </label>
                  <label>
                    비밀번호
                    <input
                      type="password"
                      required
                      minLength={4}
                      maxLength={64}
                      autoComplete="new-password"
                      value={account.password}
                      onChange={(e) =>
                        setAccount({ ...account, password: e.target.value })
                      }
                    />
                  </label>
                  {/* 11-09: 작업자는 RH 또는 LH 하나만 담당 */}
                  <fieldset>
                    <legend>담당 공정</legend>
                    {SIDES.map((s) => (
                      <label key={s}>
                        <input
                          type="radio"
                          name="accountSide"
                          checked={account.line === s}
                          onChange={() => setAccount({ ...account, line: s })}
                        />
                        {s}
                      </label>
                    ))}
                  </fieldset>
                </div>
                <p className="wm-muted">
                  추가한 계정은 서버에 저장되며 바로 로그인할 수 있습니다. 첫
                  비밀번호는 본인에게 직접 전달하세요.
                </p>
                <div className="wm-actions">
                  <span role="alert">{accountError}</span>
                  <button type="button" onClick={cancelAccount}>
                    취소
                  </button>
                  <button className="wm-primary" type="submit" disabled={busy}>
                    계정 생성
                  </button>
                </div>
              </form>
            )}
            <div className="wm-table-wrap">
              <table className="wm-table">
                <thead>
                  <tr>
                    <th>사번</th>
                    <th>이름</th>
                    <th>역할</th>
                    <th>담당 공정</th>
                    <th>미처리 TASK</th>
                    <th>화면 언어</th>
                    <th>상세</th>
                  </tr>
                </thead>
                <tbody>
                  {shownUsers.map((u) => {
                    const on = u.user_id === selected.user_id
                    return (
                      <tr key={u.user_id} className={on ? 'wm-selected' : ''}>
                        <td>{u.login_id}</td>
                        <td>
                          <strong>{u.name}</strong>
                        </td>
                        <td>{u.role === 'MANAGER' ? '관리자' : '작업자'}</td>
                        <td>{scopeText(u)}</td>
                        <td>
                          {u.role === 'MANAGER' ? (
                            '—'
                          ) : (
                            <button
                              type="button"
                              onClick={async () => {
                                if (
                                  !(await confirmDiscard(editDirty, saveEdits))
                                )
                                  return
                                setSelectedId(u.user_id)
                                setEditScope(null)
                                setEditLang(null)
                                document
                                  .getElementById('wmTasks')
                                  ?.scrollIntoView({ block: 'nearest' })
                              }}
                            >
                              {pendingOf(u).length}건 보기
                            </button>
                          )}
                        </td>
                        <td>
                          {`${LANGUAGE_LABEL[langOf(u).def]} · ${langOf(u).allow.length}개`}
                        </td>
                        <td>
                          <button
                            type="button"
                            aria-pressed={on}
                            onClick={async () => {
                              if (!(await confirmDiscard(editDirty, saveEdits)))
                                return
                              setSelectedId(u.user_id)
                              setEditScope(null)
                              setEditLang(null)
                            }}
                          >
                            {on ? '선택됨' : '선택'}
                          </button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            {pageCount > 1 && (
              <nav className="wm-pager" aria-label="계정 목록 페이지">
                <span>
                  {users.length}개 · {(current - 1) * PAGE + 1}–
                  {Math.min(current * PAGE, users.length)}
                </span>
                <button
                  type="button"
                  disabled={current === 1}
                  aria-label="이전 페이지"
                  onClick={() => setPage(current - 1)}
                >
                  이전
                </button>
                {pages.map((p, i) =>
                  p === '…' ? (
                    <span key={'e' + i} className="ellipsis">
                      …
                    </span>
                  ) : (
                    <button
                      key={p}
                      type="button"
                      aria-label={`${p}페이지`}
                      aria-current={p === current ? 'page' : undefined}
                      onClick={() => setPage(p)}
                    >
                      {p}
                    </button>
                  ),
                )}
                <button
                  type="button"
                  disabled={current === pageCount}
                  aria-label="다음 페이지"
                  onClick={() => setPage(current + 1)}
                >
                  다음
                </button>
              </nav>
            )}
          </section>

          <div className="wm-workspace">
            <section className="wm-detail">
              <div className="wm-section-head">
                <h3>근무자 정보</h3>
                <span className="wm-tag">
                  {selected.role === 'MANAGER' ? '관리자' : '작업자'}
                </span>
              </div>
              <div>
                <div className="wm-profile-name">{selected.name}</div>
                <div className="wm-profile-no">사번 {selected.login_id}</div>
                <dl>
                  <dt>담당 공정</dt>
                  <dd>{scopeText(selected)}</dd>
                </dl>
              </div>
              {selected.role === 'WORKER' && (
                <div
                  className="wm-scope-edit"
                  data-unsaved-region={scopeDirty || undefined}
                >
                  {editScope ? (
                    <>
                      <div className="wm-scope-grid">
                        {SIDES.map((s) => (
                          <label key={s}>
                            <input
                              type="radio"
                              name="editSide"
                              checked={sideOfIds(editScope) === s}
                              onChange={() => setEditScope(idsOfSide(s))}
                            />
                            {s}
                          </label>
                        ))}
                      </div>
                      <div className="wm-actions">
                        <button
                          type="button"
                          onClick={() => setEditScope(null)}
                        >
                          취소
                        </button>
                        <button
                          type="button"
                          className="wm-primary"
                          disabled={busy}
                          onClick={saveScope}
                        >
                          담당 공정 저장
                        </button>
                      </div>
                    </>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setEditScope([...selected.process_ids])}
                    >
                      담당 공정 수정
                    </button>
                  )}
                </div>
              )}
              {/* 관리자도 같은 블록 (11-02): 4개 전부 허용이라 수정 때는 기본 언어만 고른다 */}
              <div
                className="wm-lang"
                data-unsaved-region={langDirty || undefined}
              >
                <div className="wm-section-head wm-detail-sub">
                  <h4>화면 언어</h4>
                </div>
                {editLang ? (
                  <>
                    {selected.role === 'WORKER' && (
                      <div className="wm-scope-grid">
                        {LANGUAGES.map((k) => (
                          <label key={k}>
                            <input
                              type="checkbox"
                              checked={editLang.allow.includes(k)}
                              onChange={() => toggleLang(k)}
                            />
                            {languageName(k)}
                          </label>
                        ))}
                      </div>
                    )}
                    <label className="wm-lang-def">
                      기본 언어
                      <select
                        value={editLang.def}
                        onChange={(e) =>
                          setEditLang({
                            ...editLang,
                            def: e.target.value as Language,
                          })
                        }
                      >
                        {editLang.allow.map((k) => (
                          <option key={k} value={k}>
                            {languageName(k)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <div className="wm-actions">
                      <button type="button" onClick={() => setEditLang(null)}>
                        취소
                      </button>
                      <button
                        type="button"
                        className="wm-primary"
                        onClick={() => void saveLang()}
                        disabled={busy}
                      >
                        언어 저장
                      </button>
                    </div>
                  </>
                ) : (
                  <>
                    {/* 11-06: 이름이 긴 인도네시아어는 첫 줄 따로, 나머지는 다음 줄에 나란히 */}
                    <div className="wm-lang-chips">
                      {langOf(selected).allow.includes('id') && (
                        <div className="wm-lang-row">{langChip('id')}</div>
                      )}
                      {langOf(selected).allow.some((k) => k !== 'id') && (
                        <div className="wm-lang-row">
                          {langOf(selected)
                            .allow.filter((k) => k !== 'id')
                            .map(langChip)}
                        </div>
                      )}
                    </div>
                    <p className="wm-lang-now">
                      기본: {languageName(langOf(selected).def)}
                    </p>
                    <button
                      type="button"
                      onClick={() => setEditLang(langOf(selected))}
                    >
                      언어 수정
                    </button>
                  </>
                )}
              </div>
              <div className="wm-section-head wm-detail-sub">
                <h4>선택일 근무 예정</h4>
                {selected.role === 'WORKER' && (
                  <button type="button" onClick={openShift}>
                    일정 추가
                  </button>
                )}
              </div>
              <p className="wm-muted">{dots(day)}</p>
              <div>
                {ownShifts.length ? (
                  ownShifts.map(shiftRow)
                ) : (
                  <p>등록된 근무 예정이 없습니다.</p>
                )}
              </div>
              <h4 className="wm-detail-sub">
                미처리 TASK{' '}
                {selected.role === 'WORKER' && <span>{pending.length}건</span>}
              </h4>
              <div id="wmTasks">
                {selected.role === 'MANAGER' ? (
                  <p>관리자 계정은 담당 공정이 없습니다.</p>
                ) : pending.length ? (
                  pending.map((r) => (
                    <button
                      key={r.id}
                      type="button"
                      className="wm-task"
                      onClick={async () =>
                        (await confirmLeave()) &&
                        navigate(
                          '/result?inspection_id=' + encodeURIComponent(r.code),
                        )
                      }
                    >
                      <strong>{r.code}</strong> · {r.where}
                      <br />
                      {r.date} {r.time}
                    </button>
                  ))
                ) : (
                  <p>미처리 TASK가 없습니다.</p>
                )}
              </div>
            </section>

            <section className="wm-calendar">
              <div className="wm-section-head">
                <div>
                  <h3>근무 캘린더</h3>
                  <p>전체 근무자 · 근무 예정 시간 (한국 시간)</p>
                </div>
              </div>
              <div className="wm-month-bar">
                <h4>{`${year}년 ${mon}월`}</h4>
                <div>
                  <button
                    type="button"
                    aria-label="이전 달"
                    onClick={() => moveMonth(-1)}
                  >
                    ‹
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setDay(todayStr)
                      setMonth(todayStr.slice(0, 7))
                    }}
                  >
                    오늘
                  </button>
                  <button
                    type="button"
                    aria-label="다음 달"
                    onClick={() => moveMonth(1)}
                  >
                    ›
                  </button>
                </div>
              </div>
              <div>
                <div className="wm-weekdays">
                  {['일', '월', '화', '수', '목', '금', '토'].map((d) => (
                    <span key={d}>{d}</span>
                  ))}
                </div>
                <div className="wm-grid">
                  {Array.from({ length: cells }, (_, i) => {
                    const date = offset(first, i - weekday)
                    const items = shiftList
                      .filter((s) => s.date === date)
                      .sort((a, b) => a.start.localeCompare(b.start))
                    const cls =
                      'wm-day' +
                      (date.slice(0, 7) !== month ? ' is-outside' : '') +
                      (date === todayStr ? ' is-today' : '') +
                      (date === day ? ' is-selected' : '')
                    return (
                      <div key={date} className={cls}>
                        <button
                          type="button"
                          className="wm-date"
                          aria-label={date + (date === todayStr ? ' 오늘' : '')}
                          aria-current={date === todayStr ? 'date' : undefined}
                          onClick={() => {
                            setDay(date)
                            setMonth(date.slice(0, 7))
                          }}
                        >
                          {Number(date.slice(8))}
                        </button>
                        {items.slice(0, 2).map((s) => (
                          <button
                            key={s.id}
                            type="button"
                            className={'wm-event' + (s.lineB ? ' line-b' : '')}
                            title={`${s.example ? '시연 예시 · ' : ''}${nameOf(s.userId)} · ${s.start}–${s.end} · ${s.task}`}
                            onClick={async () => {
                              if (!(await confirmDiscard(editDirty, saveEdits)))
                                return
                              setSelectedId(s.userId)
                              setEditScope(null)
                              setEditLang(null)
                              setDay(s.date)
                            }}
                          >
                            {s.start} {nameOf(s.userId)}
                          </button>
                        ))}
                        {items.length > 2 && (
                          <button
                            type="button"
                            className="wm-event"
                            onClick={() => setDay(date)}
                          >
                            +{items.length - 2}명 더 보기
                          </button>
                        )}
                      </div>
                    )
                  })}
                </div>
              </div>
              <div className="wm-day-agenda">
                <h4>
                  {dots(day)} · 근무 예정 {dayShifts.length}건
                </h4>
                <div>
                  {dayShifts.length ? (
                    dayShifts.map(shiftRow)
                  ) : (
                    <p>등록된 근무 예정이 없습니다.</p>
                  )}
                </div>
              </div>
            </section>
          </div>

          {shiftOpen && (
            <form
              className="wm-form"
              ref={shiftFormRef}
              data-unsaved-region={shiftDirty || undefined}
              onSubmit={submitShift}
            >
              <div className="wm-section-head">
                <h3>근무 예정 등록</h3>
                <span>실제 출퇴근 기록이 아닙니다.</span>
              </div>
              <div className="wm-fields">
                <label>
                  근무자
                  <select
                    value={shift.userId}
                    onChange={(e) =>
                      setShift({ ...shift, userId: Number(e.target.value) })
                    }
                  >
                    {workers.map((u) => (
                      <option key={u.user_id} value={u.user_id}>
                        {u.name} · {u.login_id}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  근무일
                  <input
                    type="date"
                    required
                    value={shift.date}
                    onChange={(e) =>
                      setShift({ ...shift, date: e.target.value })
                    }
                  />
                </label>
                <label>
                  출근 예정
                  <input
                    type="time"
                    required
                    value={shift.start}
                    onChange={(e) =>
                      setShift({ ...shift, start: e.target.value })
                    }
                  />
                </label>
                <label>
                  퇴근 예정
                  <input
                    type="time"
                    required
                    value={shift.end}
                    onChange={(e) =>
                      setShift({ ...shift, end: e.target.value })
                    }
                  />
                </label>
                <label>
                  담당 업무
                  <input
                    required
                    maxLength={60}
                    placeholder="예: 용접 품질 확인"
                    value={shift.task}
                    onChange={(e) =>
                      setShift({ ...shift, task: e.target.value })
                    }
                  />
                </label>
              </div>
              <label className="wm-next-day">
                <input
                  type="checkbox"
                  checked={shift.overnight}
                  onChange={(e) =>
                    setShift({ ...shift, overnight: e.target.checked })
                  }
                />
                야간
              </label>
              <div className="wm-actions">
                <span role="alert">{shiftError}</span>
                <button
                  type="button"
                  onClick={async () => {
                    if (
                      !shiftDirty ||
                      (await confirmAsk(
                        '입력 내용을 버리고 등록을 취소할까요?',
                        { cancel: '계속 작성', confirm: '등록 취소' },
                      ))
                    )
                      setShiftOpen(false)
                  }}
                >
                  취소
                </button>
                <button className="wm-primary" type="submit">
                  일정 저장
                </button>
              </div>
            </form>
          )}
          <div className="wm-footer">
            <span>
              계정과 담당 공정은 서버에 저장됩니다.{' '}
              {serverMode
                ? '근무 예정도 서버에 저장됩니다.'
                : server === 'error'
                  ? '근무 예정을 서버에서 불러오지 못했습니다.'
                  : '근무 예정은 서버 API(/api/shifts, 요청 중)가 없어 현재 탭에만 저장됩니다.'}{' '}
              실제 출퇴근 기록과는 별개입니다.
            </span>
          </div>
        </div>
      </div>
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </div>
  )
}
