// 관리자 설정(/settings). 헤더 ⚙ 에서 이동한다. 작업자는 기존 ⚙ 팝업(SettingsPanel)을 그대로 쓴다.
import { useState, type FormEvent, type ReactNode } from 'react'
import { useSearchParams } from 'react-router'
import { changePassword, isUnsupported, updateMe } from '../api/inspections'
import { useSession } from '../auth/session'
import { playAlert } from '../settings/alertSound'
import {
  getWorkerLanguages,
  saveWorkerLanguage,
  type WorkerLanguage,
} from '../settings/workerLanguages'
import {
  LANGUAGES,
  LANGUAGE_EN,
  LANGUAGE_LABEL,
  languageName,
  updateSettings,
  useSettings,
  type FontSize,
  type Language,
  type Theme,
} from '../settings/settings'
import './OpsPage.css'
import './SettingsPage.css'

type Tab = 'me' | 'view' | 'sound' | 'lang'
const TABS: [Tab, string][] = [
  ['me', '계정'],
  ['view', '화면'],
  ['sound', '알림'],
  ['lang', '작업자 언어'],
]

function Row({
  title,
  hint,
  off,
  children,
}: {
  title: string
  hint?: string
  off?: boolean
  children: ReactNode
}) {
  return (
    <div className="st-row" data-off={off || undefined}>
      <div>
        <div className="st-row-title">{title}</div>
        {hint && <div className="st-hint">{hint}</div>}
      </div>
      <div className="st-ctrl">{children}</div>
    </div>
  )
}

function Pick<T extends string>({
  value,
  options,
  onChange,
}: {
  value: T
  options: [T, ReactNode][]
  onChange: (v: T) => void
}) {
  return (
    <>
      {options.map(([k, label]) => (
        <button
          key={k}
          type="button"
          aria-pressed={value === k}
          onClick={() => onChange(k)}
        >
          {label}
        </button>
      ))}
    </>
  )
}

// 현지어 + 흐린 영어 이름
function LangName({ k }: { k: Language }) {
  return (
    <span translate="no">
      {LANGUAGE_LABEL[k]}
      {LANGUAGE_EN[k] && <span className="st-lang-en">{LANGUAGE_EN[k]}</span>}
    </span>
  )
}

function Card({
  title,
  hint,
  aside,
  children,
}: {
  title: string
  hint?: string
  aside?: ReactNode
  children: ReactNode
}) {
  return (
    <div className="st-card">
      <div className="st-card-head">
        <h2>{title}</h2>
        {hint && <span className="st-hint">{hint}</span>}
        {aside}
      </div>
      {children}
    </div>
  )
}

export default function SettingsPage() {
  // 근무자 관리의 '작업자 언어 설정' 버튼은 ?tab=lang 으로 들어온다
  const [params] = useSearchParams()
  const [tab, setTab] = useState<Tab>(() =>
    params.get('tab') === 'lang' ? 'lang' : 'me',
  )
  const { user } = useSession()
  const settings = useSettings()
  const [langNote, setLangNote] = useState('')
  const [workers, setWorkers] = useState(getWorkerLanguages)
  const [editing, setEditing] = useState<WorkerLanguage | null>(null)
  const [saved, setSaved] = useState('')
  const [pw, setPw] = useState<{
    cur: string
    next: string
    again: string
  } | null>(null)
  const [pwNote, setPwNote] = useState('')
  const [pwBusy, setPwBusy] = useState(false)

  // 최소 1개는 남긴다. 기본 언어를 빼면 남은 것 중 첫 번째가 기본이 된다
  function toggleAllow(k: Language) {
    if (!editing) return
    const has = editing.allow.includes(k)
    if (has && editing.allow.length === 1) return
    const allow = LANGUAGES.filter((x) =>
      x === k ? !has : editing.allow.includes(x),
    )
    setEditing({
      ...editing,
      allow,
      def: allow.includes(editing.def) ? editing.def : allow[0],
    })
  }

  function saveWorker() {
    if (!editing) return
    setWorkers(saveWorkerLanguage(editing))
    setSaved(`✓ ${editing.name} 저장됐어요`)
    setEditing(null)
    setTimeout(() => setSaved(''), 2000)
  }

  // SettingsPanel 과 같은 방식 — 이 브라우저에 저장하고 계정 저장을 시도한다
  async function changeLanguage(language: Language) {
    updateSettings({ language })
    setLangNote('')
    try {
      await updateMe({ language })
      setLangNote('계정에 저장했어요')
    } catch (e) {
      setLangNote(
        isUnsupported(e)
          ? '이 브라우저에 저장했어요. 계정 저장은 서버 반영 뒤에 돼요'
          : '이 브라우저에만 저장했어요',
      )
    }
  }

  // 서버 길이 제한(4~128자)에 맞춘다. 서버에 API 가 없으면 안내만
  async function submitPassword(e: FormEvent) {
    e.preventDefault()
    if (!pw) return
    if (pw.next.length < 4)
      return setPwNote('새 비밀번호는 4자 이상이어야 해요')
    if (pw.next !== pw.again) return setPwNote('새 비밀번호 확인이 달라요')
    if (pw.next === pw.cur)
      return setPwNote('지금 비밀번호와 다르게 정해 주세요')
    setPwBusy(true)
    try {
      await changePassword({ current_password: pw.cur, new_password: pw.next })
      setPw(null)
      setPwNote('✓ 비밀번호를 바꿨어요')
    } catch (err) {
      setPwNote(
        isUnsupported(err)
          ? '비밀번호 변경은 서버 반영 뒤에 돼요'
          : err instanceof Error
            ? err.message
            : '바꾸지 못했어요',
      )
    } finally {
      setPwBusy(false)
    }
  }

  return (
    <section className="st-page">
      <h1>설정</h1>
      <p className="st-hint">작업자별 허용 언어와 계정·화면·알림을 관리해요</p>
      <div className="st-tabs" role="tablist">
        {TABS.map(([k, label]) => (
          <button
            key={k}
            type="button"
            role="tab"
            className="st-tab"
            aria-selected={tab === k}
            onClick={() => setTab(k)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'me' && user && (
        <Card title="계정">
          <dl className="st-info">
            <div>
              <dt>사번</dt>
              <dd className="mono">{user.login_id}</dd>
            </div>
            <div>
              <dt>이름</dt>
              <dd>{user.name}</dd>
            </div>
            <div>
              <dt>역할</dt>
              <dd>{user.role === 'MANAGER' ? '관리자' : '작업자'}</dd>
            </div>
            <div>
              <dt>담당</dt>
              <dd>전체 라인 · 전체 공정</dd>
            </div>
            <div>
              <dt>교대</dt>
              <dd>-</dd>
            </div>
          </dl>
          {pw ? (
            // 왼쪽 제목·설명은 그대로, 변경 버튼 있던 자리부터 라벨 달린 입력칸
            <form
              className="st-row st-pw"
              onSubmit={(e) => void submitPassword(e)}
            >
              <div>
                <div className="st-row-title">비밀번호</div>
                <div className="st-hint">
                  주기적으로 변경해 계정을 안전하게 보호하세요
                </div>
              </div>
              <div className="st-pw-fields">
                <label>
                  현재 비밀번호
                  <input
                    type="password"
                    autoComplete="current-password"
                    value={pw.cur}
                    onChange={(e) => setPw({ ...pw, cur: e.target.value })}
                  />
                </label>
                <label>
                  새 비밀번호
                  <input
                    type="password"
                    autoComplete="new-password"
                    value={pw.next}
                    onChange={(e) => setPw({ ...pw, next: e.target.value })}
                  />
                </label>
                <span className="st-hint">4자 이상 입력해 주세요.</span>
                <label>
                  새 비밀번호 확인
                  <input
                    type="password"
                    autoComplete="new-password"
                    value={pw.again}
                    onChange={(e) => setPw({ ...pw, again: e.target.value })}
                  />
                </label>
                {pwNote && (
                  <p className="st-pw-note" role="alert">
                    {pwNote}
                  </p>
                )}
                <div className="st-pw-foot">
                  <button type="button" onClick={() => setPw(null)}>
                    취소
                  </button>
                  <button
                    type="submit"
                    className="st-primary"
                    disabled={pwBusy}
                  >
                    저장
                  </button>
                </div>
              </div>
            </form>
          ) : (
            <Row
              title="비밀번호"
              hint={pwNote || '주기적으로 변경해 계정을 안전하게 보호하세요'}
            >
              <button
                type="button"
                className="st-pw-btn"
                onClick={() => {
                  setPw({ cur: '', next: '', again: '' })
                  setPwNote('')
                }}
              >
                변경
              </button>
            </Row>
          )}
        </Card>
      )}

      {tab === 'view' && (
        <Card title="화면">
          <Row title="테마" hint="다크가 기본이에요">
            <Pick<Theme>
              value={settings.theme}
              options={[
                ['dark', '다크'],
                ['light', '라이트'],
              ]}
              onChange={(theme) => updateSettings({ theme })}
            />
          </Row>
          <Row
            title="언어"
            hint={langNote || '관리자는 6개 언어 모두 선택 가능'}
          >
            <Pick<Language>
              value={settings.language}
              options={LANGUAGES.map((k) => [k, <LangName key={k} k={k} />])}
              onChange={(k) => void changeLanguage(k)}
            />
          </Row>
          <Row title="글자 크기" hint="모니터가 멀면 크게">
            <Pick<FontSize>
              value={settings.fontSize}
              options={[
                ['small', '작게'],
                ['normal', '보통'],
                ['large', '크게'],
              ]}
              onChange={(fontSize) => updateSettings({ fontSize })}
            />
          </Row>
        </Card>
      )}

      {tab === 'sound' && (
        <Card title="알림" hint="새 결과·관리자 호출 소리">
          <Row title="알림 소리" hint="끄면 아래 소리가 전부 꺼져요">
            <button
              type="button"
              role="switch"
              className="st-switch"
              aria-checked={settings.sound}
              aria-label="알림 소리"
              onClick={() => updateSettings({ sound: !settings.sound })}
            />
          </Row>
          <Row title="소리 1 · 새 결과 도착" off={!settings.sound}>
            <button
              type="button"
              disabled={!settings.sound}
              onClick={() => playAlert('alert')}
            >
              ▶ 미리 듣기
            </button>
          </Row>
          <Row title="소리 2 · 관리자 호출" off={!settings.sound}>
            <button
              type="button"
              disabled={!settings.sound}
              onClick={() => playAlert('alert')}
            >
              ▶ 미리 듣기
            </button>
          </Row>
        </Card>
      )}
      {tab === 'lang' && (
        <Card
          title="작업자 언어"
          hint="작업자 ⚙ 팝업에는 허용한 언어만 보여요"
          aside={saved && <span className="st-saved">{saved}</span>}
        >
          <table className="mentor-table">
            <thead>
              <tr>
                <th>사번</th>
                <th>이름</th>
                <th>담당</th>
                <th>허용 언어</th>
                <th>기본 언어</th>
                <th>수정</th>
              </tr>
            </thead>
            <tbody>
              {workers.map((w) =>
                editing?.login_id === w.login_id ? (
                  <tr key={w.login_id} className="st-edit">
                    <td className="mono">{w.login_id}</td>
                    <td>{w.name}</td>
                    <td>
                      {w.line} {w.proc}
                    </td>
                    <td>
                      {LANGUAGES.map((k) => (
                        <label key={k}>
                          <input
                            type="checkbox"
                            checked={editing.allow.includes(k)}
                            onChange={() => toggleAllow(k)}
                          />
                          <LangName k={k} />
                        </label>
                      ))}
                      <div className="st-hint">
                        최소 1개 · 기본 언어를 빼면 첫 번째로 바뀌어요
                      </div>
                    </td>
                    <td>
                      <select
                        aria-label="기본 언어"
                        value={editing.def}
                        onChange={(e) =>
                          setEditing({
                            ...editing,
                            def: e.target.value as Language,
                          })
                        }
                      >
                        {editing.allow.map((k) => (
                          <option key={k} value={k} translate="no">
                            {languageName(k)}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <div className="st-ctrl">
                        <button type="button" onClick={() => setEditing(null)}>
                          취소
                        </button>
                        <button
                          type="button"
                          className="st-primary"
                          onClick={saveWorker}
                        >
                          저장
                        </button>
                      </div>
                    </td>
                  </tr>
                ) : (
                  <tr key={w.login_id}>
                    <td className="mono">{w.login_id}</td>
                    <td>{w.name}</td>
                    <td>
                      {w.line} {w.proc}
                    </td>
                    <td>
                      {w.allow.map((k) => (
                        <span key={k} className="st-chip">
                          <LangName k={k} />
                        </span>
                      ))}
                    </td>
                    <td>
                      <LangName k={w.def} />
                    </td>
                    <td>
                      <button
                        type="button"
                        disabled={editing !== null}
                        onClick={() => setEditing(w)}
                      >
                        수정
                      </button>
                    </td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </Card>
      )}
    </section>
  )
}
