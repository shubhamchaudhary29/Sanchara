export type Category = 'movie' | 'train' | 'bus' | 'flight'

export const TRANSPORT: readonly Category[] = ['train', 'bus', 'flight']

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
  /** Train, bus and flight only; null for movies. */
  origin: string | null
  destination: string | null
  arrives_at: string | null
  operator: string | null
  source: string
  can_book: boolean
}

export type Booking = {
  id: string
  user_id: string
  event_id: string
  tickets: number
  unit_price: string
  total_price: string
  status: BookingStatus
  booked_at: string
  cancelled_at: string | null
  /** When an unpaid hold runs out. */
  expires_at: string | null
  amount_paise: number | null
  currency: string
  /** Set while the booking waits for payment: opens Razorpay Checkout. */
  payment: Payment | null
  /** The seats this booking holds or held, e.g. ["C5", "C6"]. */
  seat_labels?: string[] | null
}

export type BookingStatus = 'pending_payment' | 'confirmed' | 'cancelled' | 'expired'

export type Payment = { order_id: string; key_id: string; amount_paise: number; currency: string }

export type Refund = { status: 'pending' | 'processed'; amount_paise: number }

export type MyBooking = Booking & {
  can_cancel: boolean
  refund: Refund | null
  event: Pick<Event, 'id' | 'code' | 'name' | 'venue' | 'category' | 'starts_at'>
}

/** One title in "now showing", grouped by the server. */
export type Movie = {
  title: string
  next_show: string
  from_price: string
  shows: number
  cinemas: number
}

export type Seat = { label: string; row: number; col: number; taken: boolean }

/** `GET /api/events/{id}/seats`. `picks` says whether the customer chooses seats or the server assigns them. */
export type SeatMap = {
  scheme: Category
  rows: number
  columns: number
  aisles_after: number[]
  picks: 'customer' | 'server'
  seats: Seat[]
}

export type VendorStatus = 'pending' | 'verified' | 'rejected' | 'suspended'

export type Vendor = {
  id: string
  business_name: string
  contact_phone: string
  categories: Category[]
  status: VendorStatus
  status_reason: string | null
  reviewed_at: string | null
  created_at: string
}
