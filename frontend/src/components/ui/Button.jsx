import Spinner from './Spinner'

const VARIANTS = {
  primary: 'btn-primary text-white focus-visible:outline-indigo-600',
  secondary: 'btn-glass text-slate-700 ring-1 ring-inset ring-slate-300/70 focus-visible:outline-slate-400',
  danger: 'btn-danger text-white focus-visible:outline-rose-600',
  ghost: 'text-slate-600 !shadow-none hover:bg-surface/60 focus-visible:outline-slate-400',
}

const SIZES = {
  sm: 'px-2.5 py-1.5 text-xs',
  md: 'px-3.5 py-2 text-sm',
  lg: 'px-4 py-2.5 text-sm',
}

export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled = false,
  className = '',
  type = 'button',
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded-lg font-medium btn-3d focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-60 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...props}
    >
      {loading && <Spinner size="sm" />}
      {children}
    </button>
  )
}
