import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Button from '../components/ui/Button'
import { ErrorAlert } from '../components/ui/Feedback'
import { Input } from '../components/ui/FormField'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { runValidation, validators } from '../utils/validation'

const EMPTY = { name: '', email: '', password: '', confirmPassword: '' }

export default function RegisterPage() {
  const { register } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const [form, setForm] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  const update = (field) => (event) => {
    setForm((current) => ({ ...current, [field]: event.target.value }))
    setErrors((current) => ({ ...current, [field]: null }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    const found = runValidation({
      name: () =>
        validators.required(form.name, 'Name') || validators.minLength(form.name, 2, 'Name'),
      email: () => validators.email(form.email),
      password: () => validators.password(form.password),
      confirmPassword: () =>
        form.confirmPassword !== form.password ? 'Passwords do not match' : null,
    })
    setErrors(found)
    if (Object.keys(found).length) return

    setSubmitting(true)
    setSubmitError(null)
    try {
      const email = form.email.trim().toLowerCase()
      await register({ name: form.name.trim(), email, password: form.password })
      toast.success('Registration successful')
      navigate('/login', { state: { registered: true, email } })
    } catch (error) {
      setErrors(error.fieldErrors || {})
      setSubmitError(error)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <h1 className="text-xl font-semibold text-slate-900">Create your account</h1>
      <p className="mt-1 text-sm text-slate-500">Start organising projects with your team.</p>

      <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
        <ErrorAlert error={submitError} title="Registration failed" />
        <Input label="Full name" autoComplete="name" value={form.name} onChange={update('name')} error={errors.name} required />
        <Input
          label="Email"
          type="email"
          autoComplete="email"
          value={form.email}
          onChange={update('email')}
          error={errors.email}
          required
        />
        <Input
          label="Password"
          type="password"
          autoComplete="new-password"
          value={form.password}
          onChange={update('password')}
          error={errors.password}
          hint="At least 8 characters, with a letter and a digit."
          required
        />
        <Input
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          value={form.confirmPassword}
          onChange={update('confirmPassword')}
          error={errors.confirmPassword}
          required
        />
        <Button type="submit" loading={submitting} className="w-full" size="lg">
          Create account
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-slate-500">
        Already have an account?{' '}
        <Link to="/login" className="font-medium text-indigo-600 hover:text-indigo-500">
          Log in
        </Link>
      </p>
    </>
  )
}
