import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import ActivityTimeline from '../components/ActivityTimeline'
import MembersPanel from '../components/MembersPanel'
import ProjectFormModal from '../components/ProjectFormModal'
import TaskFormModal from '../components/TaskFormModal'
import ProjectTasksPanel from '../components/tasks/ProjectTasksPanel'
import { Avatar } from '../components/ui/Badges'
import AvatarStack from '../components/ui/AvatarStack'
import Button from '../components/ui/Button'
import ConfirmDialog from '../components/ui/ConfirmDialog'
import { EmptyState, ErrorAlert } from '../components/ui/Feedback'
import { Card, CardHeader, PageHeader } from '../components/ui/Layout'
import ProgressBar from '../components/ui/ProgressBar'
import { PageLoader } from '../components/ui/Spinner'
import { useAsync } from '../hooks/useAsync'
import { useToast } from '../hooks/useToast'
import { projectService } from '../services/projectService'
import { taskService } from '../services/taskService'
import { formatDate } from '../utils/format'

function SummaryPill({ label, value, className }) {
  return (
    <div className={`rounded-xl px-3 py-2 text-center ring-1 ring-inset ring-white/20 ${className}`}>
      <p className="text-lg font-semibold">{value}</p>
      <p className="text-xs">{label}</p>
    </div>
  )
}

export default function ProjectDetailsPage() {
  const { projectId } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const [editing, setEditing] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [creatingTask, setCreatingTask] = useState(false)
  const [activityKey, setActivityKey] = useState(0)
  const [tasksKey, setTasksKey] = useState(0)

  const project = useAsync(() => projectService.get(projectId), [projectId])
  const fetchTasks = useCallback((params) => taskService.listForProject(projectId, params), [projectId])

  if (project.loading && !project.data) return <PageLoader label="Loading project…" />
  if (project.error && !project.data) {
    return (
      <div className="space-y-4">
        <ErrorAlert error={project.error} onRetry={project.error.status >= 500 ? project.reload : undefined} />
        <Link to="/projects" className="text-sm font-medium text-indigo-600 hover:text-indigo-500">
          ← Back to projects
        </Link>
      </div>
    )
  }

  const data = project.data
  const { permissions, task_summary: summary } = data

  const refreshActivity = () => setActivityKey((key) => key + 1)

  // A task changed from inside the task views: refresh the summary counts and the timeline.
  const handleTasksChanged = () => {
    project.reload()
    refreshActivity()
  }

  const refreshAll = () => {
    project.reload()
    setTasksKey((key) => key + 1)
    refreshActivity()
  }

  const handleUpdate = async (payload) => {
    await projectService.update(projectId, payload)
    toast.success('Project updated')
    project.reload()
    refreshActivity()
  }

  const handleDelete = async () => {
    setDeleting(true)
    try {
      await projectService.remove(projectId)
      toast.success('Project deleted')
      navigate('/projects', { replace: true })
    } catch (error) {
      toast.error(error.message)
      setDeleting(false)
      setConfirmDelete(false)
    }
  }

  const handleCreateTask = async (payload) => {
    const task = await taskService.create(projectId, payload)
    toast.success(`Task "${task.title}" created`)
    refreshAll()
  }

  return (
    <>
      <PageHeader
        breadcrumb={
          <Link to="/projects" className="hover:text-slate-700">
            Projects
          </Link>
        }
        title={data.name}
        description={data.description || 'No description'}
        actions={
          <>
            {permissions.can_update && (
              <Button variant="secondary" onClick={() => setEditing(true)}>
                Edit
              </Button>
            )}
            {permissions.can_delete && (
              <Button variant="danger" onClick={() => setConfirmDelete(true)}>
                Delete
              </Button>
            )}
            {permissions.can_create_task && <Button onClick={() => setCreatingTask(true)}>+ New task</Button>}
          </>
        }
      />

      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="space-y-5 p-5">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-3">
                <Avatar name={data.owner.name} size="lg" />
                <div>
                  <p className="text-xs text-slate-500">Owner</p>
                  <p className="text-sm font-medium text-slate-900">{data.owner.name}</p>
                  <p className="text-xs text-slate-500">Created {formatDate(data.created_at)}</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <AvatarStack users={data.members.map((member) => ({ id: member.user_id, name: member.name }))} />
                <span className="text-xs text-slate-500">
                  {data.members.length} member{data.members.length === 1 ? '' : 's'}
                </span>
              </div>
            </div>
            <ProgressBar value={summary.completed} max={summary.total} label="Completed" />
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              <SummaryPill label="Total" value={summary.total} className="bg-slate-100 text-slate-700" />
              <SummaryPill label="Todo" value={summary.todo} className="bg-slate-50 text-slate-600" />
              <SummaryPill label="Active" value={summary.in_progress} className="bg-amber-50 text-amber-700" />
              <SummaryPill label="Done" value={summary.completed} className="bg-emerald-50 text-emerald-700" />
            </div>
          </div>
        </Card>

        <MembersPanel project={data} onChanged={refreshAll} />
      </div>

      <Card className="mt-6">
        <CardHeader title="Tasks" />
        <ProjectTasksPanel
          fetchTasks={fetchTasks}
          scopeKey={projectId}
          reloadKey={tasksKey}
          projectId={projectId}
          canCreate={permissions.can_create_task}
          onChanged={handleTasksChanged}
          emptyState={
            <EmptyState
              icon="✅"
              title="No tasks in this project"
              description="Break the work down into tasks and assign them to members."
              action={
                permissions.can_create_task && (
                  <Button onClick={() => setCreatingTask(true)}>Create the first task</Button>
                )
              }
            />
          }
        />
      </Card>

      <div className="mt-6">
        <ActivityTimeline
          projectId={projectId}
          canViewAudit={permissions.can_view_audit}
          reloadKey={activityKey}
        />
      </div>

      <ProjectFormModal open={editing} project={data} onClose={() => setEditing(false)} onSubmit={handleUpdate} />
      <TaskFormModal
        open={creatingTask}
        members={data.members}
        onClose={() => setCreatingTask(false)}
        onSubmit={handleCreateTask}
      />
      <ConfirmDialog
        open={confirmDelete}
        title="Delete project"
        message={`Delete "${data.name}"? All of its tasks and memberships will be permanently removed.`}
        confirmLabel="Delete project"
        loading={deleting}
        onConfirm={handleDelete}
        onClose={() => setConfirmDelete(false)}
      />
    </>
  )
}
