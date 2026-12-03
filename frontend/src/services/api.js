import axios from 'axios'
import { storage } from '../utils/storage'

export class ApiError extends Error {
  constructor(message, { status = 0, errors = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.errors = errors
  }

  get isNetworkError() {
    return this.status === 0
  }

  /** Field-level messages keyed by field name, for inline form errors. */
  get fieldErrors() {
    if (!Array.isArray(this.errors)) return {}
    return this.errors.reduce((acc, err) => {
      if (err.field) acc[err.field] = err.message
      return acc
    }, {})
  }
}

const baseURL = import.meta.env.VITE_API_BASE_URL || '/api'

const api = axios.create({
  baseURL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
})

// A bare client for /auth/refresh: no interceptors, so a failing refresh can never recurse.
const refreshClient = axios.create({
  baseURL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
})

let unauthorizedHandler = null

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler
}

const SESSION_EXPIRED_MESSAGE = 'Your session has expired. Please sign in again.'

// Requests that must never trigger a token refresh.
const NO_REFRESH_PATHS = ['/auth/login', '/auth/register', '/auth/refresh']
// Requests whose 401 is expected and must not be reported as an expired session.
const NO_SESSION_ALERT_PATHS = ['/auth/login', '/auth/register', '/auth/logout']

const matchesPath = (url, paths) => paths.some((path) => url?.startsWith(path))

api.interceptors.request.use((config) => {
  const token = storage.getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let refreshInFlight = null

/**
 * Exchanges the stored refresh token for a new pair and returns the new access token.
 * Concurrent callers share one request, so a burst of 401s causes a single rotation.
 */
function refreshAccessToken() {
  if (!refreshInFlight) {
    const refreshToken = storage.getRefreshToken()
    if (!refreshToken) return Promise.reject(new Error('No refresh token'))
    refreshInFlight = refreshClient
      .post('/auth/refresh', { refresh_token: refreshToken })
      .then((response) => {
        const session = response.data.data
        storage.setTokens(session)
        storage.setUser(session.user)
        return session.access_token
      })
      .finally(() => {
        refreshInFlight = null
      })
  }
  return refreshInFlight
}

/** Returns a valid access token after a 401 on a request that used `failedToken`. */
function recoverAccessToken(failedToken) {
  const current = storage.getToken()
  // Another request, or another browser tab, already refreshed while this one was in flight.
  if (current && current !== failedToken) return Promise.resolve(current)
  return refreshAccessToken()
}

const bearerOf = (config) => config.headers?.Authorization?.replace(/^Bearer /i, '') ?? null

function toApiError(error) {
  if (!error.response) {
    return new ApiError('Unable to reach the server. Check your connection and try again.')
  }
  const { status, data } = error.response
  const message =
    (data && typeof data.message === 'string' && data.message) ||
    (status >= 500 ? 'Something went wrong on the server. Please try again.' : 'Request failed')
  return new ApiError(message, { status, errors: data?.errors ?? null })
}

api.interceptors.response.use(
  (response) => response.data,
  async (error) => {
    const original = error.config
    const status = error.response?.status

    if (
      status === 401 &&
      original &&
      !original._retried &&
      !matchesPath(original.url, NO_REFRESH_PATHS) &&
      storage.getRefreshToken()
    ) {
      original._retried = true
      try {
        const token = await recoverAccessToken(bearerOf(original))
        original.headers.Authorization = `Bearer ${token}`
        return await api(original)
      } catch (retryError) {
        // The retried request failed for its own reasons (403, 422, ...): report that error.
        if (retryError instanceof ApiError) throw retryError
        // Otherwise the refresh itself failed.
        if (!retryError.response) throw toApiError(retryError)
        if (retryError.response.status >= 500) throw toApiError(retryError)
        if (unauthorizedHandler) unauthorizedHandler(SESSION_EXPIRED_MESSAGE)
        throw new ApiError(SESSION_EXPIRED_MESSAGE, { status: 401 })
      }
    }

    const apiError = toApiError(error)
    if (status === 401 && !matchesPath(original?.url, NO_SESSION_ALERT_PATHS) && unauthorizedHandler) {
      unauthorizedHandler(apiError.message)
    }
    throw apiError
  },
)

/** Unwraps the `{ success, message, data }` envelope returned by every endpoint. */
export const unwrap = (envelope) => envelope?.data

export default api
