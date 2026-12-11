import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link } from 'react-router-dom'
import { ApiError } from '../api'
import { bookTickets } from '../api/bookings'
import type { Booking, Event } from '../api/types'
import { formatDateTime, formatPrice } from '../lib/format'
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

  const booking = useMutation<Booking, ApiError>({
    mutationFn: () => bookTickets(event.id, tickets, idempotencyKey),
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ['events'] })
      queryClient.invalidateQueries({ queryKey: ['bookings'] })
    },
  })

  const changeTickets = (next: number) => {
    setTickets(next)
    setIdempotencyKey(newKey()) // a different request is a new attempt
    booking.reset()
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !booking.isPending && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [booking.isPending, onClose])

  const total = Number(event.ticket_price) * tickets

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-ink/40 p-4 sm:items-center">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="book-title"
        className="w-full max-w-md rounded-3xl bg-card p-6 shadow-2xl"
      >
        {booking.isSuccess ? (
          <div className="space-y-4 text-center">
            <p className="font-display text-3xl font-bold">You're going!</p>
            <p className="text-ink-soft">
              {booking.data.tickets} {booking.data.tickets === 1 ? 'ticket' : 'tickets'} for{' '}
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
                <StepButton label="Remove a ticket" disabled={tickets <= 1 || booking.isPending}
                  onClick={() => changeTickets(tickets - 1)}>−</StepButton>
                <output aria-label="Tickets" className="w-8 text-center font-display text-2xl font-bold">
                  {tickets}
                </output>
                <StepButton label="Add a ticket" disabled={tickets >= max || booking.isPending}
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

            {booking.isError && <Alert>{booking.error.message}</Alert>}

            <div className="flex gap-2">
              <Button variant="ghost" className="flex-1" onClick={onClose} disabled={booking.isPending}>
                Not now
              </Button>
              <Button className="flex-1" onClick={() => booking.mutate()} disabled={booking.isPending}>
                {booking.isPending ? 'Booking…' : 'Confirm booking'}
              </Button>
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
