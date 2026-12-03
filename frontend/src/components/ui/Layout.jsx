export function PageHeader({ title, description, actions, breadcrumb }) {
  return (
    <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {breadcrumb && <div className="mb-1 text-sm text-slate-500">{breadcrumb}</div>}
        <h1 className="title-3d break-words text-3xl font-bold tracking-tight">{title}</h1>
        {description && <p className="mt-1.5 text-sm text-slate-600">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

export function Card({ children, className = '' }) {
  return (
    <div className={`glass rounded-2xl ${className}`}>
      {children}
    </div>
  )
}

export function CardHeader({ title, actions }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-slate-200/50 px-4 py-3.5 sm:px-5">
      <h2 className="text-sm font-semibold tracking-tight text-slate-900">{title}</h2>
      {actions}
    </div>
  )
}

export function StatCard({ label, value, hint, accent = 'indigo' }) {
  const accents = {
    indigo: 'bg-indigo-100/80 text-indigo-700',
    emerald: 'bg-emerald-100/80 text-emerald-700',
    amber: 'bg-amber-100/80 text-amber-700',
    sky: 'bg-sky-100/80 text-sky-700',
    violet: 'bg-violet-100/80 text-violet-700',
  }
  return (
    <Card className="tilt p-4 sm:p-5">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <div className="mt-2 flex items-end justify-between">
        <p className="title-3d text-4xl font-bold tracking-tight">{value}</p>
        <span className={`rounded-md px-2 py-0.5 text-xs font-medium ${accents[accent]}`}>{hint}</span>
      </div>
    </Card>
  )
}
