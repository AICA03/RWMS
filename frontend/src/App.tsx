import { lazy, Suspense, useEffect } from 'react'
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
} from 'react-router'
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

// 로그인 뒤에는 FinalHtmlScreen 이 먼저 잡으므로 아래 React 화면들은 미리보기 비교용으로만 남는다
function DashboardByRole() {
  const { user } = useSession()
  return user?.role === 'MANAGER' ? <DashboardPage /> : <WorkerDashboardPage />
}
function Home() {
  const { user } = useSession()
  return <Navigate to={user ? homePath(user) : '/login'} replace />
}
// 실제 모드에서 React 가 맡는 경로. 7개 화면 전환이 끝났고(10-22), '/'·'/login' 도 React 가 맡아야
// 로그인된 채 /login 을 열었을 때 최종 HTML 화면이 아니라 홈으로 보낸다 (10-22: 빈 데이터로 HTML 이 깨지던 문제).
const reactPaths = [
  '/',
  '/login',
  '/dashboard',
  '/result',
  '/history',
  '/workers',
  '/knowhow',
  '/reports',
  '/operations',
  // 설정 페이지는 10-27 에 없앴다 — React 가 받아 404 화면을 보여 주려고 남겨 둔다
  '/settings',
]
const isReactPath = (path: string) => reactPaths.includes(path)
function SessionRoutes() {
  const { phase, message, user } = useSession(),
    location = useLocation()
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
  // 로그인 뒤에는 최종 HTML 화면(FinalHtmlScreen)이 기본이다 (2026-10-13 백엔드 연결).
  // 실제 모드는 FinalHtmlScreen 이 api-bridge 로 판정·계정을 백엔드에서 읽는다.
  // 다만 선언형 React 전환이 끝난 경로(reactPaths)는 실제 모드에서 React 화면이 맡는다 (2026-10-19).
  // 미리보기 모드는 시연 흐름을 위해 전부 최종 HTML 화면으로 둔다.
  if (user && !(!isPreview() && isReactPath(location.pathname)))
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
