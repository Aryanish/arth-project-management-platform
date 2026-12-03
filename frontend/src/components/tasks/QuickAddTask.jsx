import { useState } from 'react'
import { taskService } from '../../services/taskService'
import Button from '../ui/Button'

/** Inline "+ Add task" at the bottom of a board column. */
export default function QuickAddTask({ projectId, status, onCreated, onError }) {
  const [open, setOpen] = useState(false)
  const [title, setTitle] = useState('')
  const [saving, setSaving] = useState(false)

  const close = () => {
    setOpen(false)
    setTitle('')
  }

  const submit = async (event) => {
    event.preventDefault()
    const trimmed = title.trim()
    if (trimmed.length < 2) return
    setSaving(true)
    try {
      let task = await taskService.create(projectId, { title: trimmed })
      // New tasks always start as Todo; the In Progress column moves it straight away.
      if (status !== 'Todo') task = await taskService.update(task.id, { status })
      onCreated(task)
      close()
    } catch (error) {
      onError(error)
    } finally {
      setSaving(false)
    }
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="w-full rounded-xl border border-dashed border-slate-300 px-3 py-2 text-left text-sm text-slate-500 transition hover:border-indigo-300 hover:bg-surface/50 hover:text-indigo-600"
      >
        + Add task
      </button>
    )
  }

  return (
    <form onSubmit={submit} className="glass space-y-2 rounded-xl p-2">
      <input
        autoFocus
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        onKeyDown={(event) => event.key === 'Escape' && close()}
        placeholder="Task title"
        aria-label={`New ${status} task title`}
        maxLength={200}
        className="field block w-full rounded-lg border-0 px-3 py-2 text-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-indigo-600"
      />
      <div className="flex justify-end gap-2">
        <Button variant="ghost" size="sm" onClick={close}>
          Cancel
        </Button>
        <Button type="submit" size="sm" loading={saving} disabled={title.trim().length < 2}>
          Add
        </Button>
      </div>
    </form>
  )
}
