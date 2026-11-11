import { WeldIcon } from '../components/WeldIcon'
import { LoginVideo } from '../design/LoginVideo'
import { useRef, useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { homePath, login, useSession } from '../auth/session'
import { isPreview } from '../v82/data'
import { updateSettings, useSettings } from '../settings/settings'
export default function LoginPage() {
  const navigate = useNavigate(),
    { user, message } = useSession(),
    { theme } = useSettings()
  // 11-10: 라이트·다크 배경 영상의 공용 시계 (LoginVideo lead/follow)
  const videoClock = useRef(0)
  const [id, setId] = useState(''),
    [password, setPassword] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false)
  if (user) return <Navigate to={homePath(user)} replace />
  async function submit(e: FormEvent) {
    e.preventDefault()
    if (busy) return
    setError('')
    setBusy(true)
    try {
      const signedIn = await login(id.trim(), password)
      setPassword('')
      navigate(homePath(signedIn), { replace: true })
    } catch (e) {
      setError(e instanceof Error ? e.message : '로그인하지 못했습니다.')
      setPassword('')
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="v82-app">
      <main id="auth" aria-label="로그인">
        <div className="auth-top">
          <div className="brand">
            {/* 11-10: 제품명 RWMS + 작은 풀네임(정지). 아이콘 48px, 노란 불꽃 획은 점멸(result.css). 용접 애니메이션은 로그인 후 상단바에만 */}
            <WeldIcon size={48} />
            <div className="brand-text">
              <span>RWMS</span>
              <small className="brand-full">
                Robot Welding Monitoring System
              </small>
            </div>
          </div>
        </div>
        <div className="stage">
          {/* 11-05: 사용자 시안 — 현장 사진 패널(public/login-bg.webp) 왼쪽에 로그인 카드 */}
          <div className="auth-panel">
            {/* 11-09: 배경 영상(소리 없음, 이음새 없는 루프). 못 뜨면 패널의 정지 사진 그대로
                11-10: 다크용 밤 장면 영상 추가(robot-welding-theme-pack). 테마에 맞는 쪽만 재생·표시하고, 바꿀 때 같은 위치에서 이어 간다 */}
            <LoginVideo
              className="lv-light"
              src="/videos/robot-welding-seamless-loop.webm"
              clock={videoClock}
              active={theme !== 'dark'}
            />
            <LoginVideo
              className="lv-dark"
              src="/videos/robot-welding-dark-loop.webm"
              clock={videoClock}
              active={theme === 'dark'}
              // 다크 영상은 마지막 18프레임(7.25~8초)이 첫 장면과 반투명으로 섞여 있어 그대로 돌리면 8초마다 겹쳐 보이다 튄다(11-10 덜컹 보고).
              // 섞임 직전에서 끊고 라이트와 같은 0.25초 겹침으로 잇는다 (174/24초)
              loopEnd={174 / 24}
            />
            <form
              className="card"
              id="loginCard"
              onSubmit={submit}
              aria-busy={busy}
            >
              <h1>로그인</h1>
              {/* 11-06: 낮/밤 토글 — 고른 테마는 저장되고, 로그아웃하면 라이트로 돌아감 */}
              <button
                type="button"
                className="theme-toggle"
                aria-label="낮/밤 테마 바꾸기"
                onClick={() =>
                  updateSettings({ theme: theme === 'dark' ? 'light' : 'dark' })
                }
              >
                <span className="sun">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <circle cx="12" cy="12" r="4" />
                    <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
                  </svg>
                </span>
                <span className="moon">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
                  </svg>
                </span>
              </button>
              <p className="sub">
                로봇 용접 모니터링 시스템(RWMS)에 접속합니다.
              </p>
              {(error || message) && (
                <div className="banner err show" role="alert">
                  <span className="shape sq" />
                  <span>{error || message}</span>
                </div>
              )}
              <div className="field">
                <label htmlFor="loginId">사번</label>
                <input
                  id="loginId"
                  name="login_id"
                  value={id}
                  onChange={(e) => setId(e.target.value)}
                  autoComplete="username"
                  placeholder="사번을 입력하세요"
                  required
                  disabled={busy}
                />
              </div>
              <div className="field">
                <label htmlFor="loginPw">비밀번호</label>
                <input
                  id="loginPw"
                  name="password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  placeholder="비밀번호를 입력하세요"
                  required
                  disabled={busy}
                />
              </div>
              <button className="btn primary" type="submit" disabled={busy}>
                {busy ? '로그인 중…' : '로그인'}
              </button>
              {isPreview() && (
                <div className="demo">
                  <span>
                    시연용 계정 (비밀번호는 모두 <b>1234</b>)
                  </span>
                  <span>
                    <b>20240001</b> 김길동 A1·2 &ensp;<b>20240002</b> 크리스티나
                    A3 &ensp;
                    <b>20240003</b> 박수진 B1 &ensp;<b>20240004</b> 독고수진
                    B2·3 &ensp;
                    <b>20150031</b> 김관리
                  </span>
                </div>
              )}
            </form>
          </div>
        </div>
      </main>
    </div>
  )
}
