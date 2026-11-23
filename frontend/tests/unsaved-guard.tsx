import { StrictMode, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Route, Routes, useLocation } from 'react-router'
import {
  useUnsavedGuard,
  useUnsavedLogout,
} from '../src/components/feedback/useUnsavedGuard'

export function Form({ report = false }: { report?: boolean }) {
  const [text, setText] = useState('')
  const [saved, setSaved] = useState('')
  const [fail, setFail] = useState(false)
  const [saves, setSaves] = useState(0)
  const location = useLocation()
  const save = async () => {
    setSaves((n) => n + 1)
    await new Promise((resolve) => setTimeout(resolve, 100))
    if (fail) return false
    setSaved(text)
    return true
  }
  useUnsavedGuard(!report && text !== saved, save)
  useUnsavedLogout(report && text !== saved, save)
  return (
    <main>
      <h1>
        {location.pathname.endsWith('report')
          ? '보고서 기존 정책'
          : '메모 작성'}
      </h1>
      <label>
        메모
        <input
          aria-label="메모"
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      </label>
      <label>
        <input
          type="checkbox"
          checked={fail}
          onChange={(e) => setFail(e.target.checked)}
        />
        저장 실패
      </label>
      <button onClick={save}>직접 저장</button>
      <p>
        저장 횟수: {saves} / 저장 내용: {saved}
      </p>
      <Link to="/tests/unsaved-guard.html/other">다른 화면</Link>
      <Link to="/tests/unsaved-guard.html/report">보고서 화면</Link>
    </main>
  )
}
export function App() {
  const where = useLocation()
  return (
    <>
      <p>
        현재: {where.pathname} / 기록 위치: {history.state?.idx} / 기록 수:{' '}
        {history.length}
      </p>
      <nav>
        <Link to="/tests/unsaved-guard.html">검사 시작</Link>
        <button onClick={() => history.back()}>브라우저 뒤로</button>
        <button onClick={() => history.forward()}>브라우저 앞으로</button>
        <button onClick={() => history.go(-2)}>두 칸 뒤로</button>
      </nav>
      <Routes>
        <Route
          path="/tests/unsaved-guard.html"
          element={
            <Link to="/tests/unsaved-guard.html/edit">작성 화면 열기</Link>
          }
        />
        <Route path="/tests/unsaved-guard.html/edit" element={<Form />} />
        <Route
          path="/tests/unsaved-guard.html/report"
          element={<Form key="report" report />}
        />
        <Route
          path="*"
          element={
            <>
              <h1>다른 화면 도착</h1>
              <Link to="/tests/unsaved-guard.html/edit">작성 화면 열기</Link>
            </>
          }
        />
      </Routes>
    </>
  )
}
const root =
  import.meta.hot?.data.root ?? createRoot(document.getElementById('root')!)
if (import.meta.hot) import.meta.hot.data.root = root
root.render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
)
