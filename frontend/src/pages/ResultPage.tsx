// S-03 분석 결과. reference-v43.html 의 #viewResult 를 선언형 React 로 옮기고 실제 API 에 연결한 화면.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import {
  useLocation,
  useNavigate,
  useOutletContext,
  useSearchParams,
} from 'react-router'
import { ApiError } from '../api/client'
import {
  DEFAULT_DEFECT_THRESHOLDS,
  useDefectThresholds,
} from '../api/defectThresholds'
import {
  createCall,
  getInspection,
  listCalls,
  listInspections,
  listProcesses,
  listTasks,
  listUsers,
  markCallSeen,
  saveAction,
  type CallOut,
  type InspectionOut,
  type ProcessOut,
  type TaskOut,
} from '../api/inspections'
import { useSession } from '../auth/session'
import { NoticeToast } from '../components/feedback/NoticeToast'
import { VoiceInput } from '../components/VoiceInput'
import { useNotice } from '../components/feedback/useNotice'
import { FadeImage } from '../design/FadeImage'
import { useArrival } from '../design/useArrival'
import {
  confirmAsk,
  confirmDiscard,
  useUnsavedGuard,
} from '../components/feedback/useUnsavedGuard'
import {
  actOf,
  callPending,
  callRequester,
  callsByInspection,
  JUDGES,
  judgeModel,
  kst,
  md,
  MODEL_LABEL,
  parseContent,
  queueOf,
  stampNow,
  toRecord,
  type DefectProbability,
  type Judge,
  type Lookup,
} from './result-model'
import { ResultDetail } from './ResultDetail'
import type { TaskFeed } from './taskFeed'
import { takeInspectionArrival } from './inspectionArrival'
import { useInspectionThresholdRefresh } from './useInspectionThresholdRefresh'
import './ResultPage.css'

const AI_LABEL = { ok: '정상', ng: '결함', hold: '추가 검사 필요' } as const
const ACT_CLASS: Record<string, string> = {
  '판정 대기': 'wait',
  '조치 대기': 'wait',
  '추가 검사': 'more',
  '조치 완료': 'done',
}
const errorText = (e: unknown, what: string) =>
  `${what} 실패${e instanceof ApiError ? ` (${e.status})` : ''}: ${e instanceof Error ? e.message : String(e)}`

type Form = {
  key: string
  edit: boolean
  judge: Judge | null
  memo: string
  reason: string
  msg: string
  zoom: boolean
}
type Loaded = {
  inspections: InspectionOut[]
  processes: ProcessOut[]
  users: Record<number, string>
  tasks: TaskOut[]
  calls: CallOut[]
}

export default function ResultPage() {
  const { user } = useSession(),
    navigate = useNavigate(),
    location = useLocation(),
    [params] = useSearchParams()
  const manager = user?.role === 'MANAGER'
  const { thresholds, status: thresholdStatus } = useDefectThresholds(
    user?.user_id ?? null,
  )
  const { arrival, arrivals, calls: feedCalls } = useOutletContext<TaskFeed>()
  // 다른 화면에서 이미 받은 도착을 재진입할 때 다시 알리지 않는다.
  const lastArrival = useRef(arrival?.id ?? 0)
  const who = user ? `${user.login_id} ${user.name}` : '-'
  const [data, setData] = useState<Loaded | null>(null),
    [loadError, setLoadError] = useState(''),
    [needOpen, setNeedOpen] = useState(false),
    [formState, setFormState] = useState<Form | null>(null),
    [busy, setBusy] = useState(false),
    [notice, setNotice] = useNotice()
  useInspectionThresholdRefresh(data, setData, user?.user_id)
  const judgePanel = useRef<HTMLDivElement>(null)
  const photoStage = useRef<HTMLDivElement>(null)

  // ── 초기 읽기: 공정·사용자·TASK·호출·판정 ──
  useEffect(() => {
    const c = new AbortController()
    ;(async () => {
      try {
        const [processes, tasks, calls, inspections] = await Promise.all([
          listProcesses(c.signal),
          listTasks(c.signal),
          listCalls(c.signal),
          listInspections(c.signal),
        ])
        const users: Record<number, string> = {}
        if (user) users[user.user_id] = `${user.login_id} ${user.name}`
        // 다른 사람 이름은 관리자만 조회할 수 있다 (근무자 관리 권한)
        if (manager)
          for (const u of await listUsers(c.signal))
            users[u.user_id] = `${u.login_id} ${u.name}`
        setData({ inspections, processes, users, tasks, calls })
      } catch (e) {
        if (!c.signal.aborted)
          setLoadError(
            e instanceof Error ? e.message : '분석 결과를 불러오지 못했습니다.',
          )
      }
    })()
    return () => c.abort()
  }, [user, manager])

  const refreshTasks = useCallback(async () => {
    const tasks = await listTasks()
    setData((d) => (d ? { ...d, tasks } : d))
  }, [])

  // ── 상단 TASK와 공유하는 새 판정 도착 ──
  useEffect(() => {
    if (!data || !arrival || lastArrival.current === arrival.id) return
    const pending = takeInspectionArrival(
      arrivals
        .filter((item) => item.id > lastArrival.current)
        .flatMap((item) => item.inspections),
      new Set(),
      arrival.id,
    )
    lastArrival.current = arrival.id
    if (!pending) return
    const list = pending.inspections
    setData((d) => {
      if (!d) return d
      const known = new Set(d.inspections.map((x) => x.inspection_id))
      const added = list.filter((x) => !known.has(x.inspection_id))
      return added.length
        ? { ...d, inspections: [...added, ...d.inspections] }
        : d
    })
    // TASK 조회 지연·실패 때문에 팝업과 소리가 늦어지지 않게 한다.
    if (list.some((x) => x.status !== 'NORMAL'))
      void refreshTasks().catch(() => {})
    const target = pending.representativeId
    setNotice(
      `새 판정 도착 · ${list.map((x) => 'W-' + x.inspection_id).join(', ')}`,
      'info',
      {
        // 주의가 필요한 건을 우선 열고, X는 알림만 닫는다.
        onClick: () => go(target),
        hint: list.length > 1 ? `눌러서 W-${target} 보기` : '눌러서 보기',
      },
      manager ? undefined : pending.sound,
    )
  }, [arrival, arrivals, data !== null, manager, refreshTasks, setNotice]) // eslint-disable-line react-hooks/exhaustive-deps

  const records = useMemo(() => {
    if (!data) return []
    const look: Lookup = {
      processes: {},
      users: data.users,
      tasks: {},
      calls: callsByInspection(data.calls),
    }
    for (const p of data.processes) look.processes[p.process_id] = p
    for (const t of data.tasks) look.tasks[t.inspection_id] = t
    return data.inspections.map((x) =>
      toRecord(
        x,
        look,
        look.processes[x.process_id]
          ? (thresholds?.[x.process_id] ?? DEFAULT_DEFECT_THRESHOLDS)
          : null,
      ),
    )
  }, [data, thresholds])
  const queue = useMemo(() => queueOf(records, manager), [records, manager])

  // 현재 작업: ?inspection_id= 가 있으면 그 건, 없으면 큐 맨 앞, 큐가 비면 최신 건
  const wanted = params.get('inspection_id')
  const record =
    (wanted
      ? records.find((r) => r.code === wanted || String(r.id) === wanted)
      : undefined) ?? (wanted ? undefined : (queue[0] ?? records[0]))

  // 입력 폼은 작업(과 저장 횟수)별로 들고 있다가, 다른 작업으로 바뀌면 저장된 기록으로 되돌린다
  const recordKey = record ? `${record.id}:${record.actions.length}` : ''
  const blankForm = (): Form => ({
    key: recordKey,
    edit: false,
    judge: (record?.memo?.judge as Judge) ?? null,
    memo:
      record?.memo && record.memo.text !== '(메모 없음)'
        ? record.memo.text
        : '',
    reason: record?.memo?.reason ?? '',
    msg: '',
    zoom: false,
  })
  const form =
    formState && formState.key === recordKey ? formState : blankForm()
  const patch = (p: Partial<Form>) =>
    setFormState((f) => ({
      ...(f && f.key === recordKey ? f : blankForm()),
      ...p,
    }))
  const { edit, judge, memo, reason, msg: formMsg, zoom: zoomOpen } = form
  const setEdit = (edit: boolean) => patch({ edit })
  const setJudge = (judge: Judge | null) => patch({ judge })
  const setMemo = (memo: string) => patch({ memo })
  const setReason = (reason: string) => patch({ reason })
  const setFormMsg = (msg: string) => patch({ msg })
  const setZoomOpen = (zoom: boolean) => patch({ zoom })

  const dirty =
    !!record &&
    (judge !== ((record.memo?.judge as Judge) ?? null) ||
      memo !==
        (record.memo && record.memo.text !== '(메모 없음)'
          ? record.memo.text
          : '') ||
      reason !== (record.memo?.reason ?? ''))
  // 알림 클릭처럼 예전 렌더에서 만든 콜백도 지금 dirty 를 보도록 ref 에 둔다
  const dirtyRef = useRef(false)
  dirtyRef.current = dirty
  const saveRef = useRef(save)
  saveRef.current = save
  useUnsavedGuard(dirty, save)
  /** 다른 화면으로 갈 때 — 저장 안 한 입력이 있으면 먼저 묻는다 */
  async function leave(path: string) {
    if (await confirmDiscard(dirtyRef.current, () => saveRef.current()))
      navigate(path)
  }

  async function go(id: number) {
    if (!(await confirmDiscard(dirtyRef.current, () => saveRef.current())))
      return
    setNeedOpen(false)
    // 11-05: 화면 안에서 옮긴 것(세트 이동·큐 선택)은 판정 폼으로 끌어내리지 않고 맨 위 유지
    navigate('/result?inspection_id=' + id, { state: { keepTop: true } })
    window.scrollTo(0, 0)
  }
  /** 저장·호출 뒤 그 건만 다시 읽어 화면에 반영한다 */
  async function reload(id: number, fallback?: InspectionOut) {
    let fresh: InspectionOut | undefined
    try {
      fresh = await getInspection(id)
    } catch {
      fresh = fallback
    }
    if (!fresh) return
    setData((d) =>
      d
        ? {
            ...d,
            inspections: d.inspections.map((x) =>
              x.inspection_id === id ? fresh! : x,
            ),
          }
        : d,
    )
  }

  async function save(): Promise<boolean> {
    if (!record || busy) return false
    if (!judge) {
      setNotice('판정 결과를 먼저 선택하세요', 'warning')
      return false
    }
    // 11-12: 조치 메모는 비워도 저장된다 — 판정만 먼저 바꾸고 조치는 나중에 적는 경우 (빈 메모는 「(메모 없음)」으로 기록, 「조치 기록 수정」으로 채운다)
    const changed =
      judgeModel(judge) !== record.model ||
      (record.memo && record.memo.judge !== judge)
    if (changed && !reason.trim()) {
      setFormMsg('판정 변경 사유를 입력해 주세요.')
      return false
    }
    setBusy(true)
    setFormMsg('저장 중…')
    try {
      const action = await saveAction(record.id, judge, memo, reason.trim())
      // integration 응답에는 actions 가 없어 방금 저장한 기록을 함께 넣어 둔다
      const base = data!.inspections.find((x) => x.inspection_id === record.id)!
      const local: InspectionOut = {
        ...base,
        actions: [...(base.actions || []), action],
      }
      setData((d) =>
        d
          ? {
              ...d,
              inspections: d.inspections.map((x) =>
                x.inspection_id === record.id ? local : x,
              ),
            }
          : d,
      )
      await reload(record.id, local)
      if (record.task?.status === 'NEW') await refreshTasks()
      setEdit(false)
      setFormMsg('')
      setNotice('저장되었습니다', 'success')
      return true
    } catch (e) {
      setFormMsg('저장에 실패하였습니다. ' + errorText(e, '조치 기록 저장'))
      return false
    } finally {
      setBusy(false)
    }
  }
  async function cancel() {
    const editing = !!record?.memo
    if (
      dirty &&
      !(await confirmAsk(
        editing
          ? '판정·조치 수정을 취소할까요?'
          : '판정·조치 입력을 취소할까요?',
        editing
          ? { cancel: '계속 수정', confirm: '수정 취소' }
          : { cancel: '계속 작성', confirm: '입력 취소' },
        editing
          ? '변경한 내용은 저장되지 않습니다.\n기존 판정과 조치 기록은 그대로 유지됩니다.'
          : '입력한 판정, 조치 메모, 변경 사유는\n저장되지 않고 사라집니다.',
      ))
    )
      return
    setFormState(blankForm())
  }
  async function requestCall() {
    if (!record || record.call) return
    try {
      const c = await createCall(record.processId, record.id)
      setData((d) => (d ? { ...d, calls: [c, ...d.calls] } : d))
      setNotice(`관리자에게 호출을 보냈습니다 · ${record.code} ${record.where}`)
    } catch (e) {
      setNotice(errorText(e, '관리자 호출'), 'error')
    }
  }
  async function seenCall(id: number) {
    try {
      const c = await markCallSeen(id)
      setData((d) =>
        d
          ? {
              ...d,
              calls: [c, ...d.calls.filter((x) => x.call_id !== c.call_id)],
            }
          : d,
      )
      setNotice('호출 상태를 저장했습니다.')
    } catch (e) {
      setNotice(errorText(e, '호출 확인'), 'error')
    }
  }

  // 1) 원래 판정 배너가 화면 밖으로 나가면 상단에 한 줄 띠로 따라온다 (IntersectionObserver 로 가시성만 감시)
  // 11-09: ref 대신 상태 — key 로 배너가 다시 그려져도 감시(IO)가 새 요소를 따라가게
  const [bannerEl, setBannerEl] = useState<HTMLDivElement | null>(null)
  const [stuck, setStuck] = useState(false)
  const [detailOpen, setDetailOpen] = useState(false)
  const [callTimeline, setCallTimeline] = useState<HTMLDivElement | null>(null)
  const [callMotion, setCallMotion] = useState(false)
  useEffect(() => {
    if (!callTimeline) return
    let visible = false
    const updateMotion = () => setCallMotion(visible && !document.hidden)
    // 화면 밖이나 다른 탭에서는 대기 표시를 움직이지 않는다.
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      updateMotion()
    })
    observer.observe(callTimeline)
    document.addEventListener('visibilitychange', updateMotion)
    return () => {
      observer.disconnect()
      document.removeEventListener('visibilitychange', updateMotion)
    }
  }, [callTimeline])
  const callId = Number(params.get('call_id'))
  const matches = (c: CallOut) =>
    c.call_id === callId && c.inspection_id === record?.id
  const localCall = data?.calls.find(matches)
  const feedCall = feedCalls.find(matches)
  const linkedCall = feedCall?.completed_at
    ? feedCall
    : localCall?.seen_at
      ? localCall
      : (feedCall ?? localCall)
  // 호출에서 열면 해당 비드를 먼저 보여 주고, 그 뒤엔 관리자가 선택한 비드를 유지한다.
  const [beadPick, setBeadPick] = useState<{
    id: number
    callId: number
    no: number
  } | null>(null)
  const beadNo =
    record && beadPick?.id === record.id && beadPick.callId === callId
      ? beadPick.no
      : (linkedCall?.bead_no ??
        record?.beads.find((b) => b.model !== 'ok')?.no ??
        1)
  const setBeadNo = (no: number) =>
    record && setBeadPick({ id: record.id, callId, no })
  useEffect(() => {
    const el = bannerEl
    if (!el || typeof IntersectionObserver === 'undefined') return
    const io = new IntersectionObserver(([e]) => setStuck(!e.isIntersecting))
    io.observe(el)
    return () => io.disconnect()
  }, [bannerEl])
  // PC와 폰 가로에서 사진 칸의 여백을 빼고 실제 사진 모서리에 표시와 확대 버튼을 붙인다.
  useEffect(() => {
    const el = photoStage.current
    if (!el) return
    const result = el.closest<HTMLElement>('.rs')
    const photoMedia = window.matchMedia(
      '(pointer: fine), (pointer: coarse) and (hover: none) and (orientation: landscape)',
    )
    const clear = () => {
      el.style.removeProperty('--rs-photo-inset-x')
      el.style.removeProperty('--rs-photo-inset-y')
    }
    const update = () => {
      // 확대창도 같은 CSS 폭을 써서 원본 사진 크기나 앱 글자 배율에 따라 틀이 바뀌지 않는다.
      result?.style.setProperty('--rs-stage-width', `${el.clientWidth}px`)
      const image = el.querySelector<HTMLImageElement>('img.in')
      if (!photoMedia.matches || !image?.naturalWidth || !image.naturalHeight) {
        clear()
        return
      }
      const scale = Math.min(
        el.clientWidth / image.naturalWidth,
        el.clientHeight / image.naturalHeight,
      )
      el.style.setProperty(
        '--rs-photo-inset-x',
        `${Math.max(0, (el.clientWidth - image.naturalWidth * scale) / 2)}px`,
      )
      el.style.setProperty(
        '--rs-photo-inset-y',
        `${Math.max(0, (el.clientHeight - image.naturalHeight * scale) / 2)}px`,
      )
    }
    const observer = new ResizeObserver(update)
    observer.observe(el)
    el.addEventListener('load', update, true)
    photoMedia.addEventListener('change', update)
    update()
    return () => {
      observer.disconnect()
      el.removeEventListener('load', update, true)
      photoMedia.removeEventListener('change', update)
      result?.style.removeProperty('--rs-stage-width')
      clear()
    }
  }, [record?.id, beadNo, loadError])
  // 4) TASK 패널·판정 이력·호출에서 ?inspection_id= 로 들어오면 판정 폼으로 맞춘다
  //    단, 화면 안 이동(go)으로 온 경우는 건너뛴다
  const keepTop = Boolean(
    (location.state as { keepTop?: boolean } | null)?.keepTop,
  )
  // 11-09: 판정 도착 시퀀스(design/useArrival) — 화면 안 이동(keepTop)은 제외
  const arriving = useArrival(record?.id, !keepTop)
  useEffect(() => {
    if (!wanted || keepTop) return
    // 11-12: 폰 가로모드에서는 끌어내리지 않고 맨 위부터 보여준다 (웹은 그대로)
    if (
      window.matchMedia(
        '(max-width: 900px) and (pointer: coarse) and (orientation: landscape)',
      ).matches
    ) {
      window.scrollTo(0, 0)
      return
    }
    const target =
      judgePanel.current ?? document.querySelector<HTMLElement>('.rs-final')
    target?.scrollIntoView({ block: 'start' })
  }, [wanted, keepTop, record?.id])

  if (loadError)
    return (
      <section className="rs rs-state" role="alert">
        <p>{loadError}</p>
        <p>서버 연결을 확인한 뒤 새로고침해 주세요.</p>
      </section>
    )
  if (!data)
    return (
      <p className="rs rs-state" role="status">
        분석 결과를 불러오고 있습니다.
      </p>
    )
  if (!record)
    return (
      <section className="rs rs-state" role="alert">
        {wanted
          ? '해당 작업을 찾을 수 없거나 담당 범위에 포함되지 않습니다.'
          : '담당 공정의 판정 기록이 아직 없습니다.'}
      </section>
    )

  const r = record
  const multi = r.beads.length > 1
  const bead = r.beads.find((b) => b.no === beadNo) ?? r.beads[0]
  const top3 = bead.probs.slice(0, 3)
  const headModel = r.memo ? r.st : r.model
  const headText = r.memo ? `최종 판정 · ${r.memo.judge}` : MODEL_LABEL[r.model]
  const knownProcess = data.processes.some((p) => p.process_id === r.processId)
  const thresholdNote = !knownProcess
    ? null
    : thresholds?.[r.processId]
      ? thresholdStatus === 'error'
        ? '점선은 판정 당시 기준 · 기록이 없으면 마지막 조회값'
        : null
      : thresholdStatus === 'error' || thresholdStatus === 'ready'
        ? '설정 조회 실패 · 기록이 없는 기준선은 초기값'
        : '설정 조회 중 · 기록이 없는 기준선은 초기값'
  // 세트 배너 부제: 어느 비드 때문에 결함·보류인지
  const ngBeads = r.beads.filter((b) => b.model === 'ng').map((b) => b.no)
  const holdBeads = r.beads.filter((b) => b.model === 'hold').map((b) => b.no)
  // 번역(domI18n)이 글자 마디 단위라 마디마다 span 으로 나눈다
  const setSub =
    r.model === 'ok' ? (
      <span>{`비드 ${r.beads.length}개 모두 정상`}</span>
    ) : (
      <>
        <span>{`비드 ${r.beads.length}개 중`}</span>{' '}
        {ngBeads.length > 0 && (
          <span>{`결함 ${ngBeads.length}개(${ngBeads.join('·')}번)`}</span>
        )}
        {ngBeads.length > 0 && holdBeads.length > 0 && <span> · </span>}
        {holdBeads.length > 0 && (
          <span>{`보류 ${holdBeads.length}개(${holdBeads.join('·')}번)`}</span>
        )}{' '}
        {r.model === 'ng' && <span>— 하나라도 결함이면 세트 결함</span>}
      </>
    )
  const autoOk = r.model === 'ok' && !r.memo
  const readOnly = !!r.memo && !edit
  const idx = queue.findIndex((q) => q.id === r.id)
  const prev = idx > 0 ? queue[idx - 1] : null
  const next = idx >= 0 ? (queue[idx + 1] ?? null) : (queue[0] ?? null)
  // 세트 단위 이동(11-05): 담당 범위의 판정 목록(최신순)에서 앞뒤 세트. 큐와 무관하게 전부 돈다
  const setIdx = records.findIndex((x) => x.id === r.id)
  const prevSet = setIdx > 0 ? records[setIdx - 1] : null
  const nextSet = setIdx >= 0 ? (records[setIdx + 1] ?? null) : null
  const call = linkedCall ?? r.call
  const activeCallStage = callPending(call) ? (call?.seen_at ? 1 : 0) : -1
  const callState = call
    ? call.completed_at
      ? '처리 완료'
      : call.seen_at
        ? '확인됨'
        : '요청됨'
    : null
  const stages: [string, string | null][] = [
    [
      '요청',
      call
        ? `${callRequester(call, data.users)} · ${kst(call.requested_at).join(' ')}`
        : null,
    ],
    ['확인', call?.seen_at ? `관리자 · ${kst(call.seen_at).join(' ')}` : null],
    [
      '완료',
      call?.completed_at
        ? `${(call.completed_by && data.users[call.completed_by]) || '관리자'} · ${kst(call.completed_at).join(' ')}`
        : null,
    ],
  ]
  const history = [...r.actions].reverse().map((a, i, arr) => {
    const c = parseContent(a.content)
    const before = arr[i + 1] ? parseContent(arr[i + 1].content).judge : null
    return {
      key: a.action_id,
      at: kst(a.performed_at).join(' '),
      by: data.users[a.performed_by] || `#${a.performed_by}`,
      before: before || (i === arr.length - 1 ? AI_LABEL[r.model] : '미판정'),
      after: c.judge || '-',
      reason: c.reason || '동일 판정',
      text: c.text || '(메모 없음)',
    }
  })

  const bar = ([name, v, threshold, over]: DefectProbability) => (
    <div key={name} className={'rs-bar' + (over ? ' over' : '')}>
      <span className="name">{name}</span>
      <div
        className="track"
        style={{ '--rs-threshold': threshold } as CSSProperties}
        role="img"
        aria-label={`기준 ${threshold}% · ${over ? '충족' : '미충족'}`}
      >
        <div className="fill" style={{ width: v + '%' }} />
        <div className="cut" />
        <span className="cut-label" aria-hidden="true">
          {threshold}%
        </span>
      </div>
      <span className="val mono">{v}%</span>
    </div>
  )

  return (
    <section
      className={'rs rs-' + r.model + (arriving ? ' rs-arrive' : '')}
      aria-busy={busy}
    >
      <div
        className={'rs-sticky ' + headModel + (stuck ? ' on' : '')}
        aria-hidden={!stuck}
      >
        <span className="rs-sticky-id mono">{r.code}</span>
        <span className="rs-sticky-where">{r.where}</span>
        <span className="rs-sticky-judge">
          <span className="rs-sticky-dot" />
          {headText}
        </span>
      </div>
      <div className="rs-heading">
        <div>
          <span className="rs-title">분석 결과</span>
          <span className="rs-hid mono">{r.code}</span>
          <span className="rs-hsub">
            {r.where} · {r.date} {r.time}
          </span>
        </div>
        <div>
          <button
            type="button"
            className="rs-know"
            onClick={() =>
              leave('/knowhow?source=' + encodeURIComponent(r.code))
            }
          >
            현장 지식 추가하기
          </button>
        </div>
      </div>

      {multi && (
        <div className={'rs-set ' + headModel} ref={setBannerEl}>
          <div>
            <span className="rs-card-dot" />
            <div>
              <span className="rs-card-title">{headText}</span>
              <span className="rs-set-sub">{setSub}</span>
            </div>
          </div>
          <div className="rs-set-nav" aria-label="전체 작업 탐색">
            <span>전체 작업</span>
            <button
              type="button"
              aria-label="이전 작업"
              title={prevSet ? prevSet.code : undefined}
              disabled={!prevSet}
              onClick={() => prevSet && go(prevSet.id)}
            >
              ←
            </button>
            <button
              type="button"
              aria-label="다음 작업"
              title={nextSet ? nextSet.code : undefined}
              disabled={!nextSet}
              onClick={() => nextSet && go(nextSet.id)}
            >
              →
            </button>
          </div>
        </div>
      )}

      {queue.length > 0 && (
        <div
          className="rs-banner"
          role="button"
          tabIndex={0}
          aria-expanded={needOpen}
          onClick={() => setNeedOpen(!needOpen)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault()
              setNeedOpen(!needOpen)
            }
          }}
        >
          <span>
            {idx >= 0 ? (
              <>
                지금 처리 중 · <b>{r.code}</b>
              </>
            ) : (
              '담당 공정에 처리할 건이 있습니다'
            )}
          </span>
          <span className="ng">
            처리 대기 <b>{queue.length}</b>건
          </span>
          <span className="sp" />
          <button
            type="button"
            disabled={!prev}
            onClick={(e) => {
              e.stopPropagation()
              if (prev) go(prev.id)
            }}
          >
            ← 이전 대기
          </button>
          <span className="sep">|</span>
          <button
            type="button"
            disabled={!next}
            onClick={(e) => {
              e.stopPropagation()
              if (next) go(next.id)
            }}
          >
            다음 대기 →
          </button>
        </div>
      )}
      {queue.length > 0 && needOpen && (
        <section className={'rs-need' + (queue.length ? '' : ' clear')}>
          <div className="rs-need-head">
            <h2>
              확인 필요 작업<strong>{queue.length}</strong>
            </h2>
            <span>
              {manager
                ? '처리되지 않은 관리자 호출'
                : '결함·판단 보류 중 조치가 기록되지 않은 작업'}
            </span>
            <button
              type="button"
              className="rs-need-fold"
              title="접기"
              aria-label="접기"
              onClick={() => setNeedOpen(false)}
            >
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <polyline points="6 15 12 9 18 15" />
              </svg>
            </button>
          </div>
          <div className="rs-need-list">
            {queue.map((q) => (
              <button
                key={q.id}
                type="button"
                className="rs-need-row"
                onClick={() => go(q.id)}
              >
                <span className={'dot ' + q.model} />
                <span className="id">{q.code}</span>
                <span className={'st ' + q.model}>{MODEL_LABEL[q.model]}</span>
                <span className="wh">
                  {q.where} · {q.time} ·{' '}
                  {q.task?.status === 'ACKNOWLEDGED' ? '확인됨' : '새 알림'}
                </span>
                <span className="go" aria-hidden="true">
                  결과 보기 →
                </span>
              </button>
            ))}
          </div>
          <div className="rs-need-more">
            <button
              type="button"
              onClick={() => leave('/history?judge=판정 전')}
            >
              더보기 →
            </button>
          </div>
        </section>
      )}

      <div className="rs-layout">
        <div className="rs-image">
          <div className="rs-stage" ref={photoStage}>
            {bead.image ? (
              // 11-09: 사진 교체 크로스페이드 (design/FadeImage) — 원래 <img src alt />
              <FadeImage
                src={bead.image}
                alt={`${r.code} 비드 ${bead.no} 용접부 이미지`}
                touchZoom
              />
            ) : (
              <>
                <span className="nope">이미지를 불러올 수 없습니다</span>
                <span className="hint">
                  용접부 이미지가 연결되면 여기에 표시됩니다
                </span>
              </>
            )}
            <span className="label">
              {multi ? `비드 ${bead.no} / ${r.beads.length}` : '용접부 이미지'}
            </span>
            <button
              type="button"
              className="rs-zoom"
              aria-label="이미지 확대"
              disabled={!bead.image}
              onClick={() => setZoomOpen(true)}
            >
              <svg
                width="13"
                height="13"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <circle cx="11" cy="11" r="7" />
                <path d="M16 16l5 5" />
              </svg>
            </button>
          </div>
          {multi && (
            <div className="rs-thumbs" role="tablist" aria-label="비드 선택">
              {r.beads.map((b) => (
                <button
                  key={b.no}
                  type="button"
                  role="tab"
                  aria-selected={b.no === bead.no}
                  className={
                    'rs-thumb ' + b.model + (b.no === bead.no ? ' sel' : '')
                  }
                  onClick={() => setBeadNo(b.no)}
                >
                  {b.image && <img src={b.image} alt="" />}
                  <span className="no mono">{b.no}</span>
                  <span className="st">
                    {b.model === 'hold' ? '보류' : MODEL_LABEL[b.model]}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="rs-card">
          <div
            className={'rs-card-head ' + (multi ? bead.model : headModel)}
            ref={multi ? undefined : setBannerEl}
          >
            <div>
              <span className="rs-card-dot" />
              <div>
                <span className="rs-card-title">
                  {multi ? MODEL_LABEL[bead.model] : headText}
                </span>
                {multi && (
                  <span className="rs-set-sub">{`비드 ${bead.no} · 모델 판정`}</span>
                )}
              </div>
            </div>
            <button
              type="button"
              className="rs-btn2"
              onClick={() => setDetailOpen(true)}
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <path d="M1.5 12s4-7 10.5-7 10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z" />
                <circle cx="12" cy="12" r="3" />
              </svg>
              상세 보기
            </button>
          </div>
          <div className="rs-card-body">
            {/* 11-05: 눈금 안내를 머리글 오른쪽으로 (사용자 배치 요청) */}
            <div className="rs-card-headrow">
              <div className="head">표시 기준 충족 {bead.over}종</div>
              {thresholdNote && (
                <div className="rs-cut-note">{thresholdNote}</div>
              )}
            </div>
            {bead.probs.map(bar)}
          </div>
          <div className="rs-card-note">
            {bead.model === 'ok'
              ? '알림 없이 이력 저장 · 사람이 할 일 없음'
              : bead.model === 'ng'
                ? 'AI가 결함으로 판정했습니다.'
                : 'AI가 판정을 보류했습니다. 작업자 확인이 필요합니다.'}
          </div>
          {/* 11-05: 사용자 배치 요청 — 작업자 최종 판정을 오른쪽 열 안내문 아래로 */}
          <section className="rs-final">
            <h2>현재 판정 상태</h2>
            <p>
              AI 분석: <strong>{AI_LABEL[r.model]}</strong>　 /　최종 판정:{' '}
              <strong>{r.memo ? r.memo.judge : '작업자 미판정'}</strong>
            </p>
            {r.memo ? (
              <>
                <p>
                  변경 사유: {r.memo.reason || '기존 기록 · 변경 사유 미기록'}
                </p>
                <p>실제 조치: {r.memo.text}</p>
                <small>
                  {r.memo.by} · {r.memo.at}
                </small>
              </>
            ) : (
              <p className="rs-muted">
                최종 판정을 저장해도 AI 확률과 원래 AI 판정은 유지됩니다.
              </p>
            )}
          </section>
        </div>
      </div>

      {!autoOk && (
        <div
          ref={judgePanel}
          id="result-judgement"
          data-unsaved-region={dirty || undefined}
          className={'rs-judge' + (readOnly ? ' ro' : '')}
          tabIndex={-1}
          role="region"
          aria-labelledby="result-judgement-title"
        >
          <div className="rs-judge-in">
            <div className="rs-jgrp">
              <h2 id="result-judgement-title" className="rs-jlabel">
                {readOnly ? '저장된 최종 판정' : '최종 판정 입력'}
              </h2>
              <div
                className="rs-picks"
                role="group"
                aria-label="작업자 최종 판정"
              >
                {JUDGES.map((j) => (
                  <button
                    key={j}
                    type="button"
                    className={'rs-pick ' + judgeModel(j)}
                    aria-pressed={judge === j}
                    onClick={() => setJudge(j)}
                  >
                    {j}
                  </button>
                ))}
              </div>
            </div>
            <div className="rs-jdivider" />
            <div>
              <div className="rs-jmemo-head">
                <span className="rs-jlabel">조치 메모</span>
                <span className="rs-jcount mono">{memo.length} / 200</span>
              </div>
              <textarea
                className="rs-jmemo"
                maxLength={200}
                value={memo}
                onChange={(e) => setMemo(e.target.value)}
                placeholder="예) 기공 2건 확인. 가스 유량 18 → 20L/min 조정 후 재용접, 재검사 통과. (정식 명칭 사용)"
                aria-label="조치 메모"
              />
              {!readOnly && (
                <VoiceInput
                  disabled={busy}
                  onText={(t) => setMemo(t.slice(0, 200))}
                />
              )}
              <label className="rs-reason">
                판정 변경 사유{' '}
                <small>AI와 다르게 판정하거나 기존 판정을 변경할 때 입력</small>
                <textarea
                  maxLength={500}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="확인한 근거와 판정을 바꾼 이유를 입력하세요."
                />
              </label>
              {!readOnly && (
                <VoiceInput
                  disabled={busy}
                  hint="누른 뒤 말하고 다시 누르면 판정 변경 사유에 받아 적습니다"
                  onText={(t) => setReason(t.slice(0, 500))}
                />
              )}
            </div>
            <div className="rs-jstamp">
              <span>
                대상 {r.code} · {r.where}
              </span>
              <span>
                작성자 {who} · {stampNow()} 자동 기록
              </span>
            </div>
            {formMsg && (
              <p className="rs-judge-msg" role="status" aria-live="polite">
                {formMsg}
              </p>
            )}
          </div>
          <div className="rs-jfoot">
            {readOnly && (
              <span className="rs-jro">
                <button
                  type="button"
                  className="rs-btn"
                  onClick={() => setEdit(true)}
                >
                  조치 기록 수정
                </button>
                <span>저장된 기록</span>
              </span>
            )}
            <button type="button" className="rs-ghost" onClick={cancel}>
              취소
            </button>
            <button type="button" className="rs-btn" onClick={save}>
              저장하기
            </button>
          </div>
        </div>
      )}

      <section className="rs-call">
        <div className="rs-call-head">
          <h2>관리자 호출</h2>
          {call?.reason && <p>{call.reason}</p>}
          {callState && (
            <span className={'rs-badge' + (call?.completed_at ? '' : ' wait')}>
              {callState}
            </span>
          )}
        </div>
        {call ? (
          <div
            className="rs-tl"
            ref={setCallTimeline}
            data-moving={callMotion}
            data-completed={!!call.completed_at}
          >
            {stages.map(([name, v], i) => (
              <div
                key={name}
                aria-current={i === activeCallStage ? 'step' : undefined}
                className={
                  'rs-st' + (v ? ' done' : '') + (i === 2 ? ' last' : '')
                }
              >
                {i < stages.length - 1 && (
                  <span
                    className={
                      'rs-st-connector' + (stages[i + 1][1] ? ' done' : '')
                    }
                    aria-hidden="true"
                  >
                    {i === activeCallStage && (
                      <span className="rs-call-flow">
                        <span className="rs-call-flow-train">
                          {[0, 1, 2, 3, 4].map((dot) => (
                            <span className="rs-call-flow-dot" key={dot} />
                          ))}
                        </span>
                      </span>
                    )}
                  </span>
                )}
                <div className="rs-st-dot" aria-hidden="true">
                  {v && i !== activeCallStage && (
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="currentColor"
                    >
                      <path d="M9 16.17 4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z" />
                    </svg>
                  )}
                </div>
                <strong>{name}</strong>
                <small>{v ?? '대기'}</small>
              </div>
            ))}
          </div>
        ) : (
          <p className="rs-muted">아직 관리자 호출이 없습니다.</p>
        )}
        <div className="rs-call-actions">
          {!call && !manager && (
            <button
              type="button"
              className="rs-call-request"
              onClick={requestCall}
            >
              {/* Google Material Icons · NotificationsActiveOutlined. Apache-2.0: design/material-icons/LICENSE.txt
                  https://github.com/google/material-design-icons/blob/10ecc14790612ca8fd164e3f4ffe9c16fc50d5b7/src/social/notifications_active/materialiconsoutlined/24px.svg */}
              <svg
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="currentColor"
                aria-hidden="true"
                focusable="false"
              >
                <path d="M12 22c1.1 0 2-.9 2-2h-4c0 1.1.9 2 2 2zm6-6v-5c0-3.07-1.63-5.64-4.5-6.32V4c0-.83-.67-1.5-1.5-1.5s-1.5.67-1.5 1.5v.68C7.64 5.36 6 7.92 6 11v5l-2 2v1h16v-1l-2-2zm-2 1H8v-6c0-2.48 1.51-4.5 4-4.5s4 2.02 4 4.5v6zM7.58 4.08L6.15 2.65C3.75 4.48 2.17 7.3 2.03 10.5h2c.15-2.65 1.51-4.97 3.55-6.42zm12.39 6.42h2c-.15-3.2-1.73-6.02-4.12-7.85l-1.42 1.43c2.02 1.45 3.39 3.77 3.54 6.42z" />
              </svg>
              <span>관리자 호출</span>
            </button>
          )}
          {call && callPending(call) && manager && !call.seen_at && (
            <button type="button" onClick={() => seenCall(call.call_id)}>
              호출 확인
            </button>
          )}
        </div>
        <div className="rs-call-note">
          <span className="rs-call-i">i</span>조치 기록 완료와 관리자 호출
          완료는 별도로 관리됩니다.
        </div>
      </section>

      <details className="rs-audit">
        <summary>판정·조치 변경 이력</summary>
        <div className="rs-audit-wrap">
          <table>
            <thead>
              <tr>
                <th>시각 / 판정자</th>
                <th>변경 전 → 후</th>
                <th>사유 / 조치</th>
              </tr>
            </thead>
            <tbody>
              {history.length ? (
                history.map((h) => (
                  <tr key={h.key}>
                    <td>
                      {h.at}
                      <br />
                      {h.by}
                    </td>
                    <td>
                      {h.before} → {h.after}
                    </td>
                    <td>
                      {h.reason}
                      <br />
                      {h.text}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={3}>기록이 없습니다.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </details>

      <section className="rs-recent">
        <div className="rs-recent-head">
          <h2>최근 판정</h2>
          <span>
            <span>최근 5건 · 최신순</span>
            <button type="button" onClick={() => leave('/history')}>
              전체 보기
            </button>
          </span>
        </div>
        <div className="rs-log">
          {records.slice(0, 5).map((x) => {
            const on = x.id === r.id
            const act = actOf(x)
            return (
              <button
                key={x.id}
                type="button"
                className={'rs-card-recent ' + x.st + (on ? ' on' : '')}
                aria-current={on ? 'true' : undefined}
                onClick={() => !on && go(x.id)}
              >
                <span className="dot" />
                <span className="id mono">{x.code}</span>
                <span className="eye">
                  {on ? (
                    '현재'
                  ) : (
                    <svg
                      width="13"
                      height="13"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.7"
                    >
                      <path d="M1.5 12s4-7 10.5-7 10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z" />
                      <circle cx="12" cy="12" r="3" />
                    </svg>
                  )}
                </span>
                <span className="name">{MODEL_LABEL[x.st]}</span>
                <span className={'act ' + (ACT_CLASS[act] || '')}>{act}</span>
                <span className="date mono">{md(x.date)}</span>
                <span className="time mono">{x.time}</span>
              </button>
            )
          })}
        </div>
      </section>

      {zoomOpen && bead.image && (
        <div
          className="rs-ov"
          role="dialog"
          aria-modal="true"
          aria-label="용접부 이미지 확대"
          onClick={() => setZoomOpen(false)}
          onKeyDown={(e) => e.key === 'Escape' && setZoomOpen(false)}
        >
          <div className="rs-ov-box" onClick={(e) => e.stopPropagation()}>
            <span className="rs-ov-label">
              {r.code} · {r.where} · {r.date} {r.time}
            </span>
            <button
              type="button"
              className="rs-ov-close"
              aria-label="닫기"
              autoFocus
              onClick={() => setZoomOpen(false)}
            >
              ×
            </button>
            {/* 11-09: 확대 보기에도 돋보기 렌즈 (design/FadeImage) — 원래 <img src alt /> */}
            <FadeImage
              src={bead.image ?? ''}
              alt={`${r.code} 용접부 이미지 확대`}
              touchZoom
            />
            <span className="rs-ov-hint">
              <span className="rs-ov-hint-desktop">
                ESC 또는 바깥을 눌러 닫습니다
              </span>
              <span className="rs-ov-hint-touch">
                × 버튼이나 창 바깥을 누르면 닫힙니다.
              </span>
            </span>
          </div>
        </div>
      )}
      {detailOpen && (
        <ResultDetail
          r={r}
          bead={bead}
          top3={top3}
          thresholdNote={thresholdNote}
          bar={bar}
          autoOk={autoOk}
          judge={judge}
          setJudge={setJudge}
          memo={memo}
          setMemo={setMemo}
          reason={reason}
          setReason={setReason}
          formMsg={formMsg}
          who={who}
          busy={busy}
          setEdit={setEdit}
          onSave={save}
          onZoom={() => setZoomOpen(true)}
          onClose={() => setDetailOpen(false)}
          similarCount={(k) =>
            records.filter(
              (x) =>
                x.probs.some(([name, , , over]) => name === k && over) &&
                actOf(x) === '조치 완료',
            ).length
          }
          onKnow={() => leave('/knowhow')}
          onSimilar={() => leave('/history')}
        />
      )}
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </section>
  )
}
