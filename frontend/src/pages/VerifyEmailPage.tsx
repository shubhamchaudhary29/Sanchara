import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth/AuthContext'
import { Alert, AuthCard, Button, Field } from '../components/ui'

const RESEND_WAIT = 60

/** Enter the 6-digit code from the sign-up email. The account is created when it's right. */
export default function VerifyEmailPage() {
  const [params] = useSearchParams()
  const email = params.get('email') ?? ''
  const navigate = useNavigate()
  const { signIn } = useAuth()
  const location = useLocation()
  // From Register the password comes along in memory; after a refresh we have to ask again.
  const carried = (location.state as { password?: string } | null)?.password ?? ''
  const [password, setPassword] = useState(carried)
  const [code, setCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [note, setNote] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  // Resend opens at `resendAt`; the clock ticks once a second to update the label.
  const [resendAt, setResendAt] = useState(() => Date.now() + RESEND_WAIT * 1000)
  const [now, setNow] = useState(() => Date.now())
  const wait = Math.max(0, Math.ceil((resendAt - now) / 1000))
  const setWait = (seconds: number) => {
    const t = Date.now()
    setNow(t)
    setResendAt(t + seconds * 1000)
  }

  useEffect(() => {
    if (wait <= 0) return
    const tick = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(tick)
  }, [wait])

  async function verify(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setNote(null)
    setBusy(true)
    try {
      const { access_token } = await api.request<{ access_token: string }>('/api/auth/verify-email', {
        method: 'POST',
        body: { email, code, password },
        quiet: true,
      })
      signIn(access_token)
      navigate('/', { replace: true })
    } catch (err) {
      if (err instanceof ApiError && err.code === 'CODE_EXPIRED') {
        setError('This code has expired or had too many tries. Ask for a new one below.')
      } else if (err instanceof ApiError && err.code === 'INVALID_CODE' && !carried) {
        setError("That code or password isn't right. Check both and try again.")
      } else if (err instanceof ApiError && err.status === 422) {
        setError('The code is the 6 digits in the email.')
      } else {
        setError(err instanceof ApiError ? err.message : 'Something went wrong. Please try again.')
      }
      setBusy(false)
    }
  }

  async function resend() {
    setError(null)
    setNote(null)
    try {
      await api.request('/api/auth/resend-code', { method: 'POST', body: { email }, quiet: true })
      setNote('A new code is on its way. The old one no longer works.')
      setCode('')
      setWait(RESEND_WAIT)
    } catch (err) {
      const retry = err instanceof ApiError ? (err.details as { retry_after?: number } | null)?.retry_after : undefined
      if (retry) setWait(retry)
      else setError(err instanceof ApiError ? err.message : 'Something went wrong. Please try again.')
    }
  }

  return (
    <AuthCard title="Check your email" subtitle={`We sent a 6-digit code to ${email || 'your email'}.`}>
      <form onSubmit={verify} className="space-y-4" noValidate>
        {error && <Alert>{error}</Alert>}
        {note && <Alert tone="success">{note}</Alert>}
        <Field
          id="code"
          label="6-digit code"
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
          inputMode="numeric"
          autoComplete="one-time-code"
          pattern="[0-9]{6}"
          maxLength={6}
          required
          className="w-full rounded-xl border border-line bg-card px-4 py-3 text-center font-mono text-3xl tracking-[0.5em] outline-none focus:border-saffron focus:ring-2 focus:ring-saffron/40"
        />
        {!carried && (
          <Field
            id="password"
            label="Password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        )}
        <Button type="submit" className="w-full !py-3 text-base" disabled={busy || code.length !== 6 || !password}>
          {busy ? 'Checking…' : 'Verify and continue'}
        </Button>
      </form>
      <div className="mt-6 space-y-2 text-center text-sm text-ink-soft">
        <p>
          Didn't get it? Check spam, or{' '}
          <button type="button" onClick={resend} disabled={wait > 0}
            className="font-semibold text-saffron-dark hover:underline disabled:text-ink-soft disabled:no-underline">
            {wait > 0 ? `Resend code in ${wait}s` : 'Resend code'}
          </button>
        </p>
        <p>
          Wrong address? <Link to="/register" className="font-semibold text-saffron-dark hover:underline">Start again</Link>
        </p>
      </div>
    </AuthCard>
  )
}
