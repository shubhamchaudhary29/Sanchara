import { createApiClient } from './client'
import { readToken } from '../auth/token'

export const UNAUTHORIZED_EVENT = 'sanchara:unauthorized'
/** Carries an ApiError the whole app should show (403, 5xx, offline). */
export const API_ERROR_EVENT = 'sanchara:api-error'

export const api = createApiClient({
  baseUrl: import.meta.env.VITE_API_URL ?? 'http://localhost:8000',
  getToken: readToken,
  onUnauthorized: () => window.dispatchEvent(new Event(UNAUTHORIZED_EVENT)),
  onError: (error) => window.dispatchEvent(new CustomEvent(API_ERROR_EVENT, { detail: error })),
})

export { ApiError } from './client'
