const TOKEN_KEY = 'arth_token'
const REFRESH_TOKEN_KEY = 'arth_refresh_token'
const USER_KEY = 'arth_user'
const THEME_KEY = 'arth_theme'
const THEMES = ['light', 'dark', 'system']

export const storage = {
  getToken: () => localStorage.getItem(TOKEN_KEY),
  getRefreshToken: () => localStorage.getItem(REFRESH_TOKEN_KEY),
  /** Stores the tokens returned by /auth/login and /auth/refresh. */
  setTokens: ({ access_token: accessToken, refresh_token: refreshToken }) => {
    localStorage.setItem(TOKEN_KEY, accessToken)
    if (refreshToken) localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken)
  },
  getUser: () => {
    try {
      return JSON.parse(localStorage.getItem(USER_KEY))
    } catch {
      return null
    }
  },
  setUser: (user) => localStorage.setItem(USER_KEY, JSON.stringify(user)),
  getTheme: () => {
    const value = localStorage.getItem(THEME_KEY)
    return THEMES.includes(value) ? value : 'system'
  },
  setTheme: (theme) => localStorage.setItem(THEME_KEY, theme),
  clear: () => {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  },
}
