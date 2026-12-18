import { createPortal } from 'react-dom'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { API_ERROR_EVENT, ApiError } from '../api'

type Copy = { title: string; line: string; action: 'home' | 'retry' }

function copyFor(error: ApiError): Copy {
  if (error.status === 403) {
    return { title: 'Forbidden', line: "Your account doesn't have access to this.", action: 'home' }
  }
  if (error.status === 0) {
    return { title: "You're offline", line: "We couldn't reach Sanchara. Check your connection.", action: 'retry' }
  }
  return {
    title: 'Something went wrong',
    line: "It's on our side, not yours. Check My bookings before trying again.",
    action: 'retry',
  }
}

/** One app-wide pop-up for errors no page handles itself: 403, 5xx and being offline. */
export default function ErrorDialog() {
  const [error, setError] = useState<ApiError | null>(null)
  const navigate = useNavigate()
  const action = useRef<HTMLButtonElement>(null)
  const returnFocus = useRef<Element | null>(null)

  useEffect(() => {
    const show = (event: Event) => {
      returnFocus.current = document.activeElement
      setError((event as CustomEvent<ApiError>).detail)
    }
    window.addEventListener(API_ERROR_EVENT, show)
    return () => window.removeEventListener(API_ERROR_EVENT, show)
  }, [])

  useEffect(() => {
    if (!error) return
    action.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && close()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  function close() {
    setError(null)
    ;(returnFocus.current as HTMLElement | null)?.focus?.()
  }

  // aria-modal alone doesn't stop Tab reaching the page behind; inert does.
  useEffect(() => {
    if (!error) return
    const behind = [...document.body.children].filter((el) => !el.hasAttribute('data-error-dialog'))
    for (const el of behind) el.setAttribute('inert', '')
    return () => behind.forEach((el) => el.removeAttribute('inert'))
  }, [error])

  if (!error) return null
  const copy = copyFor(error)
  const code = error.status === 0 ? 'Offline' : String(error.status)

  return createPortal(
    <div data-error-dialog="" className="fixed inset-0 z-50 grid place-items-center bg-ink/60 p-4">
      <div
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="error-title"
        aria-describedby="error-line"
        className="w-full max-w-md rounded-3xl bg-card p-8 text-center shadow-2xl"
      >
        <p className="font-display text-7xl font-bold tabular-nums text-rose">{code}</p>
        <h2 id="error-title" className="mt-2 text-2xl font-bold">{copy.title}</h2>
        <p id="error-line" className="mt-3 text-ink-soft">
          {error.status === 403 ? error.message : copy.line}
        </p>
        {error.status === 403 && <p className="mt-1 text-sm text-ink-soft">{copy.line}</p>}
        <button
          ref={action}
          onClick={() => {
            close()
            if (copy.action === 'home') navigate('/')
          }}
          className="mt-6 min-h-11 w-full rounded-full bg-ink px-6 py-3 font-semibold text-paper focus-visible:ring-2 focus-visible:ring-saffron focus-visible:ring-offset-2"
        >
          {copy.action === 'home' ? 'Go home' : 'Try again'}
        </button>
        {error.requestId && (
          <p className="mt-4 text-xs text-ink-soft">Reference: {error.requestId}</p>
        )}
      </div>
    </div>,
    document.body,
  )
}
