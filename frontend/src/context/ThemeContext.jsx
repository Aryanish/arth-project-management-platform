import { useCallback, useEffect, useMemo, useState } from 'react'
import { storage } from '../utils/storage'
import { ThemeContext } from './contexts'

const QUERY = '(prefers-color-scheme: dark)'
const THEME_COLORS = { light: '#eef1fb', dark: '#0a0e1a' }

function systemPrefersDark() {
  return typeof window !== 'undefined' && window.matchMedia(QUERY).matches
}

/** Applies the resolved theme to <html>: the `dark` class, `color-scheme` and the browser UI colour. */
function applyTheme(resolved) {
  const root = document.documentElement
  root.classList.toggle('dark', resolved === 'dark')
  root.style.colorScheme = resolved
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', THEME_COLORS[resolved])
}

/**
 * Light, dark or system theme. The initial class is set by an inline script in index.html
 * (so there is no flash); this provider keeps it in sync afterwards.
 */
export function ThemeProvider({ children }) {
  const [mode, setModeState] = useState(() => storage.getTheme())
  const [systemDark, setSystemDark] = useState(systemPrefersDark)

  useEffect(() => {
    const media = window.matchMedia(QUERY)
    const onChange = (event) => setSystemDark(event.matches)
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [])

  const resolved = mode === 'system' ? (systemDark ? 'dark' : 'light') : mode

  useEffect(() => applyTheme(resolved), [resolved])

  const setMode = useCallback((next) => {
    storage.setTheme(next)
    setModeState(next)
  }, [])

  const value = useMemo(() => ({ mode, resolved, setMode }), [mode, resolved, setMode])
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}
