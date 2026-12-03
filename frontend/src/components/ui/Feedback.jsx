import Button from './Button'

export function EmptyState({ title, description, action, icon = '📋' }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-indigo-200 bg-surface/50 px-6 py-12 backdrop-blur-md text-center">
      <div
        className="logo-3d mb-4 inline-flex h-14 w-14 items-center justify-center rounded-2xl text-2xl"
        aria-hidden="true"
      >
        {icon}
      </div>
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      {description && <p className="mt-1 max-w-sm text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function ErrorAlert({ error, title, onRetry }) {
  if (!error) return null
  const message = typeof error === 'string' ? error : error.message
  const heading =
    title ||
    (error.status === 403
      ? 'Access denied'
      : error.status === 404
        ? 'Not found'
        : error.isNetworkError
          ? 'Network error'
          : 'Something went wrong')

  return (
    <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm shadow-sm backdrop-blur">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="font-medium text-rose-800">{heading}</p>
          <p className="mt-0.5 text-rose-700">{message}</p>
          {Array.isArray(error.errors) && error.errors.some((e) => e.missing_fields) && (
            <ul className="mt-1 list-inside list-disc text-rose-700">
              {error.errors.map((e) => (
                <li key={e.condition}>
                  {e.message}
                  {e.missing_fields?.length ? `: ${e.missing_fields.join(', ')}` : ''}
                </li>
              ))}
            </ul>
          )}
        </div>
        {onRetry && (
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Retry
          </Button>
        )}
      </div>
    </div>
  )
}
