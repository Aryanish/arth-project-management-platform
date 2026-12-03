import { TASK_PRIORITIES, TASK_STATUSES } from '../utils/constants'
import Button from './ui/Button'

const SELECT =
  'field rounded-lg border-0 py-2 pl-3 pr-8 text-sm text-slate-700 ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-indigo-600'

export default function TaskFilters({ filters, onChange, onReset, hasActiveFilters, hideStatus = false }) {
  return (
    <div className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center">
      <div className="relative flex-1">
        <svg
          viewBox="0 0 20 20"
          fill="currentColor"
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
          aria-hidden="true"
        >
          <path
            fillRule="evenodd"
            d="M9 3.5a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11ZM2 9a7 7 0 1 1 12.45 4.4l3.08 3.07a.75.75 0 1 1-1.06 1.06l-3.07-3.08A7 7 0 0 1 2 9Z"
            clipRule="evenodd"
          />
        </svg>
        <input
          type="search"
          value={filters.search}
          onChange={(event) => onChange('search', event.target.value)}
          placeholder="Search tasks by title or description…"
          aria-label="Search tasks"
          className="field block w-full rounded-lg border-0 py-2 pl-9 pr-3 text-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-indigo-600"
        />
      </div>
      <div className="flex gap-2">
        {!hideStatus && (
        <select
          value={filters.status}
          onChange={(event) => onChange('status', event.target.value)}
          aria-label="Filter by status"
          className={`${SELECT} flex-1 sm:flex-none`}
        >
          <option value="">All statuses</option>
          {TASK_STATUSES.map((status) => (
            <option key={status}>{status}</option>
          ))}
        </select>
        )}
        <select
          value={filters.priority}
          onChange={(event) => onChange('priority', event.target.value)}
          aria-label="Filter by priority"
          className={`${SELECT} flex-1 sm:flex-none`}
        >
          <option value="">All priorities</option>
          {TASK_PRIORITIES.map((priority) => (
            <option key={priority}>{priority}</option>
          ))}
        </select>
        {hasActiveFilters && (
          <Button variant="ghost" onClick={onReset}>
            Clear
          </Button>
        )}
      </div>
    </div>
  )
}
