// 관리자 설정(/settings). 헤더 ⚙ 에서 이동한다. 작업자는 기존 ⚙ 팝업(SettingsPanel)을 그대로 쓴다.
import { useState } from 'react'
import './OpsPage.css'
import './SettingsPage.css'

type Tab = 'me' | 'view' | 'sound' | 'lang'
const TABS: [Tab, string][] = [
  ['me', '계정'],
  ['view', '화면'],
  ['sound', '알림'],
  ['lang', '작업자 언어'],
]

export default function SettingsPage() {
  const [tab, setTab] = useState<Tab>('me')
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
    </section>
  )
}
