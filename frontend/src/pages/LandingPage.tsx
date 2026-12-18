import { Link } from 'react-router-dom'
import CategoryIcon from '../components/CategoryIcon'
import { CATEGORIES } from '../lib/categories'

const tone = {
  movie: 'bg-ink text-paper',
  train: 'bg-saffron-dark text-paper',
  bus: 'bg-mint text-paper',
  flight: 'bg-indigo text-paper',
}

const STEPS = [
  ['Pick what you need', 'A film tonight, a train home, a bus to the hills or a flight for work.'],
  ['Choose your seats', 'See exactly what is free. Trains and flights give you the next free berth or seat.'],
  ['Get your ticket', 'Pay securely and your ticket is in My bookings and in your inbox.'],
] as const

/** What a visitor sees first: what Sanchara is, then the way in. */
export default function LandingPage() {
  return (
    <div className="-my-8 space-y-20 pb-8">
      {/* Hero, painted edge to edge */}
      <section
        aria-label="Welcome"
        className="relative -mx-5 overflow-hidden bg-ink px-5 py-16 text-paper [box-shadow:0_0_0_100vmax_var(--color-ink)] [clip-path:inset(0_-100vmax)] sm:py-24"
      >
        <div className="mx-auto grid max-w-6xl items-center gap-12 lg:grid-cols-[1.2fr_1fr]">
          <div className="space-y-6">
            <p className="text-sm font-semibold tracking-[0.25em] text-saffron uppercase">Sanchara tickets</p>
            <h1 id="landing-title" className="font-display text-4xl leading-[1.05] font-bold sm:text-6xl">
              Movies, trains, buses and flights.{' '}
              <span className="text-saffron">One place, real seats.</span>
            </h1>
            <p className="max-w-xl text-lg text-paper/80">
              Pick a showtime or a route, choose the exact seat you want, and have your ticket in a minute. No two people
              ever get the same seat.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link to="/register" className="rounded-full bg-saffron px-8 py-4 text-lg font-bold text-ink hover:bg-saffron/90">
                Get started
              </Link>
              <Link to="/login" className="rounded-full px-8 py-4 text-lg font-semibold ring-1 ring-paper/40 hover:ring-paper">
                Log in
              </Link>
            </div>
          </div>
          <TicketStack />
        </div>
      </section>

      <section aria-labelledby="what-title" className="space-y-6">
        <h2 id="what-title" className="font-display text-3xl font-bold sm:text-4xl">One app for every journey</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {CATEGORIES.map((c) => (
            <Link key={c.key} to={c.path}
              className={`group flex min-h-48 flex-col justify-between rounded-[2rem] p-6 transition motion-safe:hover:-translate-y-1 ${tone[c.key]}`}>
              <CategoryIcon category={c.key} className="h-10 w-10" />
              <span>
                <span className="block font-display text-3xl font-bold">{c.label}</span>
                <span className="mt-1 block text-sm text-paper/85">{c.line}</span>
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section aria-labelledby="how-title" className="space-y-8">
        <h2 id="how-title" className="font-display text-3xl font-bold sm:text-4xl">How it works</h2>
        <ol className="grid gap-6 md:grid-cols-3">
          {STEPS.map(([title, text], i) => (
            <li key={title} className="space-y-3 rounded-3xl bg-card p-6 ring-1 ring-line">
              <span className="grid h-12 w-12 place-items-center rounded-full bg-saffron font-display text-xl font-bold text-ink" aria-hidden="true">
                {i + 1}
              </span>
              <h3 className="text-xl font-bold">{title}</h3>
              <p className="text-ink-soft">{text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="ready-title" className="rounded-[2rem] bg-saffron-dark p-8 text-paper sm:p-12">
        <div className="flex flex-wrap items-center justify-between gap-6">
          <div>
            <h2 id="ready-title" className="font-display text-3xl font-bold">Your next ticket is a minute away</h2>
            <p className="mt-1 text-paper/85">Sign up with your email or Google, then book.</p>
          </div>
          <Link to="/register" className="rounded-full bg-paper px-8 py-4 font-bold text-ink hover:bg-paper/90">
            Create your account
          </Link>
        </div>
      </section>
    </div>
  )
}

/** Four overlapping tickets, one per category: the whole idea in a picture. Decorative. */
function TicketStack() {
  const tickets = [
    { c: 'flight' as const, label: 'DEL → BOM', sub: 'Seat 14A', cls: 'bg-indigo rotate-[-8deg] translate-x-2' },
    { c: 'train' as const, label: 'NDLS → HWH', sub: 'Berth 32', cls: 'bg-saffron-dark rotate-[5deg] -translate-x-3' },
    { c: 'bus' as const, label: 'Delhi → Manali', sub: 'Seat 5', cls: 'bg-mint rotate-[-3deg] translate-x-5' },
    { c: 'movie' as const, label: 'Screen 1', sub: 'Seats H7, H8', cls: 'bg-paper text-ink rotate-[2deg]' },
  ]
  return (
    <div aria-hidden="true" className="relative mx-auto hidden h-96 w-full max-w-sm sm:block">
      {tickets.map((t, i) => (
        <div key={t.c} style={{ top: `${i * 76}px` }}
          className={`absolute inset-x-0 flex items-center gap-4 rounded-2xl px-5 py-4 shadow-2xl ${t.cls}`}>
          <CategoryIcon category={t.c} className="h-8 w-8 shrink-0" />
          <div className="flex-1">
            <p className="font-display text-lg font-bold">{t.label}</p>
            <p className="text-sm opacity-80">{t.sub}</p>
          </div>
          <div className="h-10 border-l-2 border-dashed border-current opacity-40" />
          <span className="font-mono text-xs opacity-70">ADMIT</span>
        </div>
      ))}
    </div>
  )
}
