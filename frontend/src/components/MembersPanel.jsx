import { useState } from 'react'
import { useToast } from '../hooks/useToast'
import { projectService } from '../services/projectService'
import { formatDate } from '../utils/format'
import { validators } from '../utils/validation'
import { Avatar, OwnerBadge } from './ui/Badges'
import Button from './ui/Button'
import ConfirmDialog from './ui/ConfirmDialog'
import { Input } from './ui/FormField'
import { Card, CardHeader } from './ui/Layout'

export default function MembersPanel({ project, onChanged }) {
  const toast = useToast()
  const canManage = project.permissions.can_manage_members
  const [email, setEmail] = useState('')
  const [emailError, setEmailError] = useState(null)
  const [adding, setAdding] = useState(false)
  const [pendingRemoval, setPendingRemoval] = useState(null)
  const [removing, setRemoving] = useState(false)

  const handleAdd = async (event) => {
    event.preventDefault()
    const error = validators.email(email)
    setEmailError(error)
    if (error) return

    setAdding(true)
    try {
      const member = await projectService.addMember(project.id, { email: email.trim() })
      toast.success(`${member.name} was added to the project`)
      setEmail('')
      onChanged()
    } catch (err) {
      setEmailError(err.message)
    } finally {
      setAdding(false)
    }
  }

  const handleRemove = async () => {
    setRemoving(true)
    try {
      await projectService.removeMember(project.id, pendingRemoval.user_id)
      toast.success(`${pendingRemoval.name} was removed. Their open tasks are now unassigned.`)
      setPendingRemoval(null)
      onChanged()
    } catch (err) {
      toast.error(err.message)
    } finally {
      setRemoving(false)
    }
  }

  return (
    <Card>
      <CardHeader title={`Members (${project.members.length})`} />
      {canManage && (
        <form onSubmit={handleAdd} noValidate className="flex items-start gap-2 border-b border-slate-100 p-4">
          <div className="flex-1">
            <Input
              type="email"
              placeholder="teammate@example.com"
              aria-label="Email of the user to add"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value)
                setEmailError(null)
              }}
              error={emailError}
            />
          </div>
          <Button type="submit" loading={adding}>
            Add
          </Button>
        </form>
      )}
      <ul className="divide-y divide-slate-100">
        {project.members.map((member) => (
          <li key={member.user_id} className="flex items-center gap-3 px-4 py-3">
            <Avatar name={member.name} />
            <div className="min-w-0 flex-1">
              <p className="flex items-center gap-2 truncate text-sm font-medium text-slate-900">
                {member.name}
                {member.is_owner && <OwnerBadge />}
              </p>
              <p className="truncate text-xs text-slate-500">
                {member.email} · joined {formatDate(member.joined_at)}
              </p>
            </div>
            {canManage && !member.is_owner && (
              <Button variant="ghost" size="sm" onClick={() => setPendingRemoval(member)}>
                Remove
              </Button>
            )}
          </li>
        ))}
      </ul>
      {!canManage && (
        <p className="border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
          Only the project owner can add or remove members.
        </p>
      )}

      <ConfirmDialog
        open={Boolean(pendingRemoval)}
        title="Remove member"
        message={`Remove ${pendingRemoval?.name} from this project? Tasks assigned to them that are not completed will become unassigned.`}
        confirmLabel="Remove member"
        loading={removing}
        onConfirm={handleRemove}
        onClose={() => setPendingRemoval(null)}
      />
    </Card>
  )
}
