import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { PageLoader } from './ui/Spinner'

/** UI-level guard only; the backend still enforces authentication and PBAC on every call. */
export function ProtectedRoute() {
  const { isAuthenticated, initializing } = useAuth()
  const location = useLocation()

  if (initializing) return <PageLoader label="Restoring your session…" />
  if (!isAuthenticated) return <Navigate to="/login" replace state={{ from: location }} />
  return <Outlet />
}

export function PublicOnlyRoute() {
  const { isAuthenticated, initializing } = useAuth()
  if (initializing) return <PageLoader />
  return isAuthenticated ? <Navigate to="/dashboard" replace /> : <Outlet />
}
