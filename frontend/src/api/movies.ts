import { api } from '.'
import type { Event, Movie, Page } from './types'

export function fetchMovies(): Promise<Page<Movie>> {
  return api.request<Page<Movie>>('/api/movies?limit=48', { quiet: true }) // the page shows its own Retry
}

/** Every upcoming show of one title. The page groups them by day and cinema. */
export function fetchMovieShows(title: string): Promise<Page<Event>> {
  const query = new URLSearchParams({ movie: title, category: 'movie', limit: '100' })
  return api.request<Page<Event>>(`/api/events/search?${query}`, { quiet: true })
}
