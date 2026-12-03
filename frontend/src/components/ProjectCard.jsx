import { Link } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { formatDate, initials } from '../utils/format'
import { Avatar, OwnerBadge } from './ui/Badges'

export default function ProjectCard({ project }) {
  const { user } = useAuth()
  const isOwner = user?.id === project.owner.id

  return (
    <Link
      to={`/projects/${project.id}`}
      className="glass tilt group flex flex-col rounded-2xl p-5"
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden="true"
          className="logo-3d inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-sm font-bold text-white"
        >
          {initials(project.name)}
        </span>
        <h3 className="min-w-0 flex-1 break-words pt-1.5 font-semibold text-slate-900 group-hover:text-indigo-600">
          {project.name}
        </h3>
        {isOwner && <OwnerBadge />}
      </div>
      <p className="mt-2 line-clamp-2 min-h-10 text-sm text-slate-500">
        {project.description || 'No description'}
      </p>
      <div className="mt-4 flex items-center gap-2 text-sm text-slate-600">
        <Avatar name={project.owner.name} size="sm" />
        <span className="truncate">{project.owner.name}</span>
      </div>
      <dl className="mt-4 grid grid-cols-3 gap-2 border-t border-surface/70 pt-4 text-center text-xs">
        <div>
          <dt className="text-slate-500">Members</dt>
          <dd className="mt-0.5 text-sm font-semibold text-slate-900">{project.member_count}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Tasks</dt>
          <dd className="mt-0.5 text-sm font-semibold text-slate-900">{project.task_count}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Created</dt>
          <dd className="mt-0.5 text-sm font-semibold text-slate-900">{formatDate(project.created_at)}</dd>
        </div>
      </dl>
    </Link>
  )
}
