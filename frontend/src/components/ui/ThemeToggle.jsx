import { useTheme } from '../../hooks/useTheme'

const OPTIONS = [
  {
    id: 'light',
    label: 'Light theme',
    path: 'M12 3v2m0 14v2m9-9h-2M5 12H3m15.364-6.364-1.414 1.414M7.05 16.95l-1.414 1.414m12.728 0-1.414-1.414M7.05 7.05 5.636 5.636M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
  },
  {
    id: 'dark',
    label: 'Dark theme',
    path: 'M20.354 15.354A9 9 0 0 1 8.646 3.646 9.003 9.003 0 0 0 12 21a9.003 9.003 0 0 0 8.354-5.646Z',
  },
  {
    id: 'system',
    label: 'System theme',
    path: 'M9.75 17 9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2Z',
  },
]

/** Light / dark / system switch. */
export default function ThemeToggle({ className = '' }) {
  const { mode, setMode } = useTheme()
  return (
    <div
      role="radiogroup"
      aria-label="Colour theme"
      className={`inline-flex rounded-full bg-slate-900/5 p-1 shadow-inner ${className}`}
    >
      {OPTIONS.map((option) => {
        const active = mode === option.id
        return (
          <button
            key={option.id}
            type="button"
            role="radio"
            aria-checked={active}
            aria-label={option.label}
            title={option.label}
            onClick={() => setMode(option.id)}
            className={`rounded-full p-1.5 transition ${
              active
                ? 'bg-surface text-indigo-600 shadow-md shadow-indigo-900/15'
                : 'text-slate-500 hover:text-slate-800'
            }`}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-4 w-4" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d={option.path} />
            </svg>
          </button>
        )
      })}
    </div>
  )
}
