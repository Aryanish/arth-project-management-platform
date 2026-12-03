import { formatDate, isOverdue, toDateInput, todayInput } from '../../utils/format'

/** Due date pill: red when overdue, amber when due today, neutral otherwise. */
export default function DueChip({ task, className = '' }) {
  if (!task.due_date) return null
  const overdue = isOverdue(task)
  const today = task.status !== 'Completed' && toDateInput(task.due_date) === todayInput()
  const tone = overdue
    ? 'bg-rose-50 text-rose-700 ring-rose-200'
    : today
      ? 'bg-amber-50 text-amber-700 ring-amber-200'
      : 'bg-slate-100 text-slate-600 ring-slate-200'
  return (
    <span
      title={overdue ? 'Overdue' : today ? 'Due today' : 'Due date'}
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${tone} ${className}`}
    >
      <svg viewBox="0 0 20 20" fill="currentColor" className="h-3 w-3" aria-hidden="true">
        <path d="M5.75 2a.75.75 0 0 1 .75.75V4h7V2.75a.75.75 0 0 1 1.5 0V4h.25A2.75 2.75 0 0 1 18 6.75v8.5A2.75 2.75 0 0 1 15.25 18H4.75A2.75 2.75 0 0 1 2 15.25v-8.5A2.75 2.75 0 0 1 4.75 4H5V2.75A.75.75 0 0 1 5.75 2Zm-1 5.5c-.69 0-1.25.56-1.25 1.25v6.5c0 .69.56 1.25 1.25 1.25h10.5c.69 0 1.25-.56 1.25-1.25v-6.5c0-.69-.56-1.25-1.25-1.25H4.75Z" />
      </svg>
      {formatDate(task.due_date)}
    </span>
  )
}
