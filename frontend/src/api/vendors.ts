import { ApiError, api } from '.'
import type { EventInput } from './admin'
import type { Category, Event, Page, Vendor } from './types'

export type VendorApplication = { business_name: string; contact_phone: string; categories: Category[] }

/** Your vendor account, or null if you haven't applied. Quiet: the page shows its own error. */
export async function fetchMyVendor(): Promise<Vendor | null> {
  try {
    return await api.request<Vendor>('/api/vendor/me', { quiet: true })
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) return null
    throw err
  }
}

export const applyAsVendor = (application: VendorApplication) =>
  api.request<Vendor>('/api/vendor/application', { method: 'POST', body: application })

export type SalesRow = {
  listing_id: string
  code: string
  name: string
  category: Category
  starts_at: string
  deleted: boolean
  bookings: number
  tickets: number
  revenue: string
}
export type SalesReport = { items: SalesRow[]; totals: { bookings: number; tickets: number; revenue: string } }

export const fetchMyListings = () => api.request<Page<Event>>('/api/vendor/listings?limit=100', { quiet: true })
export const fetchSales = () => api.request<SalesReport>('/api/vendor/sales', { quiet: true })
export const createListing = (input: EventInput) =>
  api.request<Event>('/api/vendor/listings', { method: 'POST', body: input })
