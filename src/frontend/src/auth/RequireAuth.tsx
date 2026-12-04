import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import type { Role } from '../api/accounts'
import { LoadingState } from '../components/LoadingState'
import { ForbiddenPage } from '../pages/ForbiddenPage'
import { SessionErrorPage } from '../pages/SessionErrorPage'
import { loginUrl } from '../routes'
import { useAuth } from './context'

/**
 * Protects a screen. A guest is sent to log in and comes back afterwards (UC-02 A1); a user
 * with another role sees a 403 page. The server checks every request again (FR-05, NFR-11):
 * this only keeps the UI consistent and shows no protected data after log-out (AC-05).
 */
export function RequireAuth({ role, children }: { role?: Role; children: ReactNode }) {
  const { status, profile } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <LoadingState label="Đang tải tài khoản…" />
  if (status === 'error') return <SessionErrorPage />
  if (status === 'signed_out' || !profile) {
    return <Navigate to={loginUrl(location.pathname + location.search)} replace />
  }
  if (role && profile.role !== role) return <ForbiddenPage />
  return <>{children}</>
}
