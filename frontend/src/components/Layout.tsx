import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import ErrorDialog from './ErrorDialog'

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `rounded-full px-4 py-2 text-sm font-semibold transition ${
    isActive ? 'bg-ink text-paper' : 'text-ink-soft hover:text-ink'
  }`

export default function Layout() {
  const { isLoggedIn, isAdmin, logout } = useAuth()
  const navigate = useNavigate()

  return (
    <div className="min-h-screen">
      <header className="border-b border-line bg-paper/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-4">
          <NavLink to="/" className="flex items-baseline gap-2">
            <span className="font-display text-2xl font-bold">Sanchara</span>
            <span className="hidden text-xs font-semibold uppercase tracking-[0.2em] text-saffron sm:inline">
              tickets
            </span>
          </NavLink>
          {isLoggedIn ? (
            <nav className="flex flex-wrap items-center gap-1">
              <NavLink to="/" end className={linkClass}>Events</NavLink>
              <NavLink to="/bookings" className={linkClass}>My bookings</NavLink>
              {isAdmin && <NavLink to="/admin" className={linkClass}>Admin</NavLink>}
              <button
                onClick={() => { logout(); navigate('/login') }}
                className="ml-2 rounded-full px-4 py-2 text-sm font-semibold text-ink-soft hover:text-rose"
              >
                Log out
              </button>
            </nav>
          ) : (
            <nav className="flex gap-1">
              <NavLink to="/login" className={linkClass}>Log in</NavLink>
              <NavLink to="/register" className={linkClass}>Sign up</NavLink>
            </nav>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-5 py-8">
        <Outlet />
        <ErrorDialog />
      </main>
      <footer className="mx-auto max-w-6xl px-5 pb-10 text-xs text-ink-soft">
        Movie titles from TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB.
      </footer>
    </div>
  )
}
