import { Link } from 'react-router-dom'
import { PriorityBadge, StatusBadge } from '../components/ui/Badges'
import ProgressRing from '../components/ui/ProgressRing'
import { Skeleton } from '../components/ui/Skeleton'
import { EmptyState, ErrorAlert } from '../components/ui/Feedback'
import { Card, CardHeader, StatCard } from '../components/ui/Layout'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { dashboardService } from '../services/dashboardService'
import { formatDate } from '../utils/format'

function percent(part, total) {
  return total ? `${Math.round((part / total) * 100)}%` : '0%'
}

export default function DashboardPage() {
  const { user } = useAuth()
  const { data: stats, loading, error, reload } = useAsync(() => dashboardService.stats(), [])

  return (
    <>
      <Card className="mb-6 overflow-hidden">
        <div className="relative flex flex-col gap-6 p-6 sm:flex-row sm:items-center sm:justify-between sm:p-8">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-violet-400/25 blur-3xl"
          />
          <div className="relative min-w-0">
            <h1 className="title-3d break-words text-3xl font-bold tracking-tight sm:text-4xl">
              {`Welcome back, ${user?.name?.split(' ')[0] ?? ''}`}
            </h1>
            <p className="mt-2 text-sm text-slate-600">Here is what is happening across your projects.</p>
            <div className="mt-5 flex flex-wrap gap-2">
              <Link
                to="/projects?new=1"
                className="btn-primary btn-3d inline-flex rounded-lg px-3.5 py-2 text-sm font-medium text-white"
              >
                + New project
              </Link>
              <Link
                to="/my-tasks"
                className="btn-glass btn-3d inline-flex rounded-lg px-3.5 py-2 text-sm font-medium text-slate-700 ring-1 ring-inset ring-slate-300/70"
              >
                My tasks
              </Link>
            </div>
          </div>
          {stats && (
            <div className="relative flex items-center gap-4">
              <ProgressRing
                value={stats.completed_tasks}
                max={stats.total_tasks}
                label={`${percent(stats.completed_tasks, stats.total_tasks)} of tasks completed`}
              />
              <div className="text-sm">
                <p className="font-semibold text-slate-900">Overall progress</p>
                <p className="text-slate-500">
                  {stats.completed_tasks} of {stats.total_tasks} tasks done
                </p>
              </div>
            </div>
          )}
        </div>
      </Card>

      {loading && !stats && (
        <div role="status" aria-label="Loading dashboard" className="grid grid-cols-2 gap-4 lg:grid-cols-5">
          {Array.from({ length: 5 }, (_, index) => (
            <Skeleton key={index} className="h-28 rounded-2xl" />
          ))}
        </div>
      )}
      {error && <ErrorAlert error={error} onRetry={reload} />}

      {stats && (
        <div className="space-y-6">
          <section aria-label="Statistics" className="grid grid-cols-2 gap-4 lg:grid-cols-5">
            <StatCard label="Total Projects" value={stats.total_projects} hint="member of" />
            <StatCard
              label="Active Projects"
              value={stats.active_projects}
              hint="open tasks"
              accent="sky"
            />
            <StatCard label="Total Tasks" value={stats.total_tasks} hint="all" accent="violet" />
            <StatCard
              label="Completed Tasks"
              value={stats.completed_tasks}
              hint={percent(stats.completed_tasks, stats.total_tasks)}
              accent="emerald"
            />
            <StatCard
              label="Pending Tasks"
              value={stats.pending_tasks}
              hint={`${stats.my_open_tasks} mine`}
              accent="amber"
            />
          </section>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader
                title="Recent projects"
                actions={
                  <Link to="/projects" className="text-sm font-medium text-indigo-600 hover:text-indigo-500">
                    View all
                  </Link>
                }
              />
              {stats.recent_projects.length === 0 ? (
                <div className="p-4">
                  <EmptyState
                    icon="📁"
                    title="No projects yet"
                    description="Create a project or ask a teammate to add you to one."
                    action={
                      <Link
                        to="/projects?new=1"
                        className="btn-primary btn-3d inline-flex rounded-lg px-3.5 py-2 text-sm font-medium text-white"
                      >
                        Create project
                      </Link>
                    }
                  />
                </div>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {stats.recent_projects.map((project) => (
                    <li key={project.id}>
                      <Link
                        to={`/projects/${project.id}`}
                        className="flex items-center justify-between gap-3 px-5 py-3 hover:bg-surface/60"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-slate-900">{project.name}</p>
                          <p className="text-xs text-slate-500">
                            {project.member_count} members · {project.task_count} tasks
                          </p>
                        </div>
                        <span className="shrink-0 text-xs text-slate-500">{formatDate(project.created_at)}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card>
              <CardHeader
                title="Recently updated tasks"
                actions={
                  <Link to="/my-tasks" className="text-sm font-medium text-indigo-600 hover:text-indigo-500">
                    My tasks
                  </Link>
                }
              />
              {stats.recent_tasks.length === 0 ? (
                <div className="p-4">
                  <EmptyState icon="✅" title="No tasks yet" description="Tasks from your projects will appear here." />
                </div>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {stats.recent_tasks.map((task) => (
                    <li key={task.id}>
                      <Link
                        to={`/tasks/${task.id}`}
                        className="flex items-center justify-between gap-3 px-5 py-3 hover:bg-surface/60"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-slate-900">{task.title}</p>
                          <p className="truncate text-xs text-slate-500">
                            {task.project.name} · {task.assignee?.name ?? 'Unassigned'}
                          </p>
                        </div>
                        <div className="flex shrink-0 gap-1.5">
                          <PriorityBadge priority={task.priority} />
                          <StatusBadge status={task.status} />
                        </div>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
    </>
  )
}
