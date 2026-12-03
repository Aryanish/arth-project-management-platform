/** Circular progress with the percentage in the middle. */
export default function ProgressRing({ value, max, size = 112, label }) {
  const percent = max ? Math.round((value / max) * 100) : 0
  const radius = (size - 14) / 2
  const circumference = 2 * Math.PI * radius
  return (
    <div
      role="img"
      aria-label={label ?? `${percent}% complete`}
      className="relative inline-flex shrink-0 items-center justify-center"
      style={{ width: size, height: size }}
    >
      <svg width={size} height={size} className="-rotate-90">
        <defs>
          <linearGradient id="ring-gradient" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#818cf8" />
            <stop offset="55%" stopColor="#8b5cf6" />
            <stop offset="100%" stopColor="#34d399" />
          </linearGradient>
        </defs>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" strokeWidth="10" className="stroke-slate-900/10" />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          strokeWidth="10"
          strokeLinecap="round"
          stroke="url(#ring-gradient)"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - percent / 100)}
          className="transition-[stroke-dashoffset] duration-700"
          style={{ filter: 'drop-shadow(0 0 6px rgb(99 102 241 / 0.5))' }}
        />
      </svg>
      <span className="title-3d absolute text-2xl font-bold">{percent}%</span>
    </div>
  )
}
