import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import GoogleButton from '../components/GoogleButton'
import { Alert, AuthCard, Button, Field } from '../components/ui'

export default function RegisterPage() {
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const update = (field: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm((f) => ({ ...f, [field]: e.target.value }))

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setFieldErrors({})
    setSubmitting(true)
    try {
      // Quiet: this page shows its own errors (including a 503 when the email couldn't be sent).
      await api.request('/api/auth/register', { method: 'POST', body: form, quiet: true })
      // The password rides along in memory (router state), never in the URL: verifying needs it.
      navigate(`/verify-email?${new URLSearchParams({ email: form.email.trim() })}`, {
        state: { password: form.password },
      })
    } catch (err) {
      if (err instanceof ApiError && err.status === 422) setFieldErrors(err.fieldErrors())
      else setError(err instanceof ApiError ? err.message : 'Something went wrong. Please try again.')
      setSubmitting(false)
    }
  }

  return (
    <AuthCard title="Create your account" subtitle="We'll email you a code to make sure the address is yours.">
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error && <Alert>{error}</Alert>}
        <Field id="name" label="Name" autoComplete="name" required value={form.name}
          onChange={update('name')} error={fieldErrors.name} />
        <Field id="email" label="Email" type="email" autoComplete="email" required value={form.email}
          onChange={update('email')} error={fieldErrors.email} />
        <Field id="password" label="Password" type="password" autoComplete="new-password" required
          minLength={8} value={form.password} onChange={update('password')}
          error={fieldErrors.password} placeholder="At least 8 characters" />
        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? 'Creating account…' : 'Create account'}
        </Button>
      </form>
      <div className="mt-6">
        <GoogleButton />
      </div>
      <p className="mt-6 text-center text-sm text-ink-soft">
        Already have an account?{' '}
        <Link to="/login" className="font-semibold text-saffron hover:underline">
          Log in
        </Link>
      </p>
    </AuthCard>
  )
}
