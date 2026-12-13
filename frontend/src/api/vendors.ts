import { ApiError, api } from '.'
import type { Category, Vendor } from './types'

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
