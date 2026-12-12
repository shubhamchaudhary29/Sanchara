import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { logInAs, renderAt } from '../test/utils'
import { makeEvent, makeTrip, page } from '../test/fixtures'
import EventsPage from './EventsPage'

const routes = <Route path="/" element={<EventsPage />} />

function serve(handler: (url: URL) => { status?: number; body: unknown }) {
  const fn = vi.fn(async (input: RequestInfo | URL) => {
    const { status = 200, body } = handler(new URL(String(input)))
    return new Response(JSON.stringify(body), { status })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

const urls = (fn: ReturnType<typeof serve>) =>
  fn.mock.calls.map(([input]) => new URL(String(input)))

describe('EventsPage', () => {
  beforeEach(() => logInAs('user'))

  it('shows upcoming events with rupee prices and seat counts', async () => {
    serve(() => ({
      body: page([
        makeEvent({ name: 'Coldplay Live', ticket_price: '2500.00', seats_available: 120 }),
        makeEvent({ name: 'Arijit Singh', seats_available: 4, ticket_price: '999.00' }),
      ]),
    }))
    renderAt('/', routes)

    const coldplay = await screen.findByRole('article', { name: /coldplay live/i })
    expect(within(coldplay).getByText('₹2,500')).toBeInTheDocument()
    expect(within(coldplay).getByText('120 seats left')).toBeInTheDocument()
    const arijit = screen.getByRole('article', { name: /arijit singh/i })
    expect(within(arijit).getByText('Only 4 seats left')).toBeInTheDocument()
  })

  it('marks sold-out events', async () => {
    serve(() => ({ body: page([makeEvent({ name: 'Gone', seats_available: 0, can_book: false })]) }))
    renderAt('/', routes)

    const card = await screen.findByRole('article', { name: /gone/i })
    expect(within(card).getByText('Sold out')).toBeInTheDocument()
  })

  it('searches by name once typing pauses, not on every keystroke', async () => {
    const fetch = serve(() => ({ body: page([]) }))
    renderAt('/', routes)
    await screen.findByText(/no events/i)

    await userEvent.setup().type(screen.getByRole('searchbox', { name: /search/i }), 'cold')

    await waitFor(() => {
      const searches = urls(fetch).filter((u) => u.pathname === '/api/events/search')
      expect(searches).toHaveLength(1)
      expect(searches[0].searchParams.get('q')).toBe('cold')
    })
  })

  it('has a tab per category and picking one filters the list', async () => {
    const fetch = serve(() => ({ body: page([]) }))
    renderAt('/', routes)
    await screen.findByText(/no events/i)

    const tabs = screen.getAllByRole('tab').map((t) => t.textContent)
    expect(tabs).toEqual(['All', 'Movies', 'Trains', 'Buses', 'Flights'])
    await userEvent.setup().click(screen.getByRole('tab', { name: 'Trains' }))

    await waitFor(() => {
      const last = urls(fetch).at(-1)!
      expect(last.pathname).toBe('/api/events/search')
      expect(last.searchParams.get('category')).toBe('train')
    })
    expect(screen.getByRole('tab', { name: 'Trains' })).toHaveAttribute('aria-selected', 'true')
  })

  it('restores the tab and filters from the URL on load', async () => {
    const fetch = serve(() => ({ body: page([]) }))
    renderAt('/?category=flight&min_price=500', routes)

    await screen.findByText(/no events/i)
    const first = urls(fetch)[0]
    expect(first.pathname).toBe('/api/events/search')
    expect(first.searchParams.get('category')).toBe('flight')
    expect(first.searchParams.get('min_price')).toBe('500')
    expect(screen.getByRole('tab', { name: 'Flights' })).toHaveAttribute('aria-selected', 'true')
  })

  it('shows a train with its route, departure and arrival', async () => {
    serve(() => ({ body: page([makeTrip()]) }))
    renderAt('/?category=train', routes)

    const card = await screen.findByRole('article', { name: /mumbai rajdhani/i })
    expect(within(card).getByText('New Delhi → Mumbai Central')).toBeInTheDocument()
    expect(within(card).getByText(/departs/i)).toHaveTextContent('5:00 pm')
    expect(within(card).getByText(/arrives/i)).toHaveTextContent('9:00 am')
    expect(within(card).getByText('Indian Railways')).toBeInTheDocument()
  })

  it('searches trips by origin, destination and travel date', async () => {
    const fetch = serve(() => ({ body: page([]) }))
    const user = userEvent.setup()
    renderAt('/?category=bus', routes)
    await screen.findByText(/no events/i)

    await user.type(screen.getByLabelText(/leaving from/i), 'delhi')
    await user.type(screen.getByLabelText(/going to/i), 'jaipur')
    await user.type(screen.getByLabelText(/travel date/i), '2027-01-28')

    await waitFor(() => {
      const last = urls(fetch).at(-1)!
      expect(last.searchParams.get('origin')).toBe('delhi')
      expect(last.searchParams.get('destination')).toBe('jaipur')
      expect(last.searchParams.get('date')).toBe('2027-01-28')
    })
  })

  it('only shows route search on trip tabs', async () => {
    serve(() => ({ body: page([]) }))
    renderAt('/?category=movie', routes)
    await screen.findByText(/no events/i)

    expect(screen.queryByLabelText(/leaving from/i)).not.toBeInTheDocument()
  })

  it('explains when nothing matches', async () => {
    serve(() => ({ body: page([]) }))
    renderAt('/', routes)

    expect(await screen.findByText(/no events/i)).toBeInTheDocument()
  })

  it('shows an error with a retry button when loading fails', async () => {
    let calls = 0
    serve(() => {
      calls += 1
      return calls === 1
        ? { status: 500, body: { error: { code: 'INTERNAL_ERROR', message: 'Something went wrong.' } } }
        : { body: page([makeEvent({ name: 'Back again' })]) }
    })
    renderAt('/', routes)

    await userEvent.setup().click(await screen.findByRole('button', { name: /try again/i }))

    expect(await screen.findByRole('article', { name: /back again/i })).toBeInTheDocument()
  })
})
