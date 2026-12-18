import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { fetchEvents, journeyQuery } from '../../api/events'
import type { Category, Event } from '../../api/types'
import { Alert, Button } from '../../components/ui'
import { categoryInfo } from '../../lib/categories'
import { dayOffset, formatDuration, formatPrice, formatTime, seatsLabel } from '../../lib/format'

type Transport = Exclude<Category, 'movie'>

const NAME_FILTER: Record<Transport, string> = {
  train: 'Train name or number',
  bus: 'Bus operator',
  flight: 'Airline or flight',
}
const FIELDS = ['origin', 'destination', 'date', 'q', 'min_price', 'max_price'] as const
type Fields = Record<(typeof FIELDS)[number], string>

const inputClass =
  'w-full rounded-2xl border border-line bg-card px-4 py-3 text-lg text-ink outline-none focus:border-[var(--accent)] focus:ring-2 focus:ring-[var(--accent)]/30'

export default function JourneysPage({ category }: { category: Transport }) {
  const [params, setParams] = useSearchParams()
  const label = categoryInfo(category).label
  const query = useQuery({
    queryKey: ['events', category, params.toString()],
    queryFn: () => fetchEvents(journeyQuery(category, params)),
    placeholderData: keepPreviousData,
  })

  return (
    <div className="space-y-6">
      <SearchCard category={category} params={params} onSearch={(fields) => {
        const next = new URLSearchParams()
        for (const key of FIELDS) if (fields[key].trim()) next.set(key, fields[key].trim())
        setParams(next)
      }} />

      {query.isPending ? (
        <div className="space-y-3" aria-busy="true" aria-label={`Loading ${label.toLowerCase()}`}>
          {[0, 1, 2].map((i) => <div key={i} className="h-28 animate-pulse rounded-3xl bg-line/60" />)}
        </div>
      ) : query.isError ? (
        <div className="space-y-3">
          <Alert>{query.error.message}</Alert>
          <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
        </div>
      ) : query.data.items.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-line p-10 text-center">
          <p className="font-display text-2xl font-bold">No {label.toLowerCase()} found</p>
          <p className="mt-1 text-ink-soft">Try another date or nearby city.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {query.data.items.map((trip) => (
            <JourneyRow key={trip.id} trip={trip} bookTo={`${categoryInfo(category).path}/book/${trip.id}${params.size ? `?${params}` : ''}`} />
          ))}
        </div>
      )}
    </div>
  )
}

function SearchCard({ category, params, onSearch }: { category: Transport; params: URLSearchParams; onSearch: (f: Fields) => void }) {
  const [fields, setFields] = useState<Fields>(
    () => Object.fromEntries(FIELDS.map((k) => [k, params.get(k) ?? ''])) as Fields,
  )
  const [showFilters, setShowFilters] = useState(Boolean(fields.q || fields.min_price || fields.max_price))
  const set = (key: keyof Fields) => (e: { target: { value: string } }) => setFields((f) => ({ ...f, [key]: e.target.value }))
  const submit = (e: FormEvent) => {
    e.preventDefault()
    onSearch(fields)
  }

  return (
    <form role="search" aria-label={`Find ${categoryInfo(category).label.toLowerCase()}`} onSubmit={submit}
      className="space-y-4 rounded-[2rem] bg-card p-5 text-ink shadow-lg ring-1 ring-line sm:p-6">
      <div className="grid items-end gap-3 sm:grid-cols-[1fr_auto_1fr_12rem]">
        <label className="block space-y-1">
          <span className="text-xs font-semibold tracking-wider text-ink-soft uppercase">From</span>
          <input aria-label="From" value={fields.origin} onChange={set('origin')} placeholder="City or station" className={inputClass} />
        </label>
        <button type="button" aria-label="Swap From and To"
          onClick={() => setFields((f) => ({ ...f, origin: f.destination, destination: f.origin }))}
          className="mx-auto flex h-12 w-12 items-center justify-center rounded-full text-xl ring-1 ring-line hover:ring-[var(--accent)]">
          ⇄
        </button>
        <label className="block space-y-1">
          <span className="text-xs font-semibold tracking-wider text-ink-soft uppercase">To</span>
          <input aria-label="To" value={fields.destination} onChange={set('destination')} placeholder="City or station" className={inputClass} />
        </label>
        <label className="block space-y-1">
          <span className="text-xs font-semibold tracking-wider text-ink-soft uppercase">Date</span>
          <input aria-label="Date" type="date" value={fields.date} onChange={set('date')} className={inputClass} />
        </label>
      </div>

      {showFilters && (
        <div className="grid gap-3 sm:grid-cols-3">
          <label className="block space-y-1">
            <span className="text-xs font-semibold text-ink-soft">{NAME_FILTER[category]}</span>
            <input aria-label={NAME_FILTER[category]} type="search" value={fields.q} onChange={set('q')} className={inputClass} />
          </label>
          <label className="block space-y-1">
            <span className="text-xs font-semibold text-ink-soft">Min price (₹)</span>
            <input aria-label="Min price (₹)" type="number" min={0} value={fields.min_price} onChange={set('min_price')} className={inputClass} />
          </label>
          <label className="block space-y-1">
            <span className="text-xs font-semibold text-ink-soft">Max price (₹)</span>
            <input aria-label="Max price (₹)" type="number" min={0} value={fields.max_price} onChange={set('max_price')} className={inputClass} />
          </label>
        </div>
      )}

      <div className="flex items-center justify-between gap-3">
        <button type="button" aria-expanded={showFilters} onClick={() => setShowFilters((s) => !s)}
          className="rounded-full px-4 py-2 text-sm font-semibold ring-1 ring-line hover:ring-[var(--accent)]">
          Filters
        </button>
        <button type="submit" className="rounded-full bg-[var(--accent)] px-10 py-3.5 text-lg font-bold text-[var(--on-accent)]">
          Search
        </button>
      </div>
    </form>
  )
}

function JourneyRow({ trip, bookTo }: { trip: Event; bookTo: string }) {
  const titleId = `trip-${trip.id}`
  const big = trip.category === 'bus' ? trip.operator ?? trip.name : trip.name
  const small = trip.category === 'bus' ? trip.name : trip.operator
  const airport = trip.category === 'flight'

  return (
    <article aria-labelledby={titleId} className="grid gap-4 rounded-3xl bg-card p-5 text-ink ring-1 ring-line sm:grid-cols-[1fr_auto] sm:items-center">
      <div className="space-y-3">
        <div>
          <h3 id={titleId} className="text-xl font-bold">{big}</h3>
          {small && <p className="text-sm text-ink-soft">{small}</p>}
        </div>
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3 tabular-nums">
          <div>
            <p className="font-display text-3xl font-bold">{formatTime(trip.starts_at)}</p>
            <p className={airport ? 'text-lg font-semibold' : 'text-sm'}>{trip.origin}</p>
          </div>
          <div className="min-w-20 text-center text-sm text-ink-soft">
            <p>{trip.arrives_at ? formatDuration(trip.starts_at, trip.arrives_at) : ''}</p>
            <div className="mt-1 h-px bg-current" aria-hidden="true" />
          </div>
          <div className="text-right">
            <p className="font-display text-3xl font-bold">
              {trip.arrives_at ? formatTime(trip.arrives_at) : ''}
              {trip.arrives_at && dayOffset(trip.starts_at, trip.arrives_at) && (
                <sup className="ml-1 font-sans text-xs font-semibold text-[var(--accent)]">{dayOffset(trip.starts_at, trip.arrives_at)}</sup>
              )}
            </p>
            <p className={airport ? 'text-lg font-semibold' : 'text-sm'}>{trip.destination}</p>
          </div>
        </div>
      </div>
      <div className="flex items-center justify-between gap-4 border-t border-dashed border-line pt-3 sm:flex-col sm:items-end sm:border-0 sm:pt-0">
        <div className="sm:text-right">
          <p className="font-display text-2xl font-bold">{formatPrice(trip.ticket_price)}</p>
          <p className="text-sm text-ink-soft">{seatsLabel(trip.seats_available)}</p>
        </div>
        {trip.can_book && trip.seats_available > 0 ? (
          <Link to={bookTo} className="rounded-full bg-[var(--accent)] px-6 py-3 font-bold text-[var(--on-accent)]">Book</Link>
        ) : (
          trip.seats_available > 0 && <span className="text-sm font-semibold text-ink-soft">Closed</span>
        )}
      </div>
    </article>
  )
}
