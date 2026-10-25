// 관리자 설정(/settings). 헤더 ⚙ 에서 이동한다. 작업자는 기존 ⚙ 팝업(SettingsPanel)을 그대로 쓴다.
import { useState, type ReactNode } from 'react'
import { isUnsupported, updateMe } from '../api/inspections'
import { useSession } from '../auth/session'
import { playAlert } from '../settings/alertSound'
import {
  LANGUAGES,
  LANGUAGE_LABEL,
  updateSettings,
  useSettings,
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

function Card({
  title,
  hint,
  children,
}: {
  title: string
  hint?: string
  children: ReactNode
}) {
  return (
    <div className="st-card">
      <div className="st-card-head">
        <h2>{title}</h2>
        {hint && <span className="st-hint">{hint}</span>}
      </div>
      {children}
    </div>
  )
}

export default function SettingsPage() {
  const [tab, setTab] = useState<Tab>('me')
  const { user } = useSession()
  const settings = useSettings()
  const [langNote, setLangNote] = useState('')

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
          <p className="st-hint">
            바뀐 정보는 관리자에게 요청하세요 (여기서는 볼 수만 있음)
          </p>
          <Row title="비밀번호" hint="주기적으로 바꿔 주세요">
            {/* 비밀번호 변경 API 가 아직 없다 */}
            <button type="button" disabled title="준비 중">
              비밀번호 변경
            </button>
          </Row>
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
              options={LANGUAGES.map((k) => [k, LANGUAGE_LABEL[k]])}
              onChange={(k) => void changeLanguage(k)}
            />
          </Row>
        </Card>
      )}

      {tab === 'sound' && (
        <Card title="알림" hint="새 결과·관리자 호출 소리">
          <Row title="알림 소리" hint="끄면 아래 소리가 모두 울리지 않아요">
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
              onClick={() => playAlert('ok')}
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
    </section>
  )
}
