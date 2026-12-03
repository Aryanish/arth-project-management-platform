import { useCallback, useMemo, useRef, useState } from 'react'
import { ToastContext } from './contexts'

const TONES = {
  success: 'border-emerald-200/80 bg-emerald-50/85 text-emerald-800',
  error: 'border-rose-200/80 bg-rose-50/85 text-rose-800',
  info: 'border-surface/70 bg-surface/80 text-slate-800',
}

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const nextId = useRef(1)

  const dismiss = useCallback((id) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
  }, [])

  const show = useCallback(
    (message, tone = 'info', options = {}) => {
      const id = nextId.current++
      setToasts((current) => [...current, { id, message, tone, action: options.action }])
      setTimeout(() => dismiss(id), options.action ? 8000 : 4000)
    },
    [dismiss],
  )

  const value = useMemo(
    () => ({
      success: (message, options) => show(message, 'success', options),
      error: (message, options) => show(message, 'error', options),
      info: (message, options) => show(message, 'info', options),
    }),
    [show],
  )

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-4 z-50 flex flex-col items-center gap-2 px-4 sm:items-end sm:pr-6"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="status"
            className={`pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl border px-4 py-3 text-sm shadow-xl shadow-indigo-900/10 backdrop-blur-xl ${TONES[toast.tone]}`}
          >
            <span className="flex-1">{toast.message}</span>
            {toast.action && (
              <button
                type="button"
                onClick={() => {
                  toast.action.onClick()
                  dismiss(toast.id)
                }}
                className="font-semibold underline underline-offset-2 hover:opacity-80"
              >
                {toast.action.label}
              </button>
            )}
            <button
              type="button"
              onClick={() => dismiss(toast.id)}
              className="text-current opacity-60 hover:opacity-100"
              aria-label="Dismiss notification"
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}
