import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { useSession } from '../auth/session'
import { usePreview } from './PreviewContext'
import { isPreview } from './data'
import { ReferenceView } from './ReferenceView'
import { renderReference } from './renderReference'

export default function AnalysisPage() {
  const preview = usePreview(),
    { user } = useSession(),
    [params] = useSearchParams(),
    navigate = useNavigate()
  const [modals, setModals] = useState<string[]>([]),
    [img, setImg] = useState(1),
    [tab, setTab] = useState('img'),
    [probs, setProbs] = useState(false),
    [needOpen, setNeedOpen] = useState(false),
    [edit, setEdit] = useState(false),
    [memo, setMemo] = useState<string | undefined>(),
    [judge, setJudge] = useState<string | undefined>(),
    [notice, setNotice] = useState('')
  const account = preview.data?.users.find((u) => u.no === user?.login_id)
  const rows =
    preview.data?.records.filter(
      (r) =>
        account?.role === 'admin' ||
        account?.scope?.[r.line[0]]?.includes(r.proc),
    ) ?? []
  const pending = rows
    .filter((r) =>
      account?.role === 'admin'
        ? r.callAdmin && !r.callAdmin.completed
        : r.model !== 'ok' && !r.memo,
    )
    .sort((a, b) => a.id.localeCompare(b.id))
  const record =
    rows.find((r) => r.id === params.get('inspection_id')) ??
    (params.has('inspection_id')
      ? undefined
      : account?.role === 'admin'
        ? rows[0]
        : (pending[0] ?? rows[0]))
  const dirty =
    (memo !== undefined &&
      memo !==
        (record?.memo?.text === '(메모 없음)'
          ? ''
          : (record?.memo?.text ?? ''))) ||
    (judge !== undefined && judge !== record?.memo?.judge)
  useEffect(() => {
    if (!dirty) return
    const prevent = (e: BeforeUnloadEvent) => e.preventDefault()
    const check = (e: MouseEvent) => {
      if (
        e.target instanceof Element &&
        e.target.closest('a[href],#logoutBtn,.back-button') &&
        !confirm('작성 중인 조치 기록이 있습니다. 입력을 되돌릴까요?')
      ) {
        e.preventDefault()
        e.stopImmediatePropagation()
      }
    }
    document.addEventListener('click', check, true)
    window.addEventListener('beforeunload', prevent)
    return () => {
      window.removeEventListener('beforeunload', prevent)
      document.removeEventListener('click', check, true)
    }
  }, [dirty])
  const html = useMemo(
    () =>
      preview.data && account && record
        ? renderReference('analysis', {
            records: preview.data.records,
            defects: preview.data.defects,
            user: account,
            id: record.id,
            modals,
            img,
            tab,
            probs,
            needOpen,
            edit,
            memo,
            judge,
          })
        : '',
    [
      preview.data,
      account,
      record,
      modals,
      img,
      tab,
      probs,
      needOpen,
      edit,
      memo,
      judge,
    ],
  )
  if (!isPreview())
    return (
      <p role="status">분석 결과의 실제 데이터 연결을 준비하고 있습니다.</p>
    )
  if (!preview.data)
    return (
      <p role="status">{preview.error || '분석 결과를 불러오고 있습니다.'}</p>
    )
  if (!record)
    return (
      <p role="alert">
        해당 작업을 찾을 수 없거나 담당 범위에 포함되지 않습니다.
      </p>
    )
  const who = `${user?.login_id} ${user?.name}`,
    stamp = () =>
      new Date()
        .toLocaleString('sv-SE', { timeZone: 'Asia/Seoul' })
        .slice(0, 16)
  function open(id: string) {
    setModals((m) => [...m.filter((x) => x !== id), id])
  }
  function reset() {
    setMemo(undefined)
    setJudge(undefined)
    setEdit(false)
    setProbs(false)
    setImg(1)
    setModals([])
    setNotice('')
  }
  function go(id: string) {
    if (dirty && !confirm('작성 중인 조치 기록이 있습니다. 입력을 되돌릴까요?'))
      return
    reset()
    navigate('/result?inspection_id=' + encodeURIComponent(id))
    window.scrollTo(0, 0)
  }
  function save() {
    const verdict = judge ?? record!.memo?.judge
    if (!verdict) {
      setNotice('판정 결과를 먼저 선택하세요')
      return
    }
    preview.updateRecord(record!.id, {
      memo: {
        judge: verdict,
        at: stamp(),
        by: who,
        text: (memo ?? record!.memo?.text) || '(메모 없음)',
      },
      st: verdict === '정상' ? 'ok' : verdict === '결함' ? 'ng' : 'hold',
      read: true,
    })
    setEdit(false)
    setMemo(undefined)
    setJudge(undefined)
    setNotice('저장됨')
    if (!edit && pending[0]?.id === record!.id) {
      const next = pending.find((r) => r.id !== record!.id)
      if (next) {
        navigate('/result?inspection_id=' + next.id)
        setNotice('저장됨 · 다음 대기 건 ' + next.id + '으로 이동')
      }
    }
  }
  return (
    <>
      <ReferenceView
        html={html}
        onChange={(e) => {
          const t = e.target as HTMLInputElement
          if (t.id === 'jMemo' || t.id === 'dMemoTa') setMemo(t.value)
        }}
        onKeyDown={(e) => {
          if (e.key === 'Escape') setModals((m) => m.slice(0, -1))
        }}
        onClick={(e) => {
          const t = e.target as Element
          if (t.closest('[data-close]')) {
            setModals((m) => m.slice(0, -1))
            return
          }
          const next = t.closest<HTMLElement>('[data-go]')
          if (next) {
            go(next.dataset.go!)
            return
          }
          const image = t.closest<HTMLElement>('[data-img]')
          if (image) {
            setImg(Number(image.dataset.img))
            return
          }
          const channel = t.closest<HTMLElement>('[data-dtab]')
          if (channel) {
            setTab(channel.dataset.dtab!)
            return
          }
          const pick = t.closest('.pickbtn')
          if (pick) {
            if (!pick.closest('.ro')) setJudge(pick.textContent?.trim())
            return
          }
          if (t.closest('#zoom,#dZoom')) {
            open('ovImage')
            return
          }
          if (t.closest('#needMore')) {
            navigate('/history?judge=판정 전')
            return
          }
          if (t.closest('#needFold')) {
            setNeedOpen(false)
            return
          }
          if (t.closest('#qBanner')) {
            setNeedOpen(!needOpen)
            return
          }
          if (t.closest('#logAll')) {
            navigate('/history')
            return
          }
          if (t.closest('#jSave')) {
            if (!record.memo || edit) save()
            return
          }
          if (t.closest('#jCancel')) {
            if (
              !dirty ||
              confirm('작성 중인 조치 기록이 있습니다. 입력을 되돌릴까요?')
            )
              reset()
            return
          }
          const action = t.closest<HTMLElement>('[data-act]')?.dataset.act
          if (action === 'detail') {
            setEdit(false)
            open('ovDetail')
          }
          if (action === 'dedit') {
            if (edit) save()
            else setEdit(true)
          }
          if (action === 'probs') setProbs(!probs)
          if (action === 'judge') {
            setModals([])
            setEdit(true)
          }
          if (action === 'call' && !record.callAdmin) {
            preview.updateRecord(record.id, {
              callAdmin: { by: who, at: stamp() },
            })
            setNotice('관리자에게 호출을 보냈습니다 · ' + record.id)
          }
        }}
      />
      {notice && (
        <div
          className="alert show"
          role="status"
          style={{
            position: 'fixed',
            bottom: 24,
            left: '50%',
            transform: 'translateX(-50%)',
            padding: '12px 24px',
            background: 'var(--surface)',
            border: '1px solid var(--border)',
            zIndex: 150,
          }}
          onClick={() => setNotice('')}
        >
          {notice}
        </div>
      )}
    </>
  )
}
