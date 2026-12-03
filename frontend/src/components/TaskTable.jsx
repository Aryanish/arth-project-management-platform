import { Link } from 'react-router-dom'
import { formatDate, isOverdue } from '../utils/format'
import { Avatar, PriorityBadge, StatusBadge } from './ui/Badges'

function DueDate({ task }) {
  const overdue = isOverdue(task)
  return (
    <span className={overdue ? 'font-medium text-rose-600' : 'text-slate-600'}>
      {formatDate(task.due_date)}
      {overdue && ' · overdue'}
    </span>
  )
}

function Assignee({ user }) {
  if (!user) return <span className="text-slate-400">Unassigned</span>
  return (
    <span className="flex items-center gap-2">
      <Avatar name={user.name} size="sm" />
      <span className="truncate">{user.name}</span>
    </span>
  )
}

export default function TaskTable({ tasks, showProject = false }) {
  return (
    <>
      {/* Desktop table */}
      <div className="hidden overflow-x-auto md:block">
        <table className="min-w-full divide-y divide-slate-100 text-sm">
          <thead className="bg-surface/40 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Task</th>
              {showProject && <th className="px-4 py-3">Project</th>}
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Priority</th>
              <th className="px-4 py-3">Assignee</th>
              <th className="px-4 py-3">Due</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/50">
            {tasks.map((task) => (
              <tr key={task.id} className="transition-colors hover:bg-surface/60">
                <td className="max-w-xs px-4 py-3">
                  <Link to={`/tasks/${task.id}`} className="font-medium text-slate-900 hover:text-indigo-600">
                    {task.title}
                  </Link>
                  {task.description && (
                    <p className="mt-0.5 truncate text-xs text-slate-500">{task.description}</p>
                  )}
                </td>
                {showProject && (
                  <td className="px-4 py-3">
                    <Link to={`/projects/${task.project.id}`} className="text-slate-600 hover:text-indigo-600">
                      {task.project.name}
                    </Link>
                  </td>
                )}
                <td className="px-4 py-3">
                  <StatusBadge status={task.status} />
                </td>
                <td className="px-4 py-3">
                  <PriorityBadge priority={task.priority} />
                </td>
                <td className="px-4 py-3">
                  <Assignee user={task.assignee} />
                </td>
                <td className="whitespace-nowrap px-4 py-3">
                  <DueDate task={task} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile cards */}
      <ul className="divide-y divide-slate-100 md:hidden">
        {tasks.map((task) => (
          <li key={task.id}>
            <Link to={`/tasks/${task.id}`} className="block space-y-2 px-4 py-3 hover:bg-surface/60">
              <div className="flex items-start justify-between gap-3">
                <p className="font-medium text-slate-900">{task.title}</p>
                <StatusBadge status={task.status} />
              </div>
              {task.description && <p className="line-clamp-2 text-xs text-slate-500">{task.description}</p>}
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
                <PriorityBadge priority={task.priority} />
                {showProject && <span className="text-slate-500">{task.project.name}</span>}
                <Assignee user={task.assignee} />
                <DueDate task={task} />
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </>
  )
}
