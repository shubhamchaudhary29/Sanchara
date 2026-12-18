import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useAuth } from '../auth/AuthContext'
import { loadGoogle } from '../lib/googleSignIn'
import { Alert } from './ui'

/** "Continue with Google". Shown only when VITE_GOOGLE_CLIENT_ID is set. */
export default function GoogleButton() {
  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined
  const slot = useRef<HTMLDivElement>(null)
  const { signIn } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? '/'
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!clientId) return
    let cancelled = false
    loadGoogle()
      .then((google) => {
        if (cancelled || !slot.current) return
        google.accounts.id.initialize({
          client_id: clientId,
          callback: async ({ credential }) => {
            setError(null)
            try {
              const { access_token } = await api.request<{ access_token: string }>('/api/auth/google', {
                method: 'POST',
                body: { credential },
                quiet: true,
              })
              signIn(access_token)
              navigate(from, { replace: true })
            } catch (err) {
              setError(err instanceof ApiError ? err.message : 'Google sign-in failed. Please try again.')
            }
          },
        })
        slot.current.replaceChildren()
        google.accounts.id.renderButton(slot.current, {
          theme: 'outline',
          size: 'large',
          shape: 'pill',
          text: 'continue_with',
          width: 320,
        })
      })
      .catch(() => !cancelled && setError("Couldn't load Google sign-in. Use your email instead."))
    return () => {
      cancelled = true
    }
  }, [clientId, signIn, navigate, from])

  if (!clientId) return null
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3 text-xs font-semibold tracking-wider text-ink-soft uppercase">
        <span className="h-px flex-1 bg-line" /> or <span className="h-px flex-1 bg-line" />
      </div>
      {error && <Alert>{error}</Alert>}
      <div ref={slot} className="flex min-h-11 justify-center" />
    </div>
  )
}
