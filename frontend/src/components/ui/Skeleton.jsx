/** Shimmering placeholder block. Size it with className (h-4 w-24 …). */
export function Skeleton({ className = '' }) {
  return <div aria-hidden="true" className={`skeleton ${className}`} />
}

/** Placeholder rows for list/table style content. */
export function SkeletonRows({ rows = 5 }) {
  return (
    <div role="status" aria-label="Loading" className="space-y-3 p-4 sm:p-5">
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="flex items-center gap-4">
          <Skeleton className="h-4 w-1/3" />
          <Skeleton className="hidden h-4 w-1/6 sm:block" />
          <Skeleton className="ml-auto h-4 w-16" />
        </div>
      ))}
    </div>
  )
}

/** Placeholder for the three board columns. */
export function SkeletonBoard() {
  return (
    <div role="status" aria-label="Loading board" className="grid gap-4 p-4 md:grid-cols-3">
      {[3, 2, 1].map((cards, column) => (
        <div key={column} className="space-y-3 rounded-2xl bg-slate-900/5 p-3">
          <Skeleton className="h-5 w-24" />
          {Array.from({ length: cards }, (_, index) => (
            <Skeleton key={index} className="h-24 w-full rounded-xl" />
          ))}
        </div>
      ))}
    </div>
  )
}
