import { api } from '.'
import type { Category, Event, Page } from './types'

export const FILTER_KEYS = [
  'q', 'venue', 'category', 'origin', 'destination', 'date', 'from', 'to', 'min_price', 'max_price',
] as const

/** Plain list when no filter is set, the search endpoint otherwise. */
export function fetchEvents(params: URLSearchParams): Promise<Page<Event>> {
  const query = new URLSearchParams()
  for (const key of FILTER_KEYS) {
    const value = params.get(key)
    if (value) query.set(key, value)
  }
  query.set('limit', '50')
  const filtered = FILTER_KEYS.some((key) => params.get(key))
  return api.request<Page<Event>>(`/api/events${filtered ? '/search' : ''}?${query}`, { quiet: true }) // the page shows its own Retry
}

/** A section's search: the URL's filters, pinned to that section's category. */
export function journeyQuery(category: Category, params: URLSearchParams) {
  const query = new URLSearchParams(params)
  query.set('category', category)
  return query
}
