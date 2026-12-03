import { initials } from '../../utils/format'

/** Overlapping avatars with a "+N" overflow chip. */
export default function AvatarStack({ users, max = 4 }) {
  const shown = users.slice(0, max)
  const extra = users.length - shown.length
  const base =
    'inline-flex h-7 w-7 items-center justify-center rounded-full text-[10px] font-semibold ring-2 ring-surface'
  return (
    <div className="flex -space-x-2">
      {shown.map((user) => (
        <span key={user.id} title={user.name} className={`${base} bg-indigo-100 text-indigo-700`}>
          {initials(user.name) || '?'}
        </span>
      ))}
      {extra > 0 && <span className={`${base} bg-slate-200 text-slate-600`}>+{extra}</span>}
    </div>
  )
}
