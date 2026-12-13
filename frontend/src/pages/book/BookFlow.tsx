import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../../api'
import { bookSeats, fetchMyBookings, fetchSeatMap } from '../../api/bookings'
import type { Booking, Event } from '../../api/types'
import Ticket from '../../components/Ticket'
import { Alert, Button } from '../../components/ui'
import { formatDateTime, formatPrice, formatTime } from '../../lib/format'
import { CheckoutClosed, payForBooking } from '../../lib/payments'
import BookedDialog from './BookedDialog'
import SeatPicker from './SeatPicker'

const MAX_PER_BOOKING = 10
const newKey = () => crypto.randomUUID()

type Hold = { choice: { seats: string[] } | { tickets: number }; key: string }

type Step = 'count' | 'seats' | 'review' | 'done'

/**
 * How many → seats (when the customer picks) → review with the hold → pay.
 * Seats are held when you leave the map, so the review can say how long they're yours.
 */
export default function BookFlow({ event }: { event: Event }) {
  const queryClient = useQueryClient()
  const seatMap = useQuery({ queryKey: ['seat-map', event.id], queryFn: () => fetchSeatMap(event.id) })
  const [step, setStep] = useState<Step>('count')
  const [count, setCount] = useState(0)
  const [selected, setSelected] = useState<string[]>([])
  const [key, setKey] = useState(newKey) // one per attempt; a retry of the same attempt reuses it
  const [taken, setTaken] = useState<string[]>([])
  const [booking, setBooking] = useState<Booking | null>(null)
  const [celebrate, setCelebrate] = useState(false)

  const max = Math.min(event.seats_available, MAX_PER_BOOKING)
  // Each step moves focus to its heading, so screen readers hear that the page moved on.
  const stepHeading = useRef<HTMLHeadingElement>(null)
  const firstStep = useRef(true)
  useEffect(() => {
    if (firstStep.current) {
      firstStep.current = false
      return
    }
    if (celebrate) return // the pop-up takes focus; closing it brings focus back here
    stepHeading.current?.focus()
  }, [step, celebrate])

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['seat-map', event.id] })
    queryClient.invalidateQueries({ queryKey: ['bookings'] })
    queryClient.invalidateQueries({ queryKey: ['events'] })
  }

  /** Book, or pick up the unpaid booking this person already has for this show. */
  async function holdOrResume({ choice, key }: Hold): Promise<Booking> {
    try {
      return await bookSeats(event.id, choice, key)
    } catch (err) {
      if (!(err instanceof ApiError) || err.code !== 'PAYMENT_PENDING') throw err
      const id = (err.details as { booking_id?: string } | null)?.booking_id
      const unpaid = (await fetchMyBookings('upcoming')).items.find((b) => b.id === id && b.payment)
      if (!unpaid) throw err
      return unpaid
    }
  }

  const hold = useMutation<Booking, Error, Hold>({
    mutationFn: holdOrResume,
    onSuccess: (b) => {
      setBooking(b)
      setStep(b.status === 'confirmed' ? 'done' : 'review')
      setCelebrate(b.status === 'confirmed')
    },
    onError: (err) => {
      if (err instanceof ApiError && err.code === 'SEAT_TAKEN') {
        const gone = ((err.details as { taken?: string[] } | null)?.taken ?? []).map(String)
        setTaken(gone)
        setSelected((s) => s.filter((label) => !gone.includes(label)))
        setKey(newKey())
      }
    },
    onSettled: refresh,
  })

  const pay = useMutation<Booking, Error>({
    mutationFn: () => payForBooking(booking!.id, booking!.payment!, event.name),
    onSuccess: (b) => {
      setBooking(b)
      setStep('done')
      setCelebrate(b.status === 'confirmed')
    },
    onSettled: refresh,
  })

  const chooseCount = (n: number) => {
    setCount(n)
    setSelected((s) => s.slice(-n))
    const fresh = newKey()
    setKey(fresh)
    hold.reset()
    if (seatMap.data?.picks === 'server') hold.mutate({ choice: { tickets: n }, key: fresh })
    else setStep('seats')
  }

  const toggle = (label: string) => {
    setTaken([])
    hold.reset()
    setKey(newKey())
    setSelected((s) => (s.includes(label) ? s.filter((x) => x !== label) : [...s, label].slice(-count)))
  }

  const closeCelebration = useCallback(() => setCelebrate(false), [])
  const price = Number(event.ticket_price)
  const header = (
    <div>
      <h2 className="font-display text-3xl font-bold">{event.name}</h2>
      <p className="opacity-80">{event.venue} · {formatDateTime(event.starts_at)}</p>
    </div>
  )

  if (step === 'count' && (!event.can_book || event.seats_available === 0)) {
    return (
      <div className="mx-auto max-w-lg space-y-4">
        {header}
        <div className="rounded-3xl p-6 ring-1 ring-current/15">
          <h3 className="text-2xl font-bold">{event.seats_available === 0 ? 'Sold out' : 'Booking closed'}</h3>
          <p className="mt-1 opacity-80">
            {event.seats_available === 0 ? 'Every seat is taken. Try another time.' : 'This one has started or is no longer on sale.'}
          </p>
        </div>
      </div>
    )
  }

  if (step === 'done' && booking) {
    return (
      <div className="mx-auto max-w-2xl space-y-5">
        <h3 ref={stepHeading} tabIndex={-1} className="text-center font-display text-4xl font-bold outline-none">You're going!</h3>
        <Ticket booking={booking} event={event} />
        {celebrate && <BookedDialog booking={booking} event={event} onClose={closeCelebration} />}
        <div className="text-center">
          <Link to="/bookings" className="inline-block rounded-full bg-[var(--accent)] px-6 py-3 font-semibold text-[var(--on-accent)]">
            All my bookings
          </Link>
        </div>
      </div>
    )
  }

  if (step === 'review' && booking) {
    const closed = pay.error instanceof CheckoutClosed
    return (
      <section aria-labelledby="review-title" className="mx-auto max-w-md space-y-5">
        {header}
        <div className="space-y-3 rounded-3xl p-6 ring-1 ring-current/15">
          <h3 id="review-title" ref={stepHeading} tabIndex={-1} className="text-xl font-bold outline-none">Review your booking</h3>
          {booking.seat_labels?.length ? (
            <div className="flex justify-between gap-4"><span className="opacity-80">Seats</span><span className="font-semibold">{booking.seat_labels.join(', ')}</span></div>
          ) : null}
          <div className="flex justify-between gap-4">
            <span className="opacity-80">{booking.tickets} × {formatPrice(booking.unit_price ?? event.ticket_price)}</span>
            <span className="font-display text-2xl font-bold">{formatPrice(booking.total_price)}</span>
          </div>
          {booking.expires_at && <p className="text-sm">Seats held till {formatTime(booking.expires_at)}</p>}
        </div>
        {closed ? <Alert>Payment not finished. Your seats stay held till the time above.</Alert> : pay.error && <Alert>{pay.error.message}</Alert>}
        <Button className="w-full !py-4 text-lg" onClick={() => pay.mutate()} disabled={pay.isPending || !booking.payment}>
          {pay.isPending ? 'Paying…' : `Pay ${formatPrice(booking.total_price)}`}
        </Button>
      </section>
    )
  }

  if (step === 'seats') {
    const ready = selected.length === count
    const seatError =
      hold.error instanceof ApiError && hold.error.code === 'SEAT_TAKEN'
        ? `${taken.join(', ')} ${taken.length === 1 ? 'was' : 'were'} just taken. Pick ${count - selected.length} more.`
        : hold.error?.message
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          {header}
          <button type="button" className="text-sm font-semibold underline" onClick={() => setStep('count')}>
            {count} {count === 1 ? 'seat' : 'seats'} · change
          </button>
        </div>
        <h3 ref={stepHeading} tabIndex={-1} className="text-xl font-bold outline-none">
          Pick {count} {count === 1 ? 'seat' : 'seats'}
        </h3>
        {seatMap.isPending ? (
          <div className="h-48 animate-pulse rounded-3xl bg-current/10" aria-label="Loading seats" />
        ) : seatMap.isError ? (
          <div className="space-y-3"><Alert>{seatMap.error.message}</Alert><Button variant="ghost" onClick={() => seatMap.refetch()}>Try again</Button></div>
        ) : (
          <SeatPicker map={seatMap.data} selected={selected} onToggle={toggle} />
        )}
        {seatError && <Alert>{seatError}</Alert>}
        <div className="sticky bottom-20 flex items-center justify-between gap-4 rounded-3xl bg-card p-4 text-ink shadow-xl ring-1 ring-line sm:bottom-4">
          <div>
            <p className="text-sm text-ink-soft">{selected.length ? selected.join(', ') : `Pick ${count} ${count === 1 ? 'seat' : 'seats'}`}</p>
            <p className="font-display text-2xl font-bold">{formatPrice(price * count)}</p>
          </div>
          <Button onClick={() => hold.mutate({ choice: { seats: selected }, key })} disabled={!ready || hold.isPending}>
            {hold.isPending ? 'Holding seats…' : 'Continue'}
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-lg space-y-6">
      {header}
      <div role="group" aria-labelledby="how-many" className="space-y-4 rounded-3xl p-6 ring-1 ring-current/15">
        <h3 id="how-many" ref={stepHeading} tabIndex={-1} className="text-2xl font-bold outline-none">How many seats?</h3>
        <div className="grid grid-cols-5 gap-2">
          {Array.from({ length: max }, (_, i) => i + 1).map((n) => (
            <button
              key={n}
              type="button"
              onClick={() => chooseCount(n)}
              aria-pressed={n === count}
              disabled={hold.isPending || !seatMap.data}
              className={`h-14 rounded-2xl text-xl font-bold tabular-nums ring-1 ring-[var(--accent)] hover:bg-[var(--accent)] hover:text-[var(--on-accent)] ${n === count ? 'bg-[var(--accent)] text-[var(--on-accent)]' : ''}`}
            >
              {n}
            </button>
          ))}
        </div>
        <p className="text-sm opacity-80">{formatPrice(price)} each · up to {MAX_PER_BOOKING} per booking</p>
      </div>
      {hold.error && <Alert>{hold.error.message}</Alert>}
    </div>
  )
}
