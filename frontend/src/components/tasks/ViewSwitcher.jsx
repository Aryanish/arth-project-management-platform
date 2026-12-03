const VIEWS = [
  { id: 'board', label: 'Board', path: 'M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4V4Zm0 0h6m-6 0v16m6-16h4a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-4V4Z' },
  { id: 'list', label: 'List', path: 'M4 6h16M4 12h16M4 18h16' },
  { id: 'cards', label: 'Cards', path: 'M4 5h7v7H4V5Zm9 0h7v7h-7V5ZM4 14h7v5H4v-5Zm9 0h7v5h-7v-5Z' },
  { id: 'calendar', label: 'Calendar', path: 'M8 3v3m8-3v3M4 9h16M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z' },
]

/** Board / List / Cards / Calendar switch. */
export default function ViewSwitcher({ view, onChange }) {
  return (
    <div role="tablist" aria-label="Task view" className="inline-flex rounded-xl bg-slate-900/5 p-1 shadow-inner">
      {VIEWS.map((option) => {
        const active = view === option.id
        return (
          <button
            key={option.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(option.id)}
            className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium transition ${
              active
                ? 'bg-surface text-slate-900 shadow-md shadow-indigo-900/10'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-4 w-4" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d={option.path} />
            </svg>
            <span className="hidden sm:inline">{option.label}</span>
            <span className="sr-only sm:hidden">{option.label}</span>
          </button>
        )
      })}
    </div>
  )
}
