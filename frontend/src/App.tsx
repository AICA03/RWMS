import { lazy, Suspense, useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import RequireAuth from './auth/RequireAuth'
import { homePath, refreshSession, useSession } from './auth/session'
import AppLayout from './layouts/AppLayout'
import LoginPage from './pages/LoginPage'
import { PreviewProvider } from './v82/PreviewContext'
import './v82/v82.css'
import ResultPage from './pages/ResultPage'
import HistoryPage from './pages/HistoryPage'
import DashboardPage from './pages/DashboardPage'
import WorkerDashboardPage from './pages/WorkerDashboardPage'
import WorkersPage from './pages/WorkersPage'
import { DocumentsPage } from './v82/StageThree'
import ReportsPage from './pages/ReportsPage'
import KnowhowPage from './pages/KnowhowPage'
import OpsPage from './pages/OpsPage'
// 분석 결과 재설계 덮어쓰기 (2026-11-09) — 롤백: 이 두 줄 + src/design/result.css 삭제
import './design/result.css'
import './design/arrival.css'
import './design/reveal'
import { isPreview } from './v82/data'
const FinalHtmlScreen = lazy(() => import('./final-html/FinalHtmlScreen'))

const PrototypePreview = lazy(() => import('./prototype/PrototypePreview'))

function DashboardByRole() {
  const { user } = useSession()
  return user?.role === 'MANAGER' ? <DashboardPage /> : <WorkerDashboardPage />
}
function Home() {
  const { user } = useSession()
  return <Navigate to={user ? homePath(user) : '/login'} replace />
}
function SessionRoutes() {
  const { phase, message, user } = useSession()
  useEffect(() => {
    void refreshSession()
  }, [])
  if (phase === 'checking')
    return (
      <main className="session-state" role="status">
        로그인 상태를 확인하고 있습니다.
      </main>
    )
  if (phase === 'error')
    return (
      <main className="session-state">
        <h1>서버 연결을 확인해 주세요</h1>
        <p role="alert">{message}</p>
        <button type="button" onClick={() => void refreshSession()}>
          다시 시도
        </button>
      </main>
    )
  // 미리보기 모드는 시연 흐름을 위해 로그인 뒤 전부 최종 HTML 화면(FinalHtmlScreen)으로 둔다.
  // 실제 모드는 모든 경로를 React 가 맡는다 (11-19 QA 1번) — 전에는 정해 둔 경로 목록과 글자가
  // 정확히 같지 않은 주소(/result/ · /Result · /handover 등)가 옛 HTML 화면으로 빠져 실제 서버로 동작했다.
  // 이제 모르는 주소는 아래 React 404 로 간다.
  if (user && isPreview())
    return (
      <Suspense fallback={<p role="status">화면을 불러오고 있습니다.</p>}>
        <FinalHtmlScreen />
      </Suspense>
    )
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route index element={<Home />} />
          <Route path="result" element={<ResultPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="knowhow" element={<KnowhowPage />} />
          <Route path="dashboard" element={<DashboardByRole />} />
          <Route element={<RequireAuth managerOnly />}>
            <Route path="workers" element={<WorkersPage />} />
            <Route path="operations" element={<OpsPage />} />
            <Route
              path="reports"
              element={
                isPreview() ? <DocumentsPage kind="quality" /> : <ReportsPage />
              }
            />
            {/* 인수인계 미리보기 화면은 가짜 데이터라 미리보기 모드에만 둔다.
                실제 모드의 인수인계는 보고서 화면(/reports) 안에 있고, /handover 는 404 (11-19 QA 1번) */}
            {isPreview() && (
              <Route
                path="handover"
                element={<DocumentsPage kind="handover" />}
              />
            )}
          </Route>
          <Route
            path="*"
            element={
              <section className="page-placeholder">
                <h1>페이지를 찾을 수 없습니다</h1>
                <a href="/">첫 화면으로 이동</a>
              </section>
            }
          />
        </Route>
      </Route>
    </Routes>
  )
}
export default function App() {
  if (window.location.pathname === '/prototype-v43') {
    return (
      <Suspense fallback={<p role="status">화면을 불러오고 있습니다.</p>}>
        <PrototypePreview />
      </Suspense>
    )
  }
  return (
    <>
      <BrowserRouter>
        <PreviewProvider>
          <SessionRoutes />
        </PreviewProvider>
      </BrowserRouter>
      {/* 폰 세로 모드 안내 — 가로 전용 (11-13). 보이는 조건은 design/result.css 맨 끝 */}
      <div className="rotate-notice" role="alert">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <rect x="7" y="2" width="10" height="20" rx="2" />
          <path d="M11 18.5h2" />
        </svg>
        <p>핸드폰을 가로로 돌려주세요</p>
      </div>
    </>
  )
}
