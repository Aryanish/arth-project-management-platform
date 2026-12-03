import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { setUnauthorizedHandler } from '../services/api'
import { authService } from '../services/authService'
import { storage } from '../utils/storage'
import { AuthContext } from './contexts'

export function AuthProvider({ children }) {
  const navigate = useNavigate()
  const [user, setUser] = useState(() => storage.getUser())
  const [initializing, setInitializing] = useState(() => Boolean(storage.getToken()))

  const clearSession = useCallback(() => {
    storage.clear()
    setUser(null)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler((message) => {
      clearSession()
      navigate('/login', { replace: true, state: { sessionMessage: message } })
    })
    return () => setUnauthorizedHandler(null)
  }, [clearSession, navigate])

  useEffect(() => {
    if (!storage.getToken()) return
    authService
      .me()
      .then((freshUser) => {
        storage.setUser(freshUser)
        setUser(freshUser)
      })
      .catch(() => clearSession())
      .finally(() => setInitializing(false))
  }, [clearSession])

  const login = useCallback(async (credentials) => {
    const session = await authService.login(credentials)
    storage.setTokens(session)
    storage.setUser(session.user)
    setUser(session.user)
    return session.user
  }, [])

  const register = useCallback((payload) => authService.register(payload), [])

  const logout = useCallback(async () => {
    try {
      await authService.logout()
    } catch {
      // The local session is cleared regardless; the server-side tokens expire on their own.
    }
    clearSession()
    navigate('/login', { replace: true })
  }, [clearSession, navigate])

  const value = useMemo(
    () => ({ user, isAuthenticated: Boolean(user), initializing, login, register, logout }),
    [user, initializing, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
