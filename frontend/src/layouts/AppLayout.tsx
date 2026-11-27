import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import { canUseDemo, logout, useSession } from '../auth/session'
import { usePreview } from '../v82/previewState'
import { DemoArrival } from '../v82/DemoArrival'
import { DemoControls } from '../components/DemoControls'
import { ScrollTop } from '../components/ScrollTop'
import { StageThreeProvider } from '../v82/StageThree'
import { isPreview } from '../v82/data'
import { Notifications } from '../v82/Notifications'
import { TaskPanel } from '../pages/TaskPanel'
import { useTaskFeed } from '../pages/taskFeed'
import { SettingsPanel } from '../components/SettingsPanel'
import { HandoffSummary } from '../components/HandoffSummary'
import { BrandMark } from '../design/BrandMark'
import { NoticeBanner } from '../components/NoticeBanner'
import { AdminCallPopup } from '../components/AdminCallPopup'
import { callRequester } from '../pages/result-model'

export default function AppLayout() {
  const { user } = useSession(),
    navigate = useNavigate(),
    location = useLocation(),
    preview = usePreview()
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [notifying, setNotifying] = useState(false)
  const [handoffOpen, setHandoffOpen] = useState(false)
  const manager = user?.role === 'MANAGER'
  // 일반 모드의 TASK·호출 알림은 실제 API(useTaskFeed), 미리보기 모드는 기존 고정 데이터를 쓴다
  const feed = useTaskFeed(
    isPreview() ? null : user,
    location.pathname !== '/result',
  )
  const popupCall = feed.popupCall
  const account = preview.data?.users.find((u) => u.no === user?.login_id)
  const calls =
    preview.data?.records.filter((r) =>
      manager
        ? r.callAdmin && !r.callAdmin.completed && !preview.ack.includes(r.id)
        : r.model !== 'ok' &&
          !r.memo &&
          // 미리보기 고정 데이터는 옛 「A/B라인 × 공정 번호」 그대로다
          account?.scope?.[r.line[0]]?.includes(r.proc),
    ) ?? []
  const badge = isPreview() ? calls.length : feed.badge
  const scopeText = manager
    ? '관리자 · 전체'
    : account?.scope
      ? [
          ...new Set(
            Object.keys(account.scope).map((l) => (l === 'B' ? 'LH' : 'RH')),
          ),
        ].join(' · ')
      : feed.scopeText || '작업자'
  async function signOut() {
    setBusy(true)
    setError('')
    try {
      await logout()
      navigate('/login', { replace: true })
    } catch (e) {
      setError(e instanceof Error ? e.message : '로그아웃하지 못했습니다.')
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    const savedLogout = () => {
      void signOut()
    }
    document.addEventListener('unsaved:logout', savedLogout)
    return () => document.removeEventListener('unsaved:logout', savedLogout)
  }, [signOut])
  return (
    <div className={`v82-app ${manager ? 'admin-mode' : ''}`}>
      <div id="shell">
        <div id="frame">
          <header
            className="topbar"
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexShrink: 0,
            }}
          >
            <div className="brand">
              <svg
                width="32"
                height="32"
                viewBox="0 0 32 32"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M3 26h26v3H3z" />
                <rect
                  x="12"
                  y="6"
                  width="8"
                  height="6"
                  rx="1.2"
                  fill="var(--bg)"
                />
                <path d="M16 12v4l3 3M17.5 20.5l3-3M19 19l2 2M9 25v-3h7l3 3" />
                <g stroke="var(--hold-text)" strokeWidth="1.5">
                  <path d="M23 18.5l1-1.5M24 21h2M22.5 23l1 1.5" />
                </g>
              </svg>
              {/* 11-10: 제품명 RWMS — 약어 + 작은 풀네임, 마우스를 올리면 짧은 광택 (design/BrandMark) */}
              <BrandMark variant="bar" />
            </div>
            <nav className="topnav" aria-label="주 메뉴">
              <NavLink className="navitem" to="/result">
                분석 결과
              </NavLink>
              <NavLink className="navitem" to="/history">
                판정 이력
              </NavLink>
              <NavLink className="navitem" to="/dashboard">
                통계
              </NavLink>
              {/* 실제 모드의 현장 지식·보고서·운영 관리는 아직 최종 HTML 화면(FinalHtmlScreen)이 맡는다.
                  메뉴 이름·순서는 그 HTML 상단 메뉴와 같게 둔다 (2026-10-19). */}
              {isPreview() ? (
                <NavLink className="navitem" to="/knowhow">
                  노하우
                </NavLink>
              ) : (
                <NavLink className="navitem" to="/knowhow">
                  현장 지식
                </NavLink>
              )}
              {isPreview() && manager ? (
                <NavLink
                  className={({ isActive }) =>
                    'navitem ' + (isActive ? 'active' : '')
                  }
                  to="/reports"
                >
                  보고서
                </NavLink>
              ) : isPreview() ? (
                <span className="navitem" aria-disabled="true">
                  보고서 <small>3차</small>
                </span>
              ) : (
                manager && (
                  <NavLink className="navitem" to="/reports">
                    보고서
                  </NavLink>
                )
              )}
              {manager && (
                <NavLink className="navitem" to="/workers">
                  근무자 관리
                </NavLink>
              )}
              {!isPreview() && manager && (
                <>
                  <NavLink className="navitem" to="/operations">
                    운영 관리
                  </NavLink>
                  <NavLink className="navitem" to="/process-management">
                    공정 관리
                  </NavLink>
                </>
              )}
            </nav>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 18,
                fontSize: 16,
                color: 'var(--secondary)',
                whiteSpace: 'nowrap',
                flexShrink: 0,
              }}
            >
              {canUseDemo(user) &&
                (isPreview() ? (
                  <DemoArrival />
                ) : (
                  user && <DemoControls user={user} />
                ))}
              <span
                id="userName"
                style={{ display: 'flex', alignItems: 'center', gap: 8 }}
              >
                <span style={{ color: 'var(--ink)' }}>{user?.name}</span>
                <span className="mono">{user?.login_id}</span>
                <span
                  style={{
                    border: '1px solid var(--border)',
                    padding: '2px 8px',
                    fontSize: 15,
                  }}
                >
                  {scopeText}
                </span>
              </span>
              <button
                id="bell"
                type="button"
                aria-expanded={notifying}
                aria-controls="notify"
                onClick={() => setNotifying(!notifying)}
                style={{
                  position: 'relative',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  border: 0,
                  padding: 0,
                  background: 'transparent',
                  color: 'inherit',
                }}
              >
                <span
                  style={{
                    fontSize: 15,
                    fontWeight: 700,
                    letterSpacing: '.02em',
                  }}
                >
                  TASK
                </span>
                <svg
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="var(--secondary)"
                  strokeWidth="1.6"
                >
                  <path d="M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0" />
                </svg>
                {badge > 0 && (
                  // 11-09: key — 건수가 바뀌면 다시 그려 한 번 튀는 모션(result.css #badge)을 재생
                  <span
                    id="badge"
                    key={badge}
                    style={{
                      position: 'absolute',
                      top: -5,
                      right: -7,
                      minWidth: 15,
                      height: 15,
                      padding: '0 3px',
                      background: 'var(--ng)',
                      color: 'var(--surface-soft)',
                      borderRadius: 8,
                      fontSize: 15,
                      fontWeight: 700,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    {badge}
                  </span>
                )}
              </button>
              {user && (
                <SettingsPanel
                  user={user}
                  scopeText={manager ? '' : scopeText}
                  onLogout={signOut}
                  loggingOut={busy}
                  onOpenHandoff={
                    !isPreview() && !manager
                      ? () => setHandoffOpen(true)
                      : undefined
                  }
                />
              )}
            </div>
          </header>
          {error && <p role="alert">{error}</p>}
          {manager && !isPreview() && popupCall && (
            <AdminCallPopup
              key={popupCall.call_id}
              call={popupCall}
              processName={
                feed.processes.find(
                  (p) => p.process_id === popupCall.process_id,
                )?.code ?? `공정 ${popupCall.process_id}`
              }
              requester={callRequester(popupCall, feed.users)}
              dismiss={() => feed.dismissCallPopup(popupCall.call_id)}
            />
          )}
          <main className="workspace" style={{ position: 'relative' }}>
            <ScrollTop />
            {user && !isPreview() && !manager && (
              <NoticeBanner
                key={user.login_id + '/' + user.process_ids.join(',')}
                user={user}
              />
            )}
            <StageThreeProvider key={user?.login_id}>
              <Outlet context={feed} />
            </StageThreeProvider>
          </main>
          {user && !isPreview() && !manager && (
            <HandoffSummary
              key={user.login_id + '/' + user.process_ids.join(',')}
              user={user}
              records={feed.records}
              scopeText={scopeText}
              ready={!!feed.scopeText || !!feed.error}
              manualOpen={handoffOpen}
              onClose={() => setHandoffOpen(false)}
            />
          )}
          {notifying &&
            (isPreview() || !user ? (
              <Notifications close={() => setNotifying(false)} />
            ) : (
              <TaskPanel
                user={user}
                feed={feed}
                close={() => setNotifying(false)}
              />
            ))}
        </div>
      </div>
    </div>
  )
}
