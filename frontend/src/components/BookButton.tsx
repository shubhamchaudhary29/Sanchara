import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link } from 'react-router-dom'
import { ApiError } from '../api'
import { bookTickets, fetchMyBookings } from '../api/bookings'
import type { Booking, Event } from '../api/types'
import { formatDateTime, formatPrice, formatTime } from '../lib/format'
import { CheckoutClosed, payForBooking } from '../lib/payments'
import { Alert, Button } from './ui'

const MAX_PER_BOOKING = 10
const newKey = () => crypto.randomUUID()

export default function BookButton({ event }: { event: Event }) {
  const [open, setOpen] = useState(false)

  if (!event.can_book) {
    return (
      <Button variant="ghost" disabled className="w-full">
        {event.seats_available === 0 ? 'Sold out' : 'Started'}
      </Button>
    )
  }
  return (
    <>
      <Button className="w-full" onClick={() => setOpen(true)}>
        Book
      </Button>
      {/* Portal: a transformed ancestor (the card's hover lift) would otherwise trap the fixed overlay. */}
      {open && createPortal(<BookingDialog event={event} onClose={() => setOpen(false)} />, document.body)}
    </>
  )
}

function BookingDialog({ event, onClose }: { event: Event; onClose: () => void }) {
  const queryClient = useQueryClient()
  const max = Math.min(event.seats_available, MAX_PER_BOOKING)
  const [tickets, setTickets] = useState(1)
  // One key per booking attempt. A retry of the same attempt reuses it, so a request that
  // reached the server before the connection dropped is never booked twice.
  const [idempotencyKey, setIdempotencyKey] = useState(newKey)

  // A booking waiting for payment: its seats are held until it expires.
  const [held, setHeld] = useState<Booking | null>(null)

  async function pay(hold: Booking): Promise<Booking> {
    setHeld(hold)
    const confirmed = await payForBooking(hold.id, hold.payment!, event.name)
    setHeld(null)
    return confirmed
  }

  /** Book, or pick up the unpaid booking this person already has for this event. */
  async function bookOrResume(): Promise<Booking> {
    try {
      return await bookTickets(event.id, tickets, idempotencyKey)
    } catch (err) {
      if (!(err instanceof ApiError) || err.code !== 'PAYMENT_PENDING') throw err
      const id = (err.details as { booking_id?: string } | null)?.booking_id
      const mine = await fetchMyBookings()
      const unpaid = mine.items.find((b) => b.id === id && b.payment)
      if (!unpaid) throw err
      return unpaid
    }
  }

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['events'] })
    queryClient.invalidateQueries({ queryKey: ['bookings'] })
  }

  const booking = useMutation<Booking, Error>({
    mutationFn: async () => {
      const result = await bookOrResume()
      return result.status === 'pending_payment' && result.payment ? pay(result) : result
    },
    onSettled: refresh,
  })

  const payAgain = useMutation<Booking, Error>({
    mutationFn: () => pay(held!),
    onSettled: refresh,
  })

  const done = booking.isSuccess ? booking.data : payAgain.isSuccess ? payAgain.data : null
  const busy = booking.isPending || payAgain.isPending
  const failure = payAgain.error ?? booking.error
  const checkoutClosed = failure instanceof CheckoutClosed

  const changeTickets = (next: number) => {
    setTickets(next)
    setIdempotencyKey(newKey()) // a different request is a new attempt
    booking.reset()
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !busy && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [busy, onClose])

  const total = Number(event.ticket_price) * tickets

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-ink/40 p-4 sm:items-center">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="book-title"
        className="w-full max-w-md rounded-3xl bg-card p-6 shadow-2xl"
      >
        {done ? (
          <div className="space-y-4 text-center">
            <p className="font-display text-3xl font-bold">You're going!</p>
            <p className="text-ink-soft">
              {done.tickets} {done.tickets === 1 ? 'ticket' : 'tickets'} for{' '}
              <span className="font-semibold text-ink">{event.name}</span>.
            </p>
            <div className="flex justify-center gap-2">
              <Link to="/bookings" className="rounded-full bg-ink px-5 py-2.5 text-sm font-semibold text-paper">
                View my bookings
              </Link>
              <Button variant="ghost" onClick={onClose}>Done</Button>
            </div>
          </div>
        ) : (
          <div className="space-y-5">
            <div>
              <h2 id="book-title" className="text-2xl font-bold">Book {event.name}</h2>
              <p className="text-sm text-ink-soft">
                {event.venue} · {formatDateTime(event.starts_at)}
              </p>
            </div>

            <div className="flex items-center justify-between rounded-2xl border border-line p-4">
              <span className="text-sm font-semibold">Tickets</span>
              <div className="flex items-center gap-3">
                <StepButton label="Remove a ticket" disabled={tickets <= 1 || busy || held !== null}
                  onClick={() => changeTickets(tickets - 1)}>−</StepButton>
                <output aria-label="Tickets" className="w-8 text-center font-display text-2xl font-bold">
                  {tickets}
                </output>
                <StepButton label="Add a ticket" disabled={tickets >= max || busy || held !== null}
                  onClick={() => changeTickets(tickets + 1)}>+</StepButton>
              </div>
            </div>
            <p className="text-xs text-ink-soft">
              {max < MAX_PER_BOOKING
                ? `Only ${event.seats_available} left.`
                : `Up to ${MAX_PER_BOOKING} tickets per booking.`}
            </p>

            <div className="flex items-baseline justify-between border-t border-dashed border-line pt-4">
              <span className="text-sm text-ink-soft">
                {tickets} × {formatPrice(event.ticket_price)}
              </span>
              <span className="font-display text-3xl font-bold">{formatPrice(total)}</span>
            </div>

            {checkoutClosed && held ? (
              <Alert>
                Payment not finished.
                {held.expires_at && ` Your seats are held until ${formatTime(held.expires_at)}.`}
              </Alert>
            ) : (
              failure && <Alert>{failure.message}</Alert>
            )}

            <div className="flex gap-2">
              <Button variant="ghost" className="flex-1" onClick={onClose} disabled={busy}>
                Not now
              </Button>
              {checkoutClosed && held ? (
                <Button className="flex-1" onClick={() => payAgain.mutate()} disabled={busy}>
                  {payAgain.isPending ? 'Paying…' : 'Pay now'}
                </Button>
              ) : (
                <Button className="flex-1" onClick={() => booking.mutate()} disabled={busy}>
                  {busy ? 'Booking…' : 'Confirm booking'}
                </Button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function StepButton({ label, ...props }: { label: string } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      aria-label={label}
      className="flex h-9 w-9 items-center justify-center rounded-full border border-line text-lg font-bold transition hover:border-ink disabled:opacity-30"
      {...props}
    />
  )
}
