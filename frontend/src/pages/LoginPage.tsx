import { WeldIcon } from '../components/WeldIcon'
import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { homePath, login, useSession } from '../auth/session'
import { isPreview } from '../v82/data'
export default function LoginPage() {
  const navigate = useNavigate(),
    { user, message } = useSession()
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
            <WeldIcon size={36} />
            <span>용접 품질 관리</span>
          </div>
        </div>
        <div className="stage">
          {/* 11-05: 사용자 시안 — 왼쪽 큰 아이콘 + 오른쪽 폼 두 칸 카드 */}
          <div className="auth-panel">
            <div className="auth-art" aria-hidden="true">
              <WeldIcon size={240} />
            </div>
            <form
              className="card"
              id="loginCard"
              onSubmit={submit}
              aria-busy={busy}
            >
              <h1>로그인</h1>
              <p className="sub">용접 품질 관리 시스템에 접속합니다.</p>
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
