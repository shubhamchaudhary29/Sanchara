import { api } from '.'
import type { Category, Event, Page, Vendor, VendorStatus } from './types'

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

export type AdminVendor = Vendor & { user_name: string; user_email: string }
export type VendorAction = 'verify' | 'reject' | 'suspend' | 'reinstate'

export const fetchAdminVendors = (status: VendorStatus) =>
  api.request<{ items: AdminVendor[]; total: number }>(`/api/admin/vendors?status=${status}`)

/** Reject and suspend need a reason; verify and reinstate send no body. */
export const reviewVendor = (id: string, action: VendorAction, reason?: string) =>
  api.request<AdminVendor>(`/api/admin/vendors/${id}/${action}`, {
    method: 'POST',
    ...(reason !== undefined ? { body: { reason } } : {}),
  })
