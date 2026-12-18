import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../api'
import { type When, cancelBooking, fetchMyBookings } from '../api/bookings'
import type { MyBooking } from '../api/types'
import CategoryIcon from '../components/CategoryIcon'
import Ticket from '../components/Ticket'
import { Alert, Button } from '../components/ui'
import { formatDateTime, formatPrice, formatTime } from '../lib/format'
import { CheckoutClosed, payForBooking } from '../lib/payments'

const TABS: [When, string][] = [
  ['upcoming', 'Upcoming'],
  ['past', 'Past & cancelled'],
]
const STATUS: Record<MyBooking['status'], [string, string]> = {
  confirmed: ['Confirmed', 'bg-mint/15 text-mint'],
  pending_payment: ['Awaiting payment', 'bg-saffron/15 text-saffron-dark'],
  cancelled: ['Cancelled', 'bg-line text-ink-soft'],
  expired: ['Expired', 'bg-line text-ink-soft'],
}
const SEATS_SHOWN = 6

export default function MyBookingsPage() {
  const [tab, setTab] = useState<When>('upcoming')
  // Both lists load at once, so each tab can show its count from the server.
  const lists = {
    upcoming: useQuery({ queryKey: ['bookings', 'upcoming'], queryFn: () => fetchMyBookings('upcoming') }),
    past: useQuery({ queryKey: ['bookings', 'past'], queryFn: () => fetchMyBookings('past') }),
  }
  const query = lists[tab]

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <h1 className="text-4xl font-bold">My bookings</h1>

      <div role="tablist" aria-label="Bookings" className="flex gap-2 border-b border-line">
        {TABS.map(([key, label]) => {
          const total = lists[key].data?.total
          return (
            <button
              key={key}
              role="tab"
              type="button"
              id={`tab-${key}`}
              aria-selected={tab === key}
              aria-controls="bookings-panel"
              onClick={() => setTab(key)}
              className={`-mb-px flex items-center gap-2 border-b-2 px-4 py-3 font-semibold ${
                tab === key ? 'border-ink text-ink' : 'border-transparent text-ink-soft hover:text-ink'
              }`}
            >
              {label}{' '}
              {total !== undefined && (
                <span className="rounded-full bg-line px-2 py-0.5 text-xs tabular-nums">{total}</span>
              )}
            </button>
          )
        })}
      </div>

      <div role="tabpanel" id="bookings-panel" aria-labelledby={`tab-${tab}`}>
        {query.isPending ? (
          <div className="space-y-3" aria-busy="true">
            {[0, 1, 2].map((i) => <div key={i} className="h-24 animate-pulse rounded-3xl bg-line/60" />)}
          </div>
        ) : query.isError ? (
          <div className="space-y-3">
            <Alert>{query.error.message}</Alert>
            <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
          </div>
        ) : query.data.items.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-line p-10 text-center">
            <p className="font-display text-2xl font-bold">
              {tab === 'upcoming' ? 'No upcoming bookings' : 'Nothing here yet'}
            </p>
            {tab === 'upcoming' && (
              <p className="mt-1 text-ink-soft">
                <Link to="/" className="font-semibold text-saffron-dark hover:underline">Pick a movie or a trip</Link> to get started.
              </p>
            )}
          </div>
        ) : (
          <ul aria-label={tab === 'upcoming' ? 'Upcoming bookings' : 'Past and cancelled bookings'} className="space-y-3">
            {query.data.items.map((booking) => <BookingRow key={booking.id} booking={booking} />)}
          </ul>
        )}
      </div>
    </div>
  )
}

function BookingRow({ booking }: { booking: MyBooking }) {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['bookings'] })
    queryClient.invalidateQueries({ queryKey: ['events'] })
  }
  const pay = useMutation<unknown, Error>({
    mutationFn: () => payForBooking(booking.id, booking.payment!, booking.event.name),
    onSettled: refresh,
  })

  const { event } = booking
  const start = new Date(event.starts_at)
  const [statusLabel, statusTone] = STATUS[booking.status]
  const seatsWord = event.category === 'train' ? 'Berths' : 'Seats'
  const seats = booking.seat_labels ?? []
  const shownSeats =
    seats.length > SEATS_SHOWN
      ? `${seats.slice(0, SEATS_SHOWN).join(', ')} +${seats.length - SEATS_SHOWN} more`
      : seats.join(', ')
  const ended = booking.status === 'cancelled' || booking.status === 'expired'

  return (
    <li className={`rounded-3xl bg-card ring-1 ring-line ${ended ? 'opacity-80' : ''}`}>
      <div className="flex flex-wrap items-center gap-4 p-4 sm:flex-nowrap sm:p-5">
        <div className="flex w-16 shrink-0 flex-col items-center rounded-2xl bg-paper py-2 tabular-nums">
          <span className="text-xs font-semibold uppercase text-ink-soft">
            {start.toLocaleDateString('en-IN', { month: 'short' })}
          </span>
          <span className="font-display text-2xl leading-none font-bold">
            {start.toLocaleDateString('en-IN', { day: 'numeric' })}
          </span>
          <span className="mt-1 text-[11px] text-ink-soft">{formatTime(event.starts_at)}</span>
        </div>

        <div className="min-w-0 flex-1 basis-48">
          <p className="flex items-center gap-1.5 text-xs font-semibold tracking-wider text-ink-soft uppercase">
            <CategoryIcon category={event.category} className="h-4 w-4" />
            <span>Ref</span> <span className="font-mono tracking-normal">{booking.id.slice(0, 8).toUpperCase()}</span>
          </p>
          <h2 className="truncate text-lg font-bold">{event.name}</h2>
          <p className="truncate text-sm text-ink-soft">{event.venue}</p>
          <p className="mt-1 text-sm break-words">
            {seats.length > 0 ? (
              <>
                <span className="text-ink-soft">{seatsWord}</span>{' '}
                <span aria-label={`${seatsWord} ${seats.join(', ')}`} className="font-semibold">{shownSeats}</span>
              </>
            ) : (
              <span className="text-ink-soft">{booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'}</span>
            )}
          </p>
        </div>

        <div className="flex w-full items-center justify-between gap-3 sm:w-auto sm:flex-col sm:items-end">
          <span className={`rounded-full px-3 py-1 text-xs font-semibold ${statusTone}`}>{statusLabel}</span>
          <span className="font-display text-xl font-bold tabular-nums">{formatPrice(booking.total_price)}</span>
          <button
            type="button"
            aria-expanded={open}
            aria-label={`View ticket for ${event.name}`}
            onClick={() => setOpen((o) => !o)}
            className="rounded-full px-4 py-2 text-sm font-semibold ring-1 ring-line hover:ring-ink-soft"
          >
            {open ? 'Hide ticket' : 'View ticket'}
          </button>
        </div>
      </div>

      {(booking.refund || (booking.status === 'pending_payment' && booking.payment)) && (
        <div className="flex flex-wrap items-center gap-3 border-t border-dashed border-line px-5 py-3">
          {booking.refund && (
            <p className="text-sm font-semibold text-mint">
              {booking.refund.status === 'processed'
                ? `${formatPrice(booking.refund.amount_paise / 100)} refunded`
                : `Refund of ${formatPrice(booking.refund.amount_paise / 100)} on its way`}
            </p>
          )}
          {booking.status === 'pending_payment' && booking.payment && (
            <>
              {booking.expires_at && (
                <p className="text-sm">Pay by {formatTime(booking.expires_at)} or the seats go back on sale.</p>
              )}
              <Button onClick={() => pay.mutate()} disabled={pay.isPending}>
                {pay.isPending ? 'Paying…' : 'Pay now'}
              </Button>
              {pay.isError && !(pay.error instanceof CheckoutClosed) && <Alert>{pay.error.message}</Alert>}
            </>
          )}
        </div>
      )}

      {open && (
        <div className="border-t border-line p-4 sm:p-5">
          <Ticket booking={booking} event={event}>
            <p className="text-sm text-ink-soft">
              {booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'} × {formatPrice(booking.unit_price)} · booked{' '}
              {formatDateTime(booking.booked_at)}
            </p>
            {booking.can_cancel && !ended && <CancelBooking booking={booking} onDone={refresh} />}
          </Ticket>
        </div>
      )}
    </li>
  )
}

function CancelBooking({ booking, onDone }: { booking: MyBooking; onDone: () => void }) {
  const [confirming, setConfirming] = useState(false)
  const cancel = useMutation<unknown, ApiError>({
    mutationFn: () => cancelBooking(booking.id),
    onSuccess: () => setConfirming(false),
    onSettled: onDone,
  })
  return (
    <div className="flex flex-wrap items-center gap-3">
      {cancel.isError && <Alert>{cancel.error.message}</Alert>}
      {confirming ? (
        <>
          <p className="text-sm">Cancel this booking? The seats go back on sale.</p>
          <Button variant="danger" onClick={() => cancel.mutate()} disabled={cancel.isPending}>
            {cancel.isPending ? 'Cancelling…' : 'Yes, cancel'}
          </Button>
          <Button variant="ghost" onClick={() => setConfirming(false)} disabled={cancel.isPending}>
            Keep it
          </Button>
        </>
      ) : (
        <Button variant="ghost" onClick={() => setConfirming(true)}>Cancel booking</Button>
      )}
    </div>
  )
}
