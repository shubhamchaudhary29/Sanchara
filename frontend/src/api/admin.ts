import { api } from '.'
import type { Category, Event, Page } from './types'

export type EventInput = {
  code: string
  name: string
  venue: string
  category: Category
  starts_at: string
  ticket_price: string
  seats_available?: number
  origin?: string | null
  destination?: string | null
  arrives_at?: string | null
  operator?: string | null
}

export const fetchAdminEvents = () => api.request<Page<Event>>('/api/events?limit=100')

export const createEvent = (input: EventInput) =>
  api.request<Event>('/api/events', { method: 'POST', body: input })

export const updateEvent = (id: string, input: Omit<EventInput, 'seats_available'>) =>
  api.request<Event>(`/api/events/${id}`, { method: 'PUT', body: input })

export const deleteEvent = (id: string) => api.request<null>(`/api/events/${id}`, { method: 'DELETE' })

export const addSeats = (id: string, seats: number) =>
  api.request<Event>(`/api/events/${id}/add-seats`, { method: 'POST', body: { seats } })
