import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { makeEvent, page } from '../../test/fixtures'
import { renderApp } from '../../test/renderApp'
import { logInAs } from '../../test/utils'

type Route = [RegExp, unknown]

/** Answer each request by URL, so the order of requests doesn't matter. */
function serve(...routes: Route[]) {
  const fn = vi.fn(async (url: string) => {
    const hit = routes.find(([pattern]) => pattern.test(url))
    return new Response(JSON.stringify(hit ? hit[1] : {}), {
      status: hit ? 200 : 404,
      headers: { 'Content-Type': 'application/json' },
    })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

const movie = (title: string, overrides = {}) => ({
  title,
  next_show: '2027-01-28T13:30:00Z',
  from_price: '250.00',
  shows: 6,
  cinemas: 3,
  ...overrides,
})

// Times read in India time: 13:30Z is 7:00 pm.
const show = (id: string, venue: string, startsAt: string, seats = 80) =>
  makeEvent({ id, name: 'Interstellar', venue, starts_at: startsAt, seats_available: seats, ticket_price: '300.00' })

beforeEach(() => logInAs('user'))

describe('now showing', () => {
  it('shows one card per movie', async () => {
    serve([/\/api\/movies/, { items: [movie('Interstellar'), movie('Dune: Part Two')], total: 2, limit: 24, offset: 0 }])

    renderApp('/movies')

    const grid = await screen.findByRole('list', { name: /now showing/i })
    const cards = within(grid).getAllByRole('listitem')
    expect(cards).toHaveLength(2)
    expect(within(cards[0]).getByRole('link', { name: /interstellar/i })).toHaveAttribute('href', '/movies/Interstellar')
    expect(within(cards[1]).getByText(/3 cinemas/i)).toBeInTheDocument()
  })
})

describe('movie page', () => {
  const shows = [
    show('a', 'PVR Saket', '2027-01-28T13:30:00Z'),
    show('b', 'PVR Saket', '2027-01-28T16:30:00Z'),
    show('c', 'INOX Nehru Place', '2027-01-28T14:00:00Z'),
    show('d', 'INOX Nehru Place', '2027-01-29T14:00:00Z'),
  ]

  it('starts on the first day and the date strip switches day', async () => {
    serve([/\/api\/events\/search/, page(shows)])
    renderApp('/movies/Interstellar')

    expect(await screen.findByRole('heading', { name: 'Interstellar' })).toBeInTheDocument()
    const days = screen.getByRole('group', { name: /pick a date/i })
    expect(within(days).getByRole('button', { name: /thu.*28/i })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getAllByRole('article')).toHaveLength(2) // two cinemas on the 28th
    expect(screen.getByRole('article', { name: 'PVR Saket' })).toBeInTheDocument() // venue names have spaces
    expect(screen.getByRole('link', { name: /7:00 pm/i })).toBeInTheDocument()

    await userEvent.click(within(days).getByRole('button', { name: /fri.*29/i }))

    const cinemas = screen.getAllByRole('article')
    expect(cinemas).toHaveLength(1)
    expect(within(cinemas[0]).getByRole('heading', { name: 'INOX Nehru Place' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /7:00 pm/i })).not.toBeInTheDocument()
  })

  it('says sold out and filling fast in words', async () => {
    serve([
      /\/api\/events\/search/,
      page([
        show('a', 'PVR Saket', '2027-01-28T13:30:00Z', 0),
        show('b', 'PVR Saket', '2027-01-28T16:30:00Z', 12),
        show('c', 'PVR Saket', '2027-01-28T17:30:00Z', 90),
      ]),
    ])
    renderApp('/movies/Interstellar')

    const soldOut = await screen.findByText('7:00 pm')
    expect(soldOut.closest('[aria-disabled="true"]')).not.toBeNull()
    expect(screen.getByText('Sold out')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /10:00 pm.*filling fast/i })).toHaveAttribute('href', '/movies/Interstellar/book/b')
    expect(screen.getByRole('link', { name: /11:00 pm/i })).not.toHaveAccessibleName(/filling fast/i)
  })

  it('asks the server only for this title', async () => {
    const fetch = serve([/\/api\/events\/search/, page(shows)])
    renderApp('/movies/Dune%3A%20Part%20Two')

    await screen.findByRole('heading', { name: 'Dune: Part Two' })
    const url = new URL(fetch.mock.calls[0][0] as string, 'http://x')
    expect(url.searchParams.get('movie')).toBe('Dune: Part Two')
    expect(url.searchParams.get('category')).toBe('movie')
  })
})
