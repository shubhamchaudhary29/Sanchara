import { api } from '.'
import type { Booking, MyBooking, Page } from './types'

export function bookTickets(eventId: string, tickets: number, idempotencyKey: string) {
  return api.request<Booking>(`/api/events/${eventId}/book`, {
    method: 'POST',
    body: { tickets },
    headers: { 'Idempotency-Key': idempotencyKey },
  })
}

export const fetchMyBookings = () => api.request<Page<MyBooking>>('/api/bookings/me?limit=50')

export const cancelBooking = (bookingId: string) =>
  api.request<Booking>(`/api/bookings/${bookingId}/cancel`, { method: 'POST' })
