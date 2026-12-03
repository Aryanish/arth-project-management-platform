import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import TaskFormModal from '../components/TaskFormModal'
import { Avatar, PriorityBadge, StatusBadge } from '../components/ui/Badges'
import Button from '../components/ui/Button'
import ConfirmDialog from '../components/ui/ConfirmDialog'
import DueChip from '../components/ui/DueChip'
import { ErrorAlert } from '../components/ui/Feedback'
import { Card, CardHeader, PageHeader } from '../components/ui/Layout'
import Spinner, { PageLoader } from '../components/ui/Spinner'
import StatusStepper from '../components/ui/StatusStepper'
import { useAsync } from '../hooks/useAsync'
import { useToast } from '../hooks/useToast'
import { projectService } from '../services/projectService'
import { taskService } from '../services/taskService'
import { TASK_STATUSES } from '../utils/constants'
import { formatDate, formatDateTime, isOverdue } from '../utils/format'

function Detail({ label, children }) {
  return (
    <div className="py-3 sm:grid sm:grid-cols-3 sm:gap-4">
      <dt className="text-sm text-slate-500">{label}</dt>
      <dd className="mt-1 text-sm text-slate-900 sm:col-span-2 sm:mt-0">{children}</dd>
    </div>
  )
}

function Person({ user, empty = 'Unassigned' }) {
  if (!user) return <span className="text-slate-400">{empty}</span>
  return (
    <span className="flex items-center gap-2">
      <Avatar name={user.name} size="sm" />
      {user.name} <span className="text-slate-500">({user.email})</span>
    </span>
  )
}

export default function TaskDetailsPage() {
  const { taskId } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const [statusSaving, setStatusSaving] = useState(false)
  const [actionError, setActionError] = useState(null)
  const [editing, setEditing] = useState(false)
  const [members, setMembers] = useState([])
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const { data: task, loading, error, reload, setData } = useAsync(() => taskService.get(taskId), [taskId])

  if (loading && !task) return <PageLoader label="Loading task…" />
  if (error && !task) {
    return (
      <div className="space-y-4">
        <ErrorAlert error={error} onRetry={error.status >= 500 ? reload : undefined} />
        <Link to="/dashboard" className="text-sm font-medium text-indigo-600 hover:text-indigo-500">
          ← Back to dashboard
        </Link>
      </div>
    )
  }

  const { permissions } = task

  const handleStatusChange = async (event) => {
    const status = event.target.value
    setStatusSaving(true)
    setActionError(null)
    try {
      const updated = await taskService.update(task.id, { status })
      setData(updated)
      toast.success(`Status changed to ${updated.status}`)
    } catch (err) {
      setActionError(err)
    } finally {
      setStatusSaving(false)
    }
  }

  const openEdit = async () => {
    setActionError(null)
    try {
      setMembers(await projectService.listMembers(task.project.id))
      setEditing(true)
    } catch (err) {
      setActionError(err)
    }
  }

  const handleEdit = async (payload) => {
    const updated = await taskService.update(task.id, payload)
    setData(updated)
    toast.success('Task updated')
  }

  const handleDelete = async () => {
    setDeleting(true)
    try {
      await taskService.remove(task.id)
      toast.success('Task deleted')
      navigate(`/projects/${task.project.id}`, { replace: true })
    } catch (err) {
      setActionError(err)
      setDeleting(false)
      setConfirmDelete(false)
    }
  }

  const deleteHint =
    task.status !== 'Todo'
      ? 'Only Todo tasks can be deleted.'
      : 'Only the project owner can delete tasks.'

  return (
    <>
      <PageHeader
        breadcrumb={
          <Link to={`/projects/${task.project.id}`} className="hover:text-slate-700">
            ← {task.project.name}
          </Link>
        }
        title={task.title}
        actions={
          <>
            {permissions.can_update && (
              <Button variant="secondary" onClick={openEdit}>
                Edit
              </Button>
            )}
            <Button
              variant="danger"
              onClick={() => setConfirmDelete(true)}
              disabled={!permissions.can_delete}
              title={permissions.can_delete ? undefined : deleteHint}
            >
              Delete
            </Button>
          </>
        }
      />

      <section aria-label="Task summary" className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          { label: 'Status', content: <StatusBadge status={task.status} /> },
          { label: 'Priority', content: <PriorityBadge priority={task.priority} /> },
          {
            label: 'Due',
            content: task.due_date ? <DueChip task={task} /> : <span className="text-sm text-slate-400">No due date</span>,
          },
          {
            label: 'Assignee',
            content: task.assignee ? (
              <span className="flex items-center gap-2 text-sm font-medium text-slate-900">
                <Avatar name={task.assignee.name} size="sm" />
                {task.assignee.name}
              </span>
            ) : (
              <span className="text-sm text-slate-400">Unassigned</span>
            ),
          },
        ].map((tile) => (
          <div key={tile.label} className="glass lift rounded-2xl px-4 py-3">
            <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-slate-500">{tile.label}</p>
            {tile.content}
          </div>
        ))}
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Details" />
          <div className="px-5">
            <dl className="divide-y divide-slate-100">
              <Detail label="Description">
                {task.description ? (
                  <p className="whitespace-pre-wrap">{task.description}</p>
                ) : (
                  <span className="text-slate-400">No description</span>
                )}
              </Detail>
              <Detail label="Priority">
                <PriorityBadge priority={task.priority} />
              </Detail>
              <Detail label="Due date">
                <span className={isOverdue(task) ? 'font-medium text-rose-600' : undefined}>
                  {formatDate(task.due_date)}
                  {isOverdue(task) && ' (overdue)'}
                </span>
              </Detail>
              <Detail label="Assignee">
                <Person user={task.assignee} />
              </Detail>
              <Detail label="Created by">
                <Person user={task.creator} />
              </Detail>
              <Detail label="Created">{formatDateTime(task.created_at)}</Detail>
              <Detail label="Last updated">{formatDateTime(task.updated_at)}</Detail>
            </dl>
          </div>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Status" actions={statusSaving && <Spinner size="sm" className="text-indigo-600" />} />
            <div className="space-y-3 p-5">
              <StatusStepper status={task.status} />
              {permissions.can_update ? (
                <select
                  value={task.status}
                  onChange={handleStatusChange}
                  disabled={statusSaving}
                  aria-label="Change task status"
                  className="field block w-full rounded-lg border-0 py-2 pl-3 pr-8 text-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-indigo-600 disabled:opacity-60"
                >
                  {TASK_STATUSES.map((status) => (
                    <option key={status}>{status}</option>
                  ))}
                </select>
              ) : (
                <p className="text-xs text-slate-500">
                  Only the task creator or the assignee can change this task.
                </p>
              )}
              {permissions.can_update && task.status !== 'Completed' && !permissions.can_complete && (
                <p className="text-xs text-amber-700">
                  To complete this task it needs an assignee, a description and a due date.
                </p>
              )}
            </div>
          </Card>
          <ErrorAlert error={actionError} title={actionError?.status === 422 ? 'Cannot update task' : undefined} />
        </div>
      </div>

      <TaskFormModal
        open={editing}
        task={task}
        members={members}
        onClose={() => setEditing(false)}
        onSubmit={handleEdit}
      />
      <ConfirmDialog
        open={confirmDelete}
        title="Delete task"
        message={`Delete "${task.title}"? This cannot be undone.`}
        confirmLabel="Delete task"
        loading={deleting}
        onConfirm={handleDelete}
        onClose={() => setConfirmDelete(false)}
      />
    </>
  )
}
