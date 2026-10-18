import { Navigate, Outlet } from 'react-router'
import { useSession } from './session'

export default function RequireAuth({
  managerOnly = false,
}: {
  managerOnly?: boolean
}) {
  const { user } = useSession()
  if (!user) return <Navigate to="/login" replace />
  if (managerOnly && user.role !== 'MANAGER')
    return (
      <section className="page-placeholder" role="alert">
        <h1>접근 권한이 없습니다</h1>
        <p>관리자만 이용할 수 있는 화면입니다.</p>
        <a href="/result">분석 결과로 이동</a>
      </section>
    )
  return <Outlet />
}
