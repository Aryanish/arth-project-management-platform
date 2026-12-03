import { useEffect, useState } from 'react'
import { TASK_PRIORITIES, TASK_STATUSES } from '../utils/constants'
import { fromDateInput, toDateInput, todayInput } from '../utils/format'
import { runValidation, validators } from '../utils/validation'
import Button from './ui/Button'
import { ErrorAlert } from './ui/Feedback'
import { Input, Select, Textarea } from './ui/FormField'
import Modal from './ui/Modal'

function initialForm(task) {
  return {
    title: task?.title || '',
    description: task?.description || '',
    assignee_id: task?.assignee?.id || '',
    priority: task?.priority || 'Medium',
    status: task?.status || 'Todo',
    due_date: toDateInput(task?.due_date),
  }
}

/** Create (no `task`) or edit (with `task`) form. Assignees are limited to project members. */
export default function TaskFormModal({ open, task, members, onClose, onSubmit }) {
  const isEdit = Boolean(task)
  const [form, setForm] = useState(initialForm(task))
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!open) return
    setForm(initialForm(task))
    setErrors({})
    setSubmitError(null)
  }, [open, task])

  const update = (field) => (event) => {
    setForm((current) => ({ ...current, [field]: event.target.value }))
    setErrors((current) => ({ ...current, [field]: null }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    const dueDateChanged = form.due_date !== toDateInput(task?.due_date)
    const found = runValidation({
      title: () =>
        validators.required(form.title, 'Title') ||
        validators.minLength(form.title, 2, 'Title') ||
        validators.maxLength(form.title, 200, 'Title'),
      description: () => validators.maxLength(form.description, 5000, 'Description'),
      due_date: () => (dueDateChanged ? validators.notPastDate(form.due_date) : null),
    })
    setErrors(found)
    if (Object.keys(found).length) return

    const payload = {
      title: form.title.trim(),
      description: form.description.trim() || null,
      assignee_id: form.assignee_id || null,
      priority: form.priority,
      due_date: fromDateInput(form.due_date),
    }
    if (isEdit) {
      payload.status = form.status
      if (!dueDateChanged) delete payload.due_date
    }

    setSubmitting(true)
    setSubmitError(null)
    try {
      await onSubmit(payload)
      onClose()
    } catch (error) {
      setErrors(error.fieldErrors || {})
      setSubmitError(error)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title={isEdit ? 'Edit task' : 'Create task'}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" form="task-form" loading={submitting}>
            {isEdit ? 'Save changes' : 'Create task'}
          </Button>
        </>
      }
    >
      <form id="task-form" onSubmit={handleSubmit} noValidate className="space-y-4">
        <ErrorAlert error={submitError} />
        <Input
          label="Title"
          value={form.title}
          onChange={update('title')}
          error={errors.title}
          maxLength={200}
          required
          autoFocus
        />
        <Textarea
          label="Description"
          value={form.description}
          onChange={update('description')}
          error={errors.description}
          hint="Required before the task can be marked Completed."
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <Select label="Assignee" value={form.assignee_id} onChange={update('assignee_id')} error={errors.assignee_id}>
            <option value="">Unassigned</option>
            {members.map((member) => (
              <option key={member.user_id} value={member.user_id}>
                {member.name} ({member.email})
              </option>
            ))}
          </Select>
          <Select label="Priority" value={form.priority} onChange={update('priority')} required>
            {TASK_PRIORITIES.map((priority) => (
              <option key={priority}>{priority}</option>
            ))}
          </Select>
          <Input
            label="Due date"
            type="date"
            min={isEdit ? undefined : todayInput()}
            value={form.due_date}
            onChange={update('due_date')}
            error={errors.due_date}
          />
          {isEdit && (
            <Select label="Status" value={form.status} onChange={update('status')} required>
              {TASK_STATUSES.map((status) => (
                <option key={status}>{status}</option>
              ))}
            </Select>
          )}
        </div>
      </form>
    </Modal>
  )
}
