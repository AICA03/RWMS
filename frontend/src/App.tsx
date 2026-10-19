import { lazy, Suspense, useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import RequireAuth from './auth/RequireAuth'
import { homePath, refreshSession, useSession } from './auth/session'
import AppLayout from './layouts/AppLayout'
import LoginPage from './pages/LoginPage'
import AdminDashboard from './v82/AdminDashboard'
import { PreviewProvider } from './v82/PreviewContext'
import './v82/v82.css'
import AnalysisPage from './v82/AnalysisPage'
import HistoryPage from './v82/HistoryPage'
import WorkerDashboard from './v82/WorkerDashboard'
import WorkersPage from './v82/WorkersPage'
import { KnowhowPage, DocumentsPage } from './v82/StageThree'
const FinalHtmlScreen = lazy(() => import('./final-html/FinalHtmlScreen'))

const PrototypePreview = lazy(() => import('./prototype/PrototypePreview'))

// 로그인 뒤에는 FinalHtmlScreen 이 먼저 잡으므로 아래 React 화면들은 미리보기 비교용으로만 남는다
function DashboardByRole() {
  const { user } = useSession()
  return user?.role === 'MANAGER' ? <AdminDashboard /> : <WorkerDashboard />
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
  // 로그인 뒤에는 미리보기·실제 모드 모두 최종 HTML 화면이다 (2026-10-13 백엔드 연결).
  // 실제 모드는 FinalHtmlScreen 이 api-bridge 로 판정·계정을 백엔드에서 읽는다.
  if (user)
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
          <Route path="result" element={<AnalysisPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="knowhow" element={<KnowhowPage />} />
          <Route path="dashboard" element={<DashboardByRole />} />
          <Route element={<RequireAuth managerOnly />}>
            <Route path="workers" element={<WorkersPage />} />
            <Route path="reports" element={<DocumentsPage kind="quality" />} />
            <Route
              path="handover"
              element={<DocumentsPage kind="handover" />}
            />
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
    <BrowserRouter>
      <PreviewProvider>
        <SessionRoutes />
      </PreviewProvider>
    </BrowserRouter>
  )
}
