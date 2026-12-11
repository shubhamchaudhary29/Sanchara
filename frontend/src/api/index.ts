import { createApiClient } from './client'
import { readToken } from '../auth/token'

export const UNAUTHORIZED_EVENT = 'sanchara:unauthorized'

export const api = createApiClient({
  baseUrl: import.meta.env.VITE_API_URL ?? 'http://localhost:8000',
  getToken: readToken,
  onUnauthorized: () => window.dispatchEvent(new Event(UNAUTHORIZED_EVENT)),
})

export { ApiError } from './client'
