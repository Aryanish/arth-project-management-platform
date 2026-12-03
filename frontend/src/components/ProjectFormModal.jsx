import { useEffect, useState } from 'react'
import { runValidation, validators } from '../utils/validation'
import Button from './ui/Button'
import { ErrorAlert } from './ui/Feedback'
import { Input, Textarea } from './ui/FormField'
import Modal from './ui/Modal'

export default function ProjectFormModal({ open, project, onClose, onSubmit }) {
  const isEdit = Boolean(project)
  const [form, setForm] = useState({ name: '', description: '' })
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!open) return
    setForm({ name: project?.name || '', description: project?.description || '' })
    setErrors({})
    setSubmitError(null)
  }, [open, project])

  const update = (field) => (event) => {
    setForm((current) => ({ ...current, [field]: event.target.value }))
    setErrors((current) => ({ ...current, [field]: null }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    const found = runValidation({
      name: () =>
        validators.required(form.name, 'Project name') ||
        validators.minLength(form.name, 2, 'Project name') ||
        validators.maxLength(form.name, 150, 'Project name'),
      description: () => validators.maxLength(form.description, 2000, 'Description'),
    })
    setErrors(found)
    if (Object.keys(found).length) return

    setSubmitting(true)
    setSubmitError(null)
    try {
      await onSubmit({ name: form.name.trim(), description: form.description.trim() || null })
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
      title={isEdit ? 'Edit project' : 'Create project'}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" form="project-form" loading={submitting}>
            {isEdit ? 'Save changes' : 'Create project'}
          </Button>
        </>
      }
    >
      <form id="project-form" onSubmit={handleSubmit} noValidate className="space-y-4">
        <ErrorAlert error={submitError} />
        <Input
          label="Project name"
          value={form.name}
          onChange={update('name')}
          error={errors.name}
          maxLength={150}
          required
          autoFocus
        />
        <Textarea
          label="Description"
          value={form.description}
          onChange={update('description')}
          error={errors.description}
          maxLength={2000}
          placeholder="What is this project about?"
        />
      </form>
    </Modal>
  )
}
