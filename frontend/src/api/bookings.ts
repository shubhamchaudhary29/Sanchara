import { api } from '.'
import type { Booking, MyBooking, Page, SeatMap } from './types'

export function bookTickets(eventId: string, tickets: number, idempotencyKey: string) {
  return api.request<Booking>(`/api/events/${eventId}/book`, {
    method: 'POST',
    body: { tickets },
    headers: { 'Idempotency-Key': idempotencyKey },
  })
}

/** Book chosen seats, or a number of tickets when the server assigns seats. */
export function bookSeats(eventId: string, choice: { seats: string[] } | { tickets: number }, idempotencyKey: string) {
  return api.request<Booking>(`/api/events/${eventId}/book`, {
    method: 'POST',
    body: choice,
    headers: { 'Idempotency-Key': idempotencyKey },
  })
}

// Quiet: the booking page shows its own Retry.
export const fetchSeatMap = (eventId: string) => api.request<SeatMap>(`/api/events/${eventId}/seats`, { quiet: true })

// Quiet: My Bookings shows its own error with a Retry button.
export type When = 'upcoming' | 'past'

/** Upcoming or past bookings; the server decides which is which by its own clock. */
export const fetchMyBookings = (when: When) =>
  api.request<Page<MyBooking>>(`/api/bookings/me?limit=50&when=${when}`, { quiet: true })

export type CheckoutResult = {
  razorpay_payment_id: string
  razorpay_order_id: string
  razorpay_signature: string
}

export const verifyPayment = (bookingId: string, result: CheckoutResult) =>
  api.request<Booking>(`/api/bookings/${bookingId}/payment/verify`, {
    method: 'POST',
    body: {
      razorpay_payment_id: result.razorpay_payment_id,
      razorpay_signature: result.razorpay_signature,
    },
  })

export const cancelBooking = (bookingId: string) =>
  api.request<Booking>(`/api/bookings/${bookingId}/cancel`, { method: 'POST' })
