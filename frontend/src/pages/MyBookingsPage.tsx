import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../api'
import { cancelBooking, fetchMyBookings } from '../api/bookings'
import type { MyBooking } from '../api/types'
import { Alert, Button } from '../components/ui'
import { formatDateTime, formatPrice, formatTime } from '../lib/format'
import { CheckoutClosed, payForBooking } from '../lib/payments'

const BADGES: Record<MyBooking['status'], [string, string]> = {
  confirmed: ['Confirmed', 'bg-mint/10 text-mint'],
  pending_payment: ['Awaiting payment', 'bg-saffron/10 text-saffron-dark'],
  cancelled: ['Cancelled', 'bg-ink-soft/10 text-ink-soft'],
  expired: ['Expired', 'bg-ink-soft/10 text-ink-soft'],
}

export default function MyBookingsPage() {
  const query = useQuery({ queryKey: ['bookings'], queryFn: fetchMyBookings })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-4xl font-bold">My bookings</h1>
        <p className="mt-1 text-ink-soft">Everything you've booked, newest first.</p>
      </div>
      {query.isPending ? (
        <div className="space-y-3" aria-busy="true">
          {[0, 1, 2].map((i) => <div key={i} className="h-28 animate-pulse rounded-3xl bg-line/60" />)}
        </div>
      ) : query.isError ? (
        <div className="space-y-3">
          <Alert>{query.error.message}</Alert>
          <Button variant="ghost" onClick={() => query.refetch()}>Try again</Button>
        </div>
      ) : query.data.items.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-line p-10 text-center">
          <p className="font-display text-2xl font-bold">No bookings yet</p>
          <p className="mt-1 text-ink-soft">
            <Link to="/" className="font-semibold text-saffron hover:underline">Find an event</Link> to get started.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {query.data.items.map((booking) => <BookingRow key={booking.id} booking={booking} />)}
        </div>
      )}
    </div>
  )
}

function BookingRow({ booking }: { booking: MyBooking }) {
  const queryClient = useQueryClient()
  const [confirming, setConfirming] = useState(false)
  const cancel = useMutation<unknown, ApiError>({
    mutationFn: () => cancelBooking(booking.id),
    onSuccess: () => setConfirming(false),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ['bookings'] })
      queryClient.invalidateQueries({ queryKey: ['events'] })
    },
  })
  const isCancelled = booking.status === 'cancelled' || booking.status === 'expired'
  const [label, tone] = BADGES[booking.status]
  const pay = useMutation<unknown, Error>({
    mutationFn: () => payForBooking(booking.id, booking.payment!, booking.event.name),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ['bookings'] })
      queryClient.invalidateQueries({ queryKey: ['events'] })
    },
  })

  return (
    <article
      aria-label={booking.event.name}
      className={`rounded-3xl border border-line bg-card p-5 ${isCancelled ? 'opacity-70' : ''}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h2 className="truncate text-xl font-bold">{booking.event.name}</h2>
            <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${tone}`}>{label}</span>
          </div>
          <p className="text-sm text-ink-soft">
            {booking.event.venue} · {formatDateTime(booking.event.starts_at)}
          </p>
          <p className="mt-1 text-sm text-ink-soft">
            {booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'} × {formatPrice(booking.unit_price)}
          </p>
        </div>
        <div className="text-right">
          <p className="font-display text-2xl font-bold">{formatPrice(booking.total_price)}</p>
          <p className="text-xs text-ink-soft">Booked {formatDateTime(booking.booked_at)}</p>
        </div>
      </div>

      {cancel.isError && <div className="mt-3"><Alert>{cancel.error.message}</Alert></div>}

      {booking.refund && (
        <p className="mt-3 text-sm font-semibold text-mint">
          {booking.refund.status === 'processed'
            ? `${formatPrice(booking.refund.amount_paise / 100)} refunded`
            : `Refund of ${formatPrice(booking.refund.amount_paise / 100)} on its way`}
        </p>
      )}

      {booking.status === 'pending_payment' && booking.payment && (
        <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-dashed border-line pt-4">
          {booking.expires_at && (
            <p className="text-sm">Pay by {formatTime(booking.expires_at)} or the seats go back on sale.</p>
          )}
          <Button onClick={() => pay.mutate()} disabled={pay.isPending}>
            {pay.isPending ? 'Paying…' : 'Pay now'}
          </Button>
          {pay.isError && !(pay.error instanceof CheckoutClosed) && <Alert>{pay.error.message}</Alert>}
        </div>
      )}

      {booking.can_cancel && !isCancelled && (
        <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-dashed border-line pt-4">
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
      )}
    </article>
  )
}
