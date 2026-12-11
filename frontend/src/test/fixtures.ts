import type { Event, Page } from '../api/types'

export function makeEvent(overrides: Partial<Event> = {}): Event {
  return {
    id: crypto.randomUUID(),
    code: 'CP-DEL-2026',
    name: 'Coldplay Live',
    venue: 'JLN Stadium, Delhi',
    category: 'concert',
    starts_at: '2027-01-28T13:30:00Z',
    ticket_price: '2500.00',
    seats_available: 120,
    can_book: true,
    ...overrides,
  }
}

export function page<T>(items: T[]): Page<T> {
  return { items, total: items.length, limit: 20, offset: 0 }
}
