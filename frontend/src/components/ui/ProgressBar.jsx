export default function ProgressBar({ value, max, label, className = '' }) {
  const percent = max ? Math.round((value / max) * 100) : 0
  return (
    <div className={className}>
      {label && (
        <div className="mb-1 flex justify-between text-xs text-slate-500">
          <span>{label}</span>
          <span className="font-medium text-slate-700">{percent}%</span>
        </div>
      )}
      <div
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={value}
        aria-label={label ?? 'Progress'}
        className="h-2 overflow-hidden rounded-full bg-slate-900/10 shadow-inner"
      >
        <div
          className="h-full rounded-full bg-gradient-to-r from-indigo-500 via-violet-500 to-emerald-400 shadow-[0_0_10px_rgb(99_102_241/0.55)] transition-[width] duration-500"
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  )
}
