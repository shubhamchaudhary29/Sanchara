import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import type { Booking, Category, Event } from '../../api/types'
import { formatDateTime, formatPrice } from '../../lib/format'

const WORD: Record<Category, string> = { movie: 'show', train: 'train', bus: 'bus', flight: 'flight' }

// eslint-disable-next-line react-refresh/only-export-components
export const bookedHeadline = (category: Category) => `Yay! Your ${WORD[category]} is booked`

type Props = { booking: Booking; event: Event; onClose: () => void }

/** The celebration after a booking is confirmed. The full ticket sits behind it. */
export default function BookedDialog({ booking, event, onClose }: Props) {
  const view = useRef<HTMLButtonElement>(null)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    view.current?.focus()
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
      if (e.key !== 'Tab' || !box.current) return
      // Keep Tab inside the dialog.
      const items = box.current.querySelectorAll<HTMLElement>('a[href], button')
      const first = items[0]
      const last = items[items.length - 1]
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault()
        first.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const seats = booking.seat_labels?.length ? booking.seat_labels.join(', ') : null
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-ink/60 p-4">
      <div
        ref={box}
        role="dialog"
        aria-modal="true"
        aria-labelledby="booked-title"
        className="w-full max-w-md rounded-[2rem] bg-card p-8 text-center text-ink shadow-2xl"
      >
        <div className="booked-check mx-auto grid h-20 w-20 place-items-center rounded-full bg-mint text-paper" aria-hidden="true">
          <svg viewBox="0 0 24 24" className="h-10 w-10" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
            <path d="M5 12.5l4.5 4.5L19 7.5" />
          </svg>
        </div>
        <h2 id="booked-title" className="mt-5 font-display text-3xl font-bold">{bookedHeadline(event.category)}</h2>
        <div className="mt-4 space-y-1 rounded-2xl bg-paper p-4">
          <p className="font-display text-xl font-bold">{event.name}</p>
          <p className="text-sm text-ink-soft">{event.venue} · {formatDateTime(event.starts_at)}</p>
          <p className="text-sm">
            {seats ? <>{event.category === 'train' ? 'Berths' : 'Seats'} {seats} · </> : <>{booking.tickets} {booking.tickets === 1 ? 'ticket' : 'tickets'} · </>}
            <span className="font-semibold">{formatPrice(booking.total_price)}</span>
          </p>
        </div>
        <p className="mt-4 text-sm text-ink-soft">A copy is on its way to your inbox.</p>
        <div className="mt-6 grid gap-2 sm:grid-cols-2">
          <button ref={view} type="button" onClick={onClose}
            className="min-h-12 rounded-full bg-ink px-5 font-semibold text-paper focus-visible:ring-2 focus-visible:ring-saffron focus-visible:ring-offset-2">
            View ticket
          </button>
          <Link to="/bookings" className="grid min-h-12 place-items-center rounded-full px-5 font-semibold ring-1 ring-line hover:ring-ink-soft">
            My bookings
          </Link>
        </div>
      </div>
    </div>
  )
}
