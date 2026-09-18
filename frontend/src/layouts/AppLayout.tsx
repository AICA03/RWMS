import { NavLink, Outlet, useNavigate } from 'react-router'
import { getSession, logout } from '../auth/session'
import { RECORDS } from '../mocks/records'
import styles from './AppLayout.module.css'

// 좌측 메뉴. 노하우·보고서는 프로토타입(v9)과 같이 아직 진입 불가.
const MENU = [
  { to: '/dashboard', label: '대시보드' },
  { to: '/result', label: '분석 결과' },
  { to: '/history', label: '판정 이력' },
  { to: '/knowhow', label: '노하우', disabled: true },
  { to: '/report', label: '보고서', badge: '3차', disabled: true },
]

export default function AppLayout() {
  const navigate = useNavigate()
  const user = getSession()
  const unread = RECORDS.filter((r) => r.notify && !r.read).length

  const onLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className={styles.shell}>
      <header className={styles.topbar}>
        <span className={styles.brand} aria-label="용접 품질 관리" />
        <div className={styles.topbarRight}>
          <span>{user?.name}</span>
          <button
            type="button"
            className={styles.bell}
            aria-label={`알림 ${unread}건`}
          >
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              aria-hidden="true"
            >
              <path d="M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
              <path d="M13.7 21a2 2 0 0 1-3.4 0" />
            </svg>
            <span className={styles.badge}>{unread}</span>
          </button>
          <button type="button" className={styles.logout} onClick={onLogout}>
            로그아웃
          </button>
        </div>
      </header>

      <div className={styles.body}>
        <nav className={styles.sidebar} aria-label="주 메뉴">
          {MENU.map((m) =>
            m.disabled ? (
              <span key={m.to} className={styles.navDisabled}>
                {m.label}
                {m.badge && <small>{m.badge}</small>}
              </span>
            ) : (
              <NavLink
                key={m.to}
                to={m.to}
                className={({ isActive }) =>
                  isActive ? `${styles.nav} ${styles.navActive}` : styles.nav
                }
              >
                {m.label}
              </NavLink>
            ),
          )}
        </nav>
        <main className={styles.main}>
          <Outlet />
        </main>
      </div>
    </div>
  )
}
