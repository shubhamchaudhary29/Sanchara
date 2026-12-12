import type { ReactNode } from 'react'
import type { Event } from '../api/types'
import { categoryLabel, formatDateTime, formatPrice, formatTime, seatsLabel } from '../lib/format'

const categoryTone: Record<string, string> = {
  movie: 'bg-rose/10 text-rose',
  train: 'bg-saffron/10 text-saffron-dark',
  bus: 'bg-mint/10 text-mint',
  flight: 'bg-indigo/10 text-indigo',
}

export default function EventCard({ event, action }: { event: Event; action?: ReactNode }) {
  const start = new Date(event.starts_at)
  const soldOut = event.seats_available === 0
  const low = !soldOut && event.seats_available < 10

  return (
    <article
      aria-label={event.name}
      className="group relative flex overflow-hidden rounded-3xl border border-line bg-card shadow-[0_12px_40px_-28px_rgba(23,20,42,0.45)] transition hover:-translate-y-0.5"
    >
      <div className="flex w-20 shrink-0 flex-col items-center justify-center bg-ink text-paper">
        <span className="text-xs font-semibold uppercase tracking-widest text-saffron">
          {start.toLocaleDateString('en-IN', { month: 'short' })}
        </span>
        <span className="font-display text-3xl font-bold leading-none">{start.getDate()}</span>
      </div>
      {/* Perforation between the stub and the ticket body */}
      <div className="relative w-0 border-l-2 border-dashed border-line">
        <span className="absolute -left-2.5 -top-2.5 h-5 w-5 rounded-full bg-paper" />
        <span className="absolute -bottom-2.5 -left-2.5 h-5 w-5 rounded-full bg-paper" />
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-3 p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${categoryTone[event.category]}`}>
              {categoryLabel[event.category]}
            </span>
            <h2 className="mt-2 truncate text-xl font-bold">{event.name}</h2>
            {event.origin && event.destination ? (
              <p className="truncate text-sm font-semibold">{`${event.origin} → ${event.destination}`}</p>
            ) : null}
            <p className="truncate text-sm text-ink-soft">{event.venue}</p>
            {event.operator && <p className="truncate text-xs text-ink-soft">{event.operator}</p>}
          </div>
          <p className="shrink-0 font-display text-xl font-bold">{formatPrice(event.ticket_price)}</p>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
          {event.arrives_at ? (
            <span className="flex flex-wrap gap-x-3 text-ink-soft">
              <span>{formatDateTime(event.starts_at).replace(/, [^,]*$/, '')}</span>
              <span>Departs <strong className="text-ink">{formatTime(event.starts_at)}</strong></span>
              <span>Arrives <strong className="text-ink">{formatTime(event.arrives_at)}</strong></span>
            </span>
          ) : (
            <span className="text-ink-soft">{formatDateTime(event.starts_at)}</span>
          )}
          {/* When a Book button is shown it already says "Sold out", so don't repeat it. */}
          {!(soldOut && action) && (
            <span className={`font-semibold ${soldOut ? 'text-rose' : low ? 'text-saffron-dark' : 'text-mint'}`}>
              {seatsLabel(event.seats_available)}
            </span>
          )}
        </div>
        {action && <div className="pt-1">{action}</div>}
      </div>
    </article>
  )
}
