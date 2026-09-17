import { Navigate, Outlet } from 'react-router'
import { getSession } from './session'

/** 로그인하지 않았으면 로그인 화면으로 보낸다. */
export default function RequireAuth() {
  return getSession() ? <Outlet /> : <Navigate to="/login" replace />
}
