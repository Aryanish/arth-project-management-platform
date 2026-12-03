import { TASK_STATUSES } from '../../utils/constants'

/** Todo -> In Progress -> Completed, with the current step highlighted. Display only. */
export default function StatusStepper({ status }) {
  const current = TASK_STATUSES.indexOf(status)
  return (
    <ol aria-label="Task progress" className="flex items-center">
      {TASK_STATUSES.map((step, index) => {
        const done = index < current
        const active = index === current
        return (
          <li key={step} className="flex flex-1 items-center last:flex-none">
            <span className="flex flex-col items-center gap-1.5">
              <span
                aria-current={active ? 'step' : undefined}
                className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-semibold transition ${
                  done
                    ? 'bg-emerald-500 text-white shadow-[0_0_12px_rgb(16_185_129/0.5)]'
                    : active
                      ? 'logo-3d text-white'
                      : 'bg-slate-900/10 text-slate-500'
                }`}
              >
                {done ? '✓' : index + 1}
              </span>
              <span className={`text-[11px] font-medium ${active ? 'text-slate-900' : 'text-slate-500'}`}>
                {step}
              </span>
            </span>
            {index < TASK_STATUSES.length - 1 && (
              <span
                aria-hidden="true"
                className={`mx-2 mb-5 h-0.5 flex-1 rounded-full ${done ? 'bg-emerald-400' : 'bg-slate-900/10'}`}
              />
            )}
          </li>
        )
      })}
    </ol>
  )
}
