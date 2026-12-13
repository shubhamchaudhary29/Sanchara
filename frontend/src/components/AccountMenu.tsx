import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth/AuthContext'

/** Selling, admin and log out, tucked behind one button so the main nav fits on one line. */
export default function AccountMenu() {
  const { isAdmin, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return
    const onClick = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false)
        button.current?.focus()
      }
    }
    document.addEventListener('mousedown', onClick)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onClick)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const item = 'block w-full rounded-xl px-4 py-2.5 text-left text-sm font-semibold hover:bg-paper focus-visible:bg-paper'
  return (
    <div ref={box} className="relative">
      <button
        ref={button}
        type="button"
        aria-label="Account menu"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="grid h-10 w-10 place-items-center rounded-full bg-ink text-paper hover:bg-ink-soft"
      >
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <circle cx="12" cy="8" r="4" />
          <path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" strokeLinecap="round" />
        </svg>
      </button>
      {open && (
        <div role="menu" aria-label="Account" className="absolute right-0 z-50 mt-2 w-56 rounded-2xl bg-card p-2 shadow-xl ring-1 ring-line">
          {isAdmin ? (
            <Link role="menuitem" to="/admin" className={item} onClick={() => setOpen(false)}>Admin</Link>
          ) : (
            <Link role="menuitem" to="/sell" className={item} onClick={() => setOpen(false)}>Sell on Sanchara</Link>
          )}
          <button
            role="menuitem"
            type="button"
            className={`${item} text-rose`}
            onClick={() => {
              setOpen(false)
              logout()
              navigate('/login')
            }}
          >
            Log out
          </button>
          <button
            role="menuitem"
            type="button"
            className={`${item} text-rose`}
            onClick={async () => {
              setOpen(false)
              try {
                // Ends every session of this account, on every device.
                await api.request('/api/auth/logout-all', { method: 'POST', quiet: true })
              } finally {
                logout()
                navigate('/login')
              }
            }}
          >
            Log out everywhere
          </button>
        </div>
      )}
    </div>
  )
}
