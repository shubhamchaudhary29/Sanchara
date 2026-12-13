import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { CATEGORIES } from '../lib/categories'
import CategoryIcon from './CategoryIcon'
import ErrorDialog from './ErrorDialog'

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `rounded-full px-4 py-2 text-sm font-semibold transition ${
    isActive ? 'bg-ink text-paper' : 'text-ink-soft hover:text-ink'
  }`

const navClass = ({ isActive }: { isActive: boolean }) =>
  `flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs font-semibold sm:min-h-0 sm:flex-row sm:rounded-full sm:px-4 sm:py-2 sm:text-sm ${
    isActive ? 'text-saffron-dark sm:bg-ink sm:text-paper' : 'text-ink-soft hover:text-ink'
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
            <>
              <nav
                aria-label="Main"
                className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-line bg-card sm:static sm:flex sm:gap-1 sm:border-0 sm:bg-transparent"
              >
                {CATEGORIES.map((c) => (
                  <NavLink key={c.key} to={c.path} className={navClass}>
                    <CategoryIcon category={c.key} className="h-5 w-5 sm:hidden" />
                    {c.label}
                  </NavLink>
                ))}
                <NavLink to="/bookings" className={navClass}>My bookings</NavLink>
              </nav>
              <div className="flex items-center gap-1">
                {isAdmin ? (
                  <NavLink to="/admin" className={linkClass}>Admin</NavLink>
                ) : (
                  <NavLink to="/sell" className={linkClass}>Sell on Sanchara</NavLink>
                )}
                <button
                  onClick={() => { logout(); navigate('/login') }}
                  className="rounded-full px-4 py-2 text-sm font-semibold text-ink-soft hover:text-rose"
                >
                  Log out
                </button>
              </div>
            </>
          ) : (
            <nav className="flex gap-1">
              <NavLink to="/login" className={linkClass}>Log in</NavLink>
              <NavLink to="/register" className={linkClass}>Sign up</NavLink>
            </nav>
          )}
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-5 py-8 pb-24 sm:pb-8">
        <Outlet />
        <ErrorDialog />
      </main>
      <footer className="mx-auto max-w-6xl px-5 pb-10 text-xs text-ink-soft">
        Movie titles from TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB.
      </footer>
    </div>
  )
}
