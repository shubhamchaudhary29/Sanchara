import type { ReactNode } from 'react'
import type { Booking, Category, Event } from '../api/types'
import { formatDateTime, formatPrice } from '../lib/format'
import CategoryIcon from './CategoryIcon'

const KIND: Record<Category, { title: string; seats: string; stub: string }> = {
  movie: { title: 'Movie ticket', seats: 'Seats', stub: 'bg-ink text-paper' },
  train: { title: 'Train ticket', seats: 'Berths', stub: 'bg-saffron-dark text-paper' },
  bus: { title: 'Bus ticket', seats: 'Seats', stub: 'bg-mint text-paper' },
  flight: { title: 'Boarding pass', seats: 'Seats', stub: 'bg-indigo text-paper' },
}

const STATUS_WORDS: Record<Booking['status'], string> = {
  confirmed: 'Confirmed',
  pending_payment: 'Awaiting payment',
  cancelled: 'Cancelled',
  expired: 'Expired',
}

type Props = {
  booking: Booking
  event: Pick<Event, 'name' | 'venue' | 'category' | 'starts_at'>
  /** Actions (pay, cancel) and notes under the ticket. */
  children?: ReactNode
}

/** A booking drawn as the ticket of its category. Everything on it is in words, not colour alone. */
export default function Ticket({ booking, event, children }: Props) {
  const kind = KIND[event.category]
  const ended = booking.status === 'cancelled' || booking.status === 'expired'
  const seats = booking.seat_labels?.length ? booking.seat_labels.join(', ') : null

  return (
    <article
      aria-label={`${kind.title}: ${event.name}`}
      className={`overflow-hidden rounded-3xl bg-card text-ink shadow-sm ring-1 ring-line ${ended ? 'opacity-70' : ''}`}
    >
      <div className={`flex items-center justify-between px-5 py-2.5 ${kind.stub}`}>
        <span className="flex items-center gap-2 text-sm font-semibold tracking-wider uppercase">
          <CategoryIcon category={event.category} className="h-5 w-5" />
          {kind.title}
        </span>
        <span className="rounded-full bg-paper/15 px-3 py-0.5 text-sm font-semibold">{STATUS_WORDS[booking.status]}</span>
      </div>
      <div className="grid gap-4 p-5 sm:grid-cols-[1fr_auto]">
        <div className="min-w-0 space-y-1">
          <h2 className="truncate font-display text-2xl font-bold">{event.name}</h2>
          <p className="text-ink-soft">{event.venue}</p>
          <p className="font-semibold tabular-nums">{formatDateTime(event.starts_at)}</p>
        </div>
        <dl className="grid grid-cols-3 gap-4 border-t border-dashed border-line pt-4 text-sm sm:border-t-0 sm:border-l sm:pt-0 sm:pl-5">
          <div>
            <dt className="text-ink-soft">{seats ? kind.seats : 'Tickets'}</dt>
            <dd className="font-display text-xl font-bold">{seats ?? booking.tickets}</dd>
          </div>
          <div>
            <dt className="text-ink-soft">Total</dt>
            <dd className="font-display text-xl font-bold">{formatPrice(booking.total_price)}</dd>
          </div>
          <div>
            <dt className="text-ink-soft">Booking ref</dt>
            <dd className="font-mono text-base font-bold">{booking.id.slice(0, 8).toUpperCase()}</dd>
          </div>
        </dl>
      </div>
      {children && <div className="space-y-3 border-t border-dashed border-line px-5 py-4">{children}</div>}
    </article>
  )
}
