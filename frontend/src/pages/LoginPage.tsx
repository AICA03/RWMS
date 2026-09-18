import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { getSession, login, SEED_ACCOUNTS } from '../auth/session'
import styles from './LoginPage.module.css'

// S-09 로그인 자리 화면. 회원가입·오류 안내 등 정식 화면은 별도 작업에서 구현한다.
export default function LoginPage() {
  const navigate = useNavigate()
  const [id, setId] = useState('')
  const [pw, setPw] = useState('')
  const [error, setError] = useState(false)

  if (getSession()) return <Navigate to="/dashboard" replace />

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (login(id, pw)) navigate('/dashboard', { replace: true })
    else setError(true)
  }

  return (
    <div className={styles.stage}>
      <form className={styles.card} onSubmit={onSubmit} noValidate>
        <h1>로그인</h1>
        <p className={styles.sub}>용접 품질 관리 시스템에 접속합니다.</p>
        {error && (
          <p className={styles.error} role="alert">
            사번 또는 비밀번호가 맞지 않습니다.
          </p>
        )}
        <label className={styles.field}>
          사번
          <input
            value={id}
            onChange={(e) => setId(e.target.value)}
            inputMode="numeric"
            autoComplete="username"
          />
        </label>
        <label className={styles.field}>
          비밀번호
          <input
            value={pw}
            onChange={(e) => setPw(e.target.value)}
            type="password"
            autoComplete="current-password"
          />
        </label>
        <button type="submit" className={styles.submit}>
          로그인
        </button>
        <p className={styles.demo}>
          시연용 계정 ·{' '}
          {SEED_ACCOUNTS.map(
            (a) => `사번 ${a.id} / 비밀번호 ${a.pw} (${a.name})`,
          ).join(' · ')}
        </p>
      </form>
    </div>
  )
}
