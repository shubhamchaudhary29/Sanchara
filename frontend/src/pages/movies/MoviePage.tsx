import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { fetchMovieShows } from '../../api/movies'
import type { Event } from '../../api/types'
import { Alert, Button } from '../../components/ui'
import { formatPrice, formatTime } from '../../lib/format'

/** A show with this many seats or fewer left is "filling fast". */
export const FILLING_FAST = 20

/** "2027-01-28" in the viewer's own time zone, so shows group by the day people see. */
const dayKey = (iso: string) => new Intl.DateTimeFormat('en-CA', { year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(iso))
const dayParts = (iso: string) => {
  const d = new Date(iso)
  return {
    weekday: d.toLocaleDateString('en-IN', { weekday: 'short' }),
    day: d.toLocaleDateString('en-IN', { day: 'numeric' }),
    month: d.toLocaleDateString('en-IN', { month: 'short' }),
  }
}

function groupBy<T>(items: T[], key: (item: T) => string): Map<string, T[]> {
  const groups = new Map<string, T[]>()
  for (const item of items) {
    const k = key(item)
    groups.set(k, [...(groups.get(k) ?? []), item])
  }
  return groups
}

export default function MoviePage() {
  const { title = '' } = useParams()
  const query = useQuery({ queryKey: ['movie-shows', title], queryFn: () => fetchMovieShows(title) })
  const [picked, setPicked] = useState<string | null>(null)

  const heading = <h2 className="font-display text-4xl font-bold">{title}</h2>

  if (query.isPending) return <div className="h-40 animate-pulse rounded-3xl bg-white/10" aria-busy="true" aria-label="Loading shows" />
  if (query.isError) {
    return (
      <div className="space-y-4">
        {heading}
        <Alert>{query.error.message}</Alert>
        <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
      </div>
    )
  }

  const shows = [...query.data.items].sort((a, b) => a.starts_at.localeCompare(b.starts_at))
  const days = groupBy(shows, (s) => dayKey(s.starts_at))
  const day = picked && days.has(picked) ? picked : [...days.keys()][0]
  const cinemas = groupBy(days.get(day) ?? [], (s) => s.venue)

  return (
    <div className="space-y-6">
      <div>
        <Link to="/movies" className="text-sm font-semibold opacity-80 hover:opacity-100">← All movies</Link>
        {heading}
      </div>

      {shows.length === 0 ? (
        <p className="text-lg">No upcoming shows for this movie.</p>
      ) : (
        <>
          <div role="group" aria-label="Pick a date" className="flex gap-2 overflow-x-auto pb-1">
            {[...days.entries()].map(([key, list]) => {
              const p = dayParts(list[0].starts_at)
              const on = key === day
              return (
                <button
                  key={key}
                  type="button"
                  aria-pressed={on}
                  onClick={() => setPicked(key)}
                  className={`flex min-w-16 flex-col items-center rounded-2xl px-3 py-2 tabular-nums ${
                    on ? 'bg-[var(--accent)] text-[var(--on-accent)]' : 'bg-white/5 ring-1 ring-white/15 hover:bg-white/10'
                  }`}
                >
                  <span className="text-xs font-semibold uppercase">{p.weekday}</span>
                  <span className="text-2xl font-bold">{p.day}</span>
                  <span className="text-xs">{p.month}</span>
                </button>
              )
            })}
          </div>

          <div className="space-y-4">
            {[...cinemas.entries()].map(([venue, list]) => (
              <article key={venue} aria-labelledby={`cinema-${venue}`} className="rounded-3xl bg-white/5 p-5 ring-1 ring-white/10">
                <h3 id={`cinema-${venue}`} className="text-xl font-bold">{venue}</h3>
                <p className="text-sm opacity-80">From {formatPrice(Math.min(...list.map((s) => Number(s.ticket_price))))}</p>
                <ul className="mt-3 flex flex-wrap gap-2">
                  {list.map((s) => <li key={s.id}><Showtime show={s} /></li>)}
                </ul>
              </article>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

function Showtime({ show }: { show: Event }) {
  const time = formatTime(show.starts_at)
  const chip = 'flex min-h-12 min-w-24 flex-col items-center justify-center rounded-xl px-4 py-1 tabular-nums'
  if (show.seats_available === 0 || !show.can_book) {
    return (
      <span aria-disabled="true" className={`${chip} cursor-not-allowed opacity-60 ring-1 ring-white/20`}>
        <span className="line-through">{time}</span>
        <span className="text-xs">{show.seats_available === 0 ? 'Sold out' : 'Closed'}</span>
      </span>
    )
  }
  const filling = show.seats_available <= FILLING_FAST
  return (
    <Link to={`/movies/${encodeURIComponent(show.name)}/book/${show.id}`} className={`${chip} font-semibold ring-1 ring-[var(--accent)] hover:bg-[var(--accent)] hover:text-[var(--on-accent)]`}>
      <span>{time}</span>
      {filling && <span className="text-xs font-normal">Filling fast</span>}
    </Link>
  )
}
