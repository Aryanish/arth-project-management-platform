import { PRIORITY_STYLES, STATUS_STYLES } from '../../utils/constants'
import { initials } from '../../utils/format'

function Badge({ className, dot, children }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${className}`}
    >
      {dot && <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${dot}`} />}
      {children}
    </span>
  )
}

const STATUS_DOTS = { Todo: 'bg-slate-400', 'In Progress': 'bg-amber-500', Completed: 'bg-emerald-500' }
const PRIORITY_DOTS = { Low: 'bg-sky-500', Medium: 'bg-violet-500', High: 'bg-rose-500' }

export function StatusBadge({ status }) {
  return (
    <Badge className={STATUS_STYLES[status]} dot={STATUS_DOTS[status]}>
      {status}
    </Badge>
  )
}

export function PriorityBadge({ priority }) {
  return (
    <Badge className={PRIORITY_STYLES[priority]} dot={PRIORITY_DOTS[priority]}>
      {priority}
    </Badge>
  )
}

export function OwnerBadge() {
  return <Badge className="bg-indigo-50 text-indigo-700 ring-indigo-200">Owner</Badge>
}

export function Avatar({ name, size = 'md' }) {
  const sizes = { sm: 'h-6 w-6 text-[10px]', md: 'h-8 w-8 text-xs', lg: 'h-10 w-10 text-sm' }
  return (
    <span
      title={name}
      className={`inline-flex shrink-0 items-center justify-center rounded-full bg-indigo-100 font-semibold text-indigo-700 ${sizes[size]}`}
    >
      {initials(name) || '?'}
    </span>
  )
}
