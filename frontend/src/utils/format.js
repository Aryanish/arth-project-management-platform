const dateFormatter = new Intl.DateTimeFormat(undefined, {
  year: 'numeric',
  month: 'short',
  day: 'numeric',
})

const dateTimeFormatter = new Intl.DateTimeFormat(undefined, {
  year: 'numeric',
  month: 'short',
  day: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

export function formatDate(value) {
  return value ? dateFormatter.format(new Date(value)) : '—'
}

export function formatDateTime(value) {
  return value ? dateTimeFormatter.format(new Date(value)) : '—'
}

/** "just now", "5 min ago", "3 h ago", "2 d ago"; older than a week falls back to a date. */
export function timeAgo(value, now = Date.now()) {
  if (!value) return '—'
  const seconds = Math.round((now - new Date(value).getTime()) / 1000)
  if (seconds < 45) return 'just now'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours} h ago`
  const days = Math.round(hours / 24)
  if (days < 8) return `${days} d ago`
  return formatDate(value)
}

/** ISO timestamp -> `YYYY-MM-DD` for <input type="date">. */
export function toDateInput(value) {
  return value ? new Date(value).toISOString().slice(0, 10) : ''
}

/** `YYYY-MM-DD` from a date input -> ISO timestamp at UTC midnight, or null. */
export function fromDateInput(value) {
  return value ? `${value}T00:00:00Z` : null
}

export function todayInput() {
  return new Date().toISOString().slice(0, 10)
}

export function isOverdue(task) {
  if (!task?.due_date || task.status === 'Completed') return false
  return toDateInput(task.due_date) < todayInput()
}

export function initials(name = '') {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
}
