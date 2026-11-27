// 현장 지식(FR-07·FR-09). reference-v43.html 의 #viewKnowledge 를 선언형 React 로 옮기고 /api/knowhow 에 연결했다.
// 서버 계약(KnowhowCreate: title·content·conditions·defect_codes)에 맞춰 화면 항목을 이렇게 담는다.
//   content = 실제 조치, defect_codes = 관련 결함(C01~C09),
//   conditions = { source(연결 작업 W-…), material, thickness, current, voltage, gas, other, situation, judgment, result, caution }
//   + 사진은 11-06 부터 파일 업로드(/api/knowhow/{id}/photos) — 옛 글의 conditions.photos(data URL) 는 읽기만 한다
// 수정·삭제·작성자 이름은 백엔드에 요청한 API(frontend/API_REQUESTS.md)를 쓰며, 서버가 없으면 안내만 띄운다.
import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import {
  createKnowhow,
  deleteKnowhowPhoto,
  uploadKnowhowPhoto,
  deleteKnowhow,
  isUnsupported,
  listInspections,
  listKnowhow,
  listProcesses,
  listUserNames,
  listUsers,
  UNSUPPORTED_MESSAGE,
  updateKnowhow,
  type KnowhowOut,
  type KnowhowText,
} from '../api/inspections'
import { useSession } from '../auth/session'
import { WordList } from '../components/WordList'
import '../components/NoticeText.css'
import { NoticeToast } from '../components/feedback/NoticeToast'
import {
  confirmAsk,
  confirmDiscard,
  useUnsavedGuard,
} from '../components/feedback/useUnsavedGuard'
import { useNotice } from '../components/feedback/useNotice'
import {
  DEFECT_ORDER,
  kst,
  MODEL_LABEL,
  toRecord,
  type Lookup,
  type Record_,
} from './result-model'
import { useSettings } from '../settings/settings'
import './mvp3.css'
import './KnowhowPage.css'

const KO2CODE: Record<string, string> = {
  기공: 'C01',
  스패터: 'C02',
  언더컷: 'C03',
  오버랩: 'C04',
  과볼록: 'C05',
  과용입: 'C06',
  '융합 불량': 'C07',
  용락: 'C08',
  '크레이터 균열': 'C09',
  편용접: 'C11',
}
const CODE2KO = Object.fromEntries(
  Object.entries(KO2CODE).map(([k, v]) => [v, k]),
)
const RESULT_NAMES: Record<string, string> = {
  done: '조치 완료',
  unchecked: '미확인',
  needed: '조치 필요',
  waiting: '관리자 응답 대기',
}
const RESULT_CLASS: Record<string, string> = {
  done: 'mvp3-result-ok',
  unchecked: 'mvp3-result-hold',
  needed: 'mvp3-result-ng',
  waiting: 'mvp3-result-hold',
}
const COND_FIELDS: [string, string, string][] = [
  ['material', '소재', '예: Fe410'],
  ['thickness', '두께', '예: 3 mm'],
  ['current', '전류', '예: 185 A'],
  ['voltage', '전압', '예: 21 V'],
  ['gas', '가스', '예: 20 L/min'],
  ['other', '기타 조건', ''],
]
const blankForm = () => ({
  linked: false,
  source: '',
  title: '',
  defects: [] as string[],
  material: '',
  thickness: '',
  current: '',
  voltage: '',
  gas: '',
  other: '',
  situation: '',
  judgment: '',
  action: '',
  result: '',
  caution: '',
  photos: [] as PhotoItem[],
})
/** 폼의 사진 한 장 — 서버에 있는 것(photo_id)·새로 고른 것(blob)·옛 글의 data URL(둘 다 없음, 저장하면 빠짐) */
type PhotoItem = { src: string; photo_id?: number; blob?: Blob }
type Form = ReturnType<typeof blankForm> & {
  editId?: number
  authorId?: number
}
// 올린 사진은 긴 변 1024px JPEG 로 줄여 conditions 에 담는다 (원본을 그대로 넣으면 글 한 건이 수 MB 가 된다)
const PHOTO_MAX = 1024
const PHOTO_LIMIT = 5
// 서버 photos(11-06) 가 있으면 그것, 없으면 예전 글의 conditions.photos / photo(data URL)
function photosOf(k: KnowhowOut): string[] {
  if (k.photos?.length) return k.photos.map((x) => x.url)
  const c = k.conditions ?? {}
  if (c.photos)
    try {
      return JSON.parse(c.photos) as string[]
    } catch {
      return []
    }
  return c.photo ? [c.photo] : []
}
function shrinkPhoto(file: File) {
  return new Promise<PhotoItem>((resolve, reject) => {
    const url = URL.createObjectURL(file)
    const img = new Image()
    img.onload = () => {
      const k = Math.min(1, PHOTO_MAX / Math.max(img.width, img.height))
      const c = document.createElement('canvas')
      c.width = Math.round(img.width * k)
      c.height = Math.round(img.height * k)
      c.getContext('2d')!.drawImage(img, 0, 0, c.width, c.height)
      URL.revokeObjectURL(url)
      c.toBlob(
        (blob) =>
          blob
            ? resolve({ src: URL.createObjectURL(blob), blob })
            : reject(new Error('이미지를 읽지 못했습니다.')),
        'image/jpeg',
        0.85,
      )
    }
    img.onerror = () => {
      URL.revokeObjectURL(url)
      reject(new Error('이미지를 읽지 못했습니다.'))
    }
    img.src = url
  })
}
const NO_RECORDS: Record_[] = []

export default function KnowhowPage() {
  const { user } = useSession(),
    { language } = useSettings(),
    navigate = useNavigate(),
    [params] = useSearchParams()
  const manager = user?.role === 'MANAGER'
  const [data, setData] = useState<{
    items: KnowhowOut[]
    records: Record_[]
    users: Record<number, { no: string; name: string; role?: string }>
  } | null>(null)
  const [loadError, setLoadError] = useState('')
  const [notice, setNotice] = useNotice()
  useEffect(() => {
    if (!user) return
    const c = new AbortController()
    ;(async () => {
      try {
        const [items, inspections, processes] = await Promise.all([
          listKnowhow(c.signal),
          listInspections(c.signal),
          listProcesses(c.signal),
        ])
        const users: Record<
          number,
          { no: string; name: string; role?: string }
        > = {
          [user.user_id]: {
            no: user.login_id,
            name: user.name,
            role: user.role,
          },
        }
        // 이름 목록(요청 중) → 없으면 관리자만 /api/users
        try {
          for (const u of await listUserNames(c.signal))
            users[u.user_id] = { no: u.login_id, name: u.name, role: u.role }
        } catch (e) {
          if (!isUnsupported(e)) throw e
          if (manager)
            for (const u of await listUsers(c.signal))
              users[u.user_id] = { no: u.login_id, name: u.name, role: u.role }
        }
        const look: Lookup = { processes: {}, users: {}, tasks: {}, calls: {} }
        for (const p of processes) look.processes[p.process_id] = p
        setData({
          items,
          records: inspections.map((x) => toRecord(x, look)),
          users,
        })
      } catch (e) {
        if (!c.signal.aborted)
          setLoadError(
            e instanceof Error ? e.message : '현장 지식을 불러오지 못했습니다.',
          )
      }
    })()
    return () => c.abort()
  }, [user, manager])

  const items = data?.items ?? []
  const records = data ? data.records : NO_RECORDS
  const recordOf = (k: KnowhowOut) =>
    k.conditions?.source
      ? records.find((r) => r.code === k.conditions!.source)
      : undefined
  const authorOf = (k: KnowhowOut) =>
    data?.users[k.author_id] ??
    (k.author_name
      ? { no: `#${k.author_id}`, name: k.author_name }
      : { no: `#${k.author_id}`, name: `#${k.author_id}` })
  const canEdit = (k: KnowhowOut) => manager || k.author_id === user?.user_id
  // 공지(NoticeText)와 같은 방식 — 작성 언어와 다른 언어로 볼 때만 번역을 크게, 원문을 작게 보여 준다
  const trOf = (k: KnowhowOut, f: keyof KnowhowText) =>
    language !== (k.source_lang ?? 'ko')
      ? k.translations?.[language]?.[f]?.trim() || ''
      : ''
  const textBlock = (k: KnowhowOut, f: keyof KnowhowText, orig?: string) => {
    if (!orig) return <p>기록 없음</p>
    const tr = trOf(k, f)
    if (!tr) return <p translate="no">{orig}</p>
    return (
      <div className="nt">
        <p className="nt-tr" lang={language} translate="no">
          {tr}
        </p>
        <p className="nt-orig">
          <span className="nt-orig-label">원문</span>{' '}
          <span lang={k.source_lang ?? 'ko'} translate="no">
            {orig}
          </span>
        </p>
      </div>
    )
  }
  const defectsOf = (k: KnowhowOut) =>
    (k.defect_codes ?? [])
      .filter((c) => c !== 'C10')
      .map((c) => CODE2KO[c] ?? c)
  const placeOf = (k: KnowhowOut) => recordOf(k)?.where ?? '공정 공통'

  // ── 필터·선택 ──
  const [query, setQuery] = useState(''),
    [defect, setDefect] = useState('전체'),
    [place, setPlace] = useState('전체'),
    [author, setAuthor] = useState('전체')
  const [selectedId, setSelectedId] = useState<number | null>(null)
  // 상세보기에서 크게 보는 사진 번호 — 다른 글을 열면 첫 장으로 돌아간다
  const [shown, setShown] = useState({ id: null as number | null, i: 0 })
  const shownIdx = shown.id === selectedId ? shown.i : 0
  // 분석 결과의 「현장 지식 추가하기」로 들어오면 그 작업이 연결된 등록 폼을 바로 연다
  const prelinked = params.get('source') ?? ''
  const [form, setForm] = useState<Form | null>(() =>
    prelinked ? { ...blankForm(), linked: true, source: prelinked } : null,
  )
  const [busy, setBusy] = useState(false)
  const [base, setBase] = useState(() => JSON.stringify(form))
  const dirty = form !== null && JSON.stringify(form) !== base
  const formRef = useRef<HTMLFormElement>(null)
  useUnsavedGuard(dirty, submit)
  function openForm(f: Form) {
    setForm(f)
    setBase(JSON.stringify(f))
  }
  const formOf = (k: KnowhowOut): Form => {
    const c = k.conditions ?? {}
    return {
      editId: k.knowhow_id,
      authorId: k.author_id,
      linked: !!c.source,
      source: c.source ?? '',
      title: k.title ?? '',
      defects: defectsOf(k),
      material: c.material ?? '',
      thickness: c.thickness ?? '',
      current: c.current ?? '',
      voltage: c.voltage ?? '',
      gas: c.gas ?? '',
      other: c.other ?? '',
      situation: c.situation ?? '',
      judgment: c.judgment ?? '',
      action: k.content,
      result: c.result ?? '',
      caution: c.caution ?? '',
      photos: k.photos?.length
        ? k.photos.map((x) => ({ src: x.url, photo_id: x.photo_id }))
        : photosOf(k).map((src) => ({ src })),
    }
  }
  async function remove(k: KnowhowOut) {
    if (!window.confirm((k.title || '(제목 없음)') + ' 항목을 삭제할까요?'))
      return
    try {
      await deleteKnowhow(k.knowhow_id)
      setData((d) =>
        d
          ? {
              ...d,
              items: d.items.filter((x) => x.knowhow_id !== k.knowhow_id),
            }
          : d,
      )
      setNotice('삭제했습니다.', 'success')
    } catch (err) {
      setNotice(
        isUnsupported(err)
          ? UNSUPPORTED_MESSAGE
          : err instanceof Error
            ? err.message
            : '삭제하지 못했습니다.',
        isUnsupported(err) ? 'warning' : 'error',
      )
    }
  }

  const places = useMemo(
    () => [
      '전체',
      '공정 공통',
      ...[...new Set(records.map((r) => r.where))].sort(),
    ],
    [records],
  )
  const authors = useMemo(() => {
    const m = new Map<number, string>()
    for (const k of items) m.set(k.author_id, authorOf(k).name)
    return [...m.entries()]
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [items, data])
  const list = items.filter((k) => {
    const hay = [
      k.title,
      k.conditions?.source,
      authorOf(k).name,
      k.content,
      k.conditions?.situation,
      k.conditions?.judgment,
      k.conditions?.caution,
    ]
      .join(' ')
      .toLowerCase()
    return (
      (!query || hay.includes(query.toLowerCase())) &&
      (defect === '전체' || defectsOf(k).includes(defect)) &&
      (place === '전체' || placeOf(k) === place) &&
      (author === '전체' || String(k.author_id) === author)
    )
  })
  const selected =
    list.find((k) => k.knowhow_id === selectedId) ?? list[0] ?? null
  const existingAuthor = items.find((k) => k.knowhow_id === form?.editId)
  const authorChoices = Object.entries(data?.users ?? {})
    .filter(
      ([id, u]) =>
        Number(id) === user?.user_id ||
        u.role === 'MANAGER' ||
        Number(id) === existingAuthor?.author_id,
    )
    .sort(([, a], [, b]) => a.name.localeCompare(b.name, 'ko'))
  if (
    existingAuthor &&
    !authorChoices.some(([id]) => Number(id) === existingAuthor.author_id)
  )
    authorChoices.push([
      String(existingAuthor.author_id),
      authorOf(existingAuthor),
    ])

  async function submit(e?: FormEvent): Promise<boolean> {
    e?.preventDefault()
    if (!e && formRef.current && !formRef.current.reportValidity()) return false
    if (!form || !user || busy) return false
    if (form.linked && !form.source) {
      setNotice('연결할 작업을 선택해 주세요.', 'warning')
      return false
    }
    if (!RESULT_NAMES[form.result]) {
      setNotice('조치 결과를 선택해 주세요.', 'warning')
      return false
    }
    if (!form.title.trim() || !form.action.trim()) {
      setNotice('제목과 실제 조치 내용을 입력해 주세요.', 'warning')
      return false
    }
    const conditions: Record<string, string> = {}
    const put = (k: string, v: string) => {
      if (v.trim()) conditions[k] = v.trim()
    }
    if (form.linked) put('source', form.source)
    for (const [key] of COND_FIELDS) put(key, form[key as keyof Form] as string)
    put('situation', form.situation)
    put('judgment', form.judgment)
    put('result', form.result)
    put('caution', form.caution)
    const authorId = form.authorId ?? user.user_id
    const keep = new Set(
      form.photos.map((x) => x.photo_id).filter((x) => x !== undefined),
    )
    const changesPhotos =
      form.photos.some((x) => x.blob) ||
      (existingAuthor?.photos ?? []).some((x) => !keep.has(x.photo_id))
    // 작성자를 넘기면 작업자의 사진 수정 권한도 사라지므로 사진부터 저장한다.
    const deferAuthor = !manager && authorId !== user.user_id && changesPhotos
    const remember = (saved: KnowhowOut) => {
      setData((d) =>
        d
          ? {
              ...d,
              items: d.items.some((x) => x.knowhow_id === saved.knowhow_id)
                ? d.items.map((x) =>
                    x.knowhow_id === saved.knowhow_id ? saved : x,
                  )
                : [saved, ...d.items],
            }
          : d,
      )
      // 일부 단계만 성공해도 재시도는 같은 글에서 이어간다.
      setForm((cur) => (cur ? { ...cur, editId: saved.knowhow_id } : cur))
    }
    setBusy(true)
    try {
      const input = {
        title: form.title.trim(),
        content: form.action.trim(),
        conditions,
        defect_codes: form.defects.map((d) => KO2CODE[d]).filter(Boolean),
        ...(!deferAuthor && { author_id: authorId }),
      }
      let created = form.editId
        ? await updateKnowhow(form.editId, input)
        : await createKnowhow(input)
      remember(created)
      // 사진: 새로 고른 것은 올리고, 빠진 서버 사진은 지운다 (옛 data URL 사진은 저장하면 빠진다)
      for (const old of created.photos ?? [])
        if (!keep.has(old.photo_id)) {
          await deleteKnowhowPhoto(created.knowhow_id, old.photo_id)
          created = {
            ...created,
            photos: (created.photos ?? []).filter(
              (x) => x.photo_id !== old.photo_id,
            ),
          }
          remember(created)
        }
      const photos = (created.photos ?? []).filter((x) => keep.has(x.photo_id))
      const formPhotos = [...form.photos]
      for (const [i, x] of form.photos.entries())
        if (x.blob) {
          const photo = await uploadKnowhowPhoto(
            created.knowhow_id,
            x.blob,
            `photo-${i + 1}.jpg`,
          )
          photos.push(photo)
          formPhotos[i] = { src: photo.url, photo_id: photo.photo_id }
          setForm((cur) => (cur ? { ...cur, photos: [...formPhotos] } : cur))
          remember({ ...created, photos: [...photos] })
        }
      created = { ...created, photos }
      if (deferAuthor)
        created = await updateKnowhow(created.knowhow_id, {
          ...input,
          author_id: authorId,
        })
      remember(created)
      if (created.author_id !== authorId)
        throw new Error(
          '선택한 작성자가 저장되지 않았습니다. 관리자에게 문의해 주세요.',
        )
      setQuery('')
      setDefect('전체')
      setPlace('전체')
      setAuthor('전체')
      setSelectedId(created.knowhow_id)
      setForm(null)
      setNotice('현장 지식을 저장했습니다.', 'success')
      return true
    } catch (err) {
      setNotice(
        isUnsupported(err)
          ? UNSUPPORTED_MESSAGE
          : err instanceof Error
            ? err.message
            : '저장하지 못했습니다.',
        isUnsupported(err) ? 'warning' : 'error',
      )
      return false
    } finally {
      setBusy(false)
    }
  }
  const open = async (r: Record_) => {
    if (await confirmDiscard(dirty, submit))
      navigate('/result?inspection_id=' + encodeURIComponent(r.code))
  }

  if (loadError)
    return (
      <section className="mvp3-view is-on kh-state" role="alert">
        <p>{loadError}</p>
        <p>서버 연결을 확인한 뒤 새로고침해 주세요.</p>
      </section>
    )
  if (!data)
    return (
      <p className="mvp3-view is-on kh-state" role="status">
        현장 지식을 불러오고 있습니다.
      </p>
    )

  // 상세보기 사진 칸: 카드 아래 썸네일(photoThumbs)을 누르면 큰 사진이 바뀐다
  const photoBox = (photos: string[], alt: string) => {
    const i = Math.min(shownIdx, photos.length - 1)
    return (
      <div className="mvp3-image-placeholder">
        <img src={photos[i]} alt={`${alt} ${i + 1}`} />
      </div>
    )
  }
  const photoThumbs = (photos: string[]) => {
    if (photos.length < 2) return null
    const i = Math.min(shownIdx, photos.length - 1)
    return (
      <div className="kh-photo-thumbs">
        {photos.map((src, j) => (
          <button
            type="button"
            key={j}
            className={j === i ? 'on' : undefined}
            aria-label={`사진 ${j + 1} 크게 보기`}
            onClick={() => setShown({ id: selectedId, i: j })}
          >
            <img src={src} alt="" />
          </button>
        ))}
      </div>
    )
  }

  // photos: 직접 올린 현장 사진이 있으면 작업 이미지 대신 보여 준다.
  // gallery: 상세보기에서는 고른 사진, 작성 폼 미리보기에서는 첫 장만
  const recordCard = (
    r: Record_,
    id: string,
    photos: string[] = [],
    gallery = false,
  ) => (
    <div className="mvp3-record-card">
      {gallery && photos.length ? (
        photoBox(photos, `${r.code} 현장 사진`)
      ) : (
        <div className="mvp3-image-placeholder">
          {photos.length > 1 && (
            <span className="kh-photo-count">사진 {photos.length}장</span>
          )}
          {photos.length ? (
            <img src={photos[0]} alt={`${r.code} 현장 사진`} />
          ) : r.image ? (
            <img src={r.image} alt={`${r.code} 용접부 이미지`} />
          ) : (
            <span>이미지 없음</span>
          )}
        </div>
      )}
      <div>
        <dl>
          <dt>작업 ID</dt>
          <dd>{r.code}</dd>
          <dt>일시</dt>
          <dd>
            {r.date} {r.time}
          </dd>
          <dt>공정</dt>
          <dd>{r.where}</dd>
          <dt>판정</dt>
          <dd>{r.memo ? `최종 ${r.memo.judge}` : MODEL_LABEL[r.model]}</dd>
          <dt>결함</dt>
          <dd>
            <WordList
              words={r.probs.filter(([, , , over]) => over).map(([n]) => n)}
              sep=", "
              empty="없음"
            />
          </dd>
        </dl>
        <div className="mvp3-row end" style={{ marginTop: 12 }}>
          <button
            type="button"
            className="mvp3-btn"
            id={id}
            onClick={() => open(r)}
          >
            작업 상세보기
          </button>
        </div>
      </div>
    </div>
  )
  const formRecord = form?.linked
    ? records.find((r) => r.code === form.source)
    : undefined

  return (
    <section id="viewKnowledge" className="mvp3-view is-on">
      <header className="mvp3-page-head">
        <div>
          <h1>현장 지식</h1>
          <p>
            숙련자의 판단 기준, 조치 경험과 현장 상황을 기록하고 공유합니다.
          </p>
        </div>
        <button
          type="button"
          className="mvp3-btn primary"
          disabled={busy}
          onClick={async () => {
            if (await confirmDiscard(dirty, submit)) openForm(blankForm())
          }}
        >
          + 현장 지식 등록
        </button>
      </header>
      <div className="mvp3-filter">
        <label>
          검색
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="제목, 작업 ID, 작성자, 조치 내용"
          />
        </label>
        <label>
          관련 결함
          <select value={defect} onChange={(e) => setDefect(e.target.value)}>
            {['전체', ...DEFECT_ORDER].map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
        <label>
          공정
          <select value={place} onChange={(e) => setPlace(e.target.value)}>
            {places.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>
        <label>
          작성자
          <select value={author} onChange={(e) => setAuthor(e.target.value)}>
            <option value="전체">전체</option>
            {authors.map(([id, name]) => (
              <option key={id} value={id}>
                {name} · {data.users[id]?.no ?? `#${id}`}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="mvp3-knowledge-layout">
        <aside className="mvp3-panel">
          <div className="mvp3-section-title">
            <h2>축적된 현장 지식</h2>
            <span className="mvp3-muted">{list.length}건</span>
          </div>
          <div className="mvp3-k-list">
            {list.length ? (
              list.map((k) => (
                <button
                  key={k.knowhow_id}
                  type="button"
                  className="mvp3-k-item"
                  aria-pressed={!form && k.knowhow_id === selected?.knowhow_id}
                  onClick={async () => {
                    if (!(await confirmDiscard(dirty, submit))) return
                    setSelectedId(k.knowhow_id)
                    setForm(null)
                  }}
                >
                  {k.title ? (
                    <strong translate="no">
                      {trOf(k, 'title') || k.title}
                    </strong>
                  ) : (
                    <strong>(제목 없음)</strong>
                  )}
                  <span>
                    <WordList words={defectsOf(k)} sep=", " empty="일반" /> ·{' '}
                    {placeOf(k)}
                    <br />
                    {authorOf(k).name} · {kst(k.created_at).join(' ')}
                  </span>
                </button>
              ))
            ) : (
              <div className="mvp3-empty" style={{ padding: '36px 10px' }}>
                조건에 맞는 현장 지식이 없습니다.
              </div>
            )}
          </div>
        </aside>
        <article className="mvp3-panel mvp3-k-detail">
          {form ? (
            <>
              <div className="mvp3-k-head">
                <div>
                  <h2>{form.editId ? '현장 지식 수정' : '현장 지식 등록'}</h2>
                  <div className="mvp3-k-meta">
                    확인 가능한 조건만 입력하세요.
                  </div>
                </div>
              </div>
              <form
                ref={formRef}
                data-unsaved-region={dirty || undefined}
                style={{ marginTop: 18 }}
                onSubmit={submit}
              >
                <div className="kh-author">
                  <label>
                    등록 작성자
                    <select
                      value={form.authorId ?? user?.user_id ?? ''}
                      disabled={busy}
                      aria-describedby={
                        !manager &&
                        form.authorId &&
                        form.authorId !== user?.user_id
                          ? 'kh-author-help'
                          : undefined
                      }
                      onChange={(e) =>
                        setForm({ ...form, authorId: Number(e.target.value) })
                      }
                    >
                      {authorChoices.map(([id, u]) => (
                        <option key={id} value={id}>
                          {u.name} · {u.no}
                          {Number(id) === user?.user_id ? ' (나)' : ''}
                        </option>
                      ))}
                    </select>
                  </label>
                  {!manager &&
                    form.authorId !== undefined &&
                    form.authorId !== user?.user_id && (
                      <span id="kh-author-help" className="mvp3-muted">
                        관리자를 작성자로 선택하면 저장 후 수정은 관리자만 할 수
                        있습니다.
                      </span>
                    )}
                </div>
                <div className="mvp3-radio-row">
                  <label>
                    <input
                      type="radio"
                      name="rtype"
                      checked={form.linked}
                      onChange={() => setForm({ ...form, linked: true })}
                    />{' '}
                    특정 용접건과 연결
                  </label>
                  <label>
                    <input
                      type="radio"
                      name="rtype"
                      checked={!form.linked}
                      onChange={() =>
                        setForm({ ...form, linked: false, source: '' })
                      }
                    />{' '}
                    현장 환경 지식
                  </label>
                </div>
                {form.linked && (
                  <div>
                    <label style={{ marginBottom: 12 }}>
                      관련 작업
                      <select
                        value={form.source}
                        onChange={(e) =>
                          setForm({ ...form, source: e.target.value })
                        }
                      >
                        <option value="">작업 선택</option>
                        {records.map((r) => (
                          <option key={r.id} value={r.code}>
                            {r.code} · {r.where} ·{' '}
                            {r.memo
                              ? `최종 ${r.memo.judge}`
                              : MODEL_LABEL[r.model]}
                          </option>
                        ))}
                      </select>
                    </label>
                    <div style={{ marginBottom: 16 }}>
                      {formRecord ? (
                        recordCard(
                          formRecord,
                          'kh-form-record',
                          form.photos.map((x) => x.src),
                        )
                      ) : (
                        <p className="mvp3-muted">
                          작업을 선택하면 이미지와 판정 정보를 확인할 수
                          있습니다.
                        </p>
                      )}
                    </div>
                  </div>
                )}
                <div className="kh-photo">
                  <span>
                    현장 사진 ({form.photos.length}/{PHOTO_LIMIT})
                  </span>
                  {form.photos.length > 0 && (
                    <div className="kh-photo-list">
                      {form.photos.map((p, i) => (
                        <div className="kh-photo-item" key={i}>
                          <img src={p.src} alt={`올린 현장 사진 ${i + 1}`} />
                          <button
                            type="button"
                            className="kh-photo-remove"
                            disabled={busy}
                            aria-label={`사진 ${i + 1} 빼기`}
                            onClick={() =>
                              setForm({
                                ...form,
                                photos: form.photos.filter((_, j) => j !== i),
                              })
                            }
                          >
                            ×
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                  {form.photos.length < PHOTO_LIMIT && (
                    <label className="kh-photo-drop">
                      <input
                        type="file"
                        accept="image/*"
                        multiple
                        disabled={busy}
                        onChange={async (e) => {
                          const files = Array.from(e.target.files ?? [])
                          e.target.value = ''
                          if (!files.length) return
                          const room = PHOTO_LIMIT - form.photos.length
                          try {
                            const added = await Promise.all(
                              files.slice(0, room).map(shrinkPhoto),
                            )
                            setForm((cur) =>
                              cur
                                ? {
                                    ...cur,
                                    photos: [...cur.photos, ...added].slice(
                                      0,
                                      PHOTO_LIMIT,
                                    ),
                                  }
                                : cur,
                            )
                            if (files.length > room)
                              setNotice(
                                `사진은 ${PHOTO_LIMIT}장까지라 ${files.length - room}장은 빠졌습니다.`,
                                'warning',
                              )
                          } catch (err) {
                            setNotice(
                              err instanceof Error
                                ? err.message
                                : '이미지를 읽지 못했습니다.',
                              'error',
                            )
                          }
                        }}
                      />
                      + 사진 올리기
                      <small>
                        직접 찍은 현장·용접부 사진을 {PHOTO_LIMIT}장까지 올릴 수
                        있습니다. 조치 전·후를 같이 올리면 비교하기 좋습니다.
                      </small>
                    </label>
                  )}
                </div>
                <div className="mvp3-k-form-grid">
                  <label className="full">
                    제목 *
                    <input
                      required
                      maxLength={100}
                      value={form.title}
                      onChange={(e) =>
                        setForm({ ...form, title: e.target.value })
                      }
                      placeholder="어떤 상황에서 도움이 되는 경험인가요?"
                    />
                  </label>
                  <div
                    className="full kh-defects"
                    role="group"
                    aria-label="관련 결함"
                  >
                    관련 결함
                    <div className="mvp3-row" style={{ padding: '9px 0' }}>
                      {DEFECT_ORDER.map((d) => (
                        <label key={d} className="kh-check">
                          <input
                            type="checkbox"
                            checked={form.defects.includes(d)}
                            onChange={(e) =>
                              setForm({
                                ...form,
                                defects: e.target.checked
                                  ? [...form.defects, d]
                                  : form.defects.filter((x) => x !== d),
                              })
                            }
                          />{' '}
                          {d}
                        </label>
                      ))}
                    </div>
                  </div>
                  {COND_FIELDS.map(([key, label, ph]) => (
                    <label key={key}>
                      {label}
                      <input
                        value={form[key as keyof Form] as string}
                        onChange={(e) =>
                          setForm({ ...form, [key]: e.target.value })
                        }
                        placeholder={ph}
                      />
                    </label>
                  ))}
                  <label className="full">
                    현장 상황
                    <textarea
                      value={form.situation}
                      onChange={(e) =>
                        setForm({ ...form, situation: e.target.value })
                      }
                      placeholder="당시 작업 상태나 주변 상황"
                    />
                  </label>
                  <label className="full">
                    판단 / 확인 내용
                    <textarea
                      value={form.judgment}
                      onChange={(e) =>
                        setForm({ ...form, judgment: e.target.value })
                      }
                      placeholder="확인한 원인 후보나 판단 근거"
                    />
                  </label>
                  <label className="full">
                    실제 조치 *
                    <textarea
                      required
                      value={form.action}
                      onChange={(e) =>
                        setForm({ ...form, action: e.target.value })
                      }
                      placeholder="실제로 수행한 조치를 작성하세요."
                    />
                  </label>
                  <label>
                    조치 결과
                    <select
                      required
                      value={form.result}
                      onChange={(e) =>
                        setForm({ ...form, result: e.target.value })
                      }
                    >
                      <option value="" disabled>
                        조치 결과 선택
                      </option>
                      {Object.entries(RESULT_NAMES).map(([v, n]) => (
                        <option key={v} value={v}>
                          {n}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="span2">
                    다음 작업자 주의사항
                    <textarea
                      value={form.caution}
                      onChange={(e) =>
                        setForm({ ...form, caution: e.target.value })
                      }
                      placeholder="같은 상황에서 다음 작업자가 확인할 점"
                    />
                  </label>
                </div>
                <div className="mvp3-row end" style={{ marginTop: 18 }}>
                  <button
                    type="button"
                    className="mvp3-btn"
                    disabled={busy}
                    onClick={async () => {
                      if (
                        !dirty ||
                        (await confirmAsk(
                          form.editId
                            ? '현장 지식 수정을 취소할까요?'
                            : '현장 지식 등록을 취소할까요?',
                          form.editId
                            ? { cancel: '계속 수정', confirm: '수정 취소' }
                            : { cancel: '계속 작성', confirm: '등록 취소' },
                          form.editId
                            ? '변경한 내용은 저장되지 않습니다.\n기존에 등록된 현장 지식은 그대로 유지됩니다.'
                            : '작성한 내용은 저장되지 않고 사라집니다.\n새 현장 지식은 등록되지 않습니다.',
                        ))
                      )
                        setForm(null)
                    }}
                  >
                    취소
                  </button>
                  <button
                    type="submit"
                    className="mvp3-btn primary"
                    disabled={busy}
                  >
                    현장 지식 저장
                  </button>
                </div>
              </form>
            </>
          ) : selected ? (
            (() => {
              const k = selected,
                r = recordOf(k),
                a = authorOf(k),
                c = k.conditions ?? {},
                photos = photosOf(k)
              const conditions =
                [
                  c.material && `소재 ${c.material}`,
                  c.thickness && `두께 ${c.thickness}`,
                  c.current && `전류 ${c.current}`,
                  c.voltage && `전압 ${c.voltage}`,
                  c.gas && `가스 ${c.gas}`,
                  c.other && (trOf(k, 'other') || c.other),
                ]
                  .filter(Boolean)
                  .join(' · ') || '기록된 작업 조건 없음'
              return (
                <>
                  <div className="mvp3-k-head">
                    <div>
                      {k.title ? (
                        <h2 translate="no">{trOf(k, 'title') || k.title}</h2>
                      ) : (
                        <h2>(제목 없음)</h2>
                      )}
                      {k.title && trOf(k, 'title') && (
                        <p className="nt-orig">
                          <span className="nt-orig-label">원문</span>{' '}
                          <span lang={k.source_lang ?? 'ko'} translate="no">
                            {k.title}
                          </span>
                        </p>
                      )}
                      <div className="mvp3-k-meta">
                        K-{k.knowhow_id} · 작성자 {a.name} ({a.no}) ·{' '}
                        {kst(k.created_at).join(' ')}
                      </div>
                    </div>
                    {canEdit(k) && (
                      <div className="mvp3-row">
                        <button
                          type="button"
                          className="mvp3-btn"
                          onClick={async () => {
                            if (await confirmDiscard(dirty, submit))
                              openForm(formOf(k))
                          }}
                        >
                          수정
                        </button>
                        <button
                          type="button"
                          className="mvp3-btn danger"
                          onClick={() => remove(k)}
                        >
                          삭제
                        </button>
                      </div>
                    )}
                  </div>
                  {r ? (
                    recordCard(r, 'kh-record', photos, true)
                  ) : photos.length ? (
                    <div className="mvp3-record-card">
                      {photoBox(photos, `${k.title || '현장 지식'} 현장 사진`)}
                      <div className="kh-record-info">
                        <dl>
                          <dt>구분</dt>
                          <dd>현장 환경 지식</dd>
                          <dt>일시</dt>
                          <dd>{kst(k.created_at).join(' ')}</dd>
                          <dt>공정</dt>
                          <dd>{placeOf(k)}</dd>
                          <dt>결함</dt>
                          <dd>
                            <WordList
                              words={defectsOf(k)}
                              sep=", "
                              empty="미지정"
                            />
                          </dd>
                        </dl>
                        <p className="mvp3-muted">
                          연결된 작업이 없어 작업 상세로 이동할 수 없습니다.
                        </p>
                      </div>
                    </div>
                  ) : (
                    <p className="mvp3-muted" style={{ margin: '18px 0' }}>
                      특정 용접건과 연결되지 않은 현장 환경 지식입니다.
                    </p>
                  )}
                  {photoThumbs(photos)}
                  <div className="mvp3-k-block">
                    <h3>관련 결함</h3>
                    <p>
                      <WordList words={defectsOf(k)} sep=", " empty="미지정" />
                    </p>
                  </div>
                  <div className="mvp3-k-block">
                    <h3>작업 조건</h3>
                    <p>{conditions}</p>
                  </div>
                  <div className="mvp3-k-block">
                    <h3>현장 상황</h3>
                    {textBlock(k, 'situation', c.situation)}
                  </div>
                  <div className="mvp3-k-block">
                    <h3>판단 / 확인 내용</h3>
                    {textBlock(k, 'judgment', c.judgment)}
                  </div>
                  <div className="mvp3-k-block">
                    <h3>실제 조치</h3>
                    {textBlock(k, 'content', k.content)}
                  </div>
                  <div className="mvp3-k-block">
                    <h3>조치 결과</h3>
                    <span
                      className={
                        'mvp3-result-chip ' +
                        (RESULT_CLASS[c.result] || 'mvp3-result-hold')
                      }
                    >
                      {RESULT_NAMES[c.result] || '결과 미기록'}
                    </span>
                  </div>
                  <div className="mvp3-k-block">
                    <h3>다음 작업자 주의사항</h3>
                    {textBlock(k, 'caution', c.caution)}
                  </div>
                </>
              )
            })()
          ) : (
            <div className="mvp3-empty">
              왼쪽에서 현장 지식을 선택해 주세요.
            </div>
          )}
        </article>
      </div>
      <NoticeToast notice={notice} onClose={() => setNotice('')} />
    </section>
  )
}
