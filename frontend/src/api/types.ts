export type Category = 'concert' | 'conference' | 'sports' | 'theatre'

export type Page<T> = { items: T[]; total: number; limit: number; offset: number }

export type User = { id: string; name: string; email: string; role: 'user' | 'admin' }

export type Event = {
  id: string
  code: string
  name: string
  venue: string
  category: Category
  starts_at: string
  ticket_price: string
  seats_available: number
  can_book: boolean
}

export type Booking = {
  id: string
  user_id: string
  event_id: string
  tickets: number
  unit_price: string
  total_price: string
  status: 'confirmed' | 'cancelled'
  booked_at: string
  cancelled_at: string | null
}

export type MyBooking = Booking & {
  can_cancel: boolean
  event: Pick<Event, 'id' | 'code' | 'name' | 'venue' | 'category' | 'starts_at'>
}
