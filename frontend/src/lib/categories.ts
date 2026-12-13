import type { Category } from '../api/types'

export type CategoryInfo = {
  key: Category
  path: string
  label: string
  headline: string
  line: string
}

/** The four sections. Each one is its own little product with its own look and flow. */
export const CATEGORIES: CategoryInfo[] = [
  { key: 'movie', path: '/movies', label: 'Movies', headline: 'Catch a show tonight', line: 'Pick a showtime, then your seats.' },
  { key: 'train', path: '/trains', label: 'Trains', headline: 'Trains across India', line: 'Compare departures and book your berth.' },
  { key: 'bus', path: '/buses', label: 'Buses', headline: 'Buses, city to city', line: 'Choose a route, a date and your seat.' },
  { key: 'flight', path: '/flights', label: 'Flights', headline: 'Fly between cities', line: 'Compare departure times and fares.' },
]

export const categoryInfo = (key: Category) => CATEGORIES.find((c) => c.key === key)!
