import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { makeTrip, page } from '../../test/fixtures'
import { renderApp } from '../../test/renderApp'
import { logInAs } from '../../test/utils'

type Reply = { status?: number; body: unknown }

function serve(handler: (url: URL, init?: RequestInit) => Reply) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const { status = 200, body } = handler(new URL(String(input), 'http://localhost'), init)
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

const searches = (fn: ReturnType<typeof serve>) =>
  fn.mock.calls.map(([input]) => new URL(String(input), 'http://localhost')).filter((u) => u.pathname.startsWith('/api/events'))

const rajdhani = makeTrip({ id: 'trip-1', seats_available: 120 }) // 5:00 pm → 9:00 am next day, India time

beforeEach(() => logInAs('user'))

describe('journey search', () => {
  it('runs the search from From, To and date, and swap swaps', async () => {
    const fetch = serve(() => ({ body: page([]) }))
    const user = userEvent.setup()
    renderApp('/trains')

    const search = await screen.findByRole('search', { name: /find trains/i })
    await user.type(within(search).getByLabelText('From'), 'New Delhi')
    await user.type(within(search).getByLabelText('To'), 'Mumbai')
    await user.type(within(search).getByLabelText('Date'), '2027-01-28')
    await user.click(within(search).getByRole('button', { name: /^search$/i }))

    await waitFor(() => {
      const last = searches(fetch).at(-1)!
      expect(last.pathname).toBe('/api/events/search')
      expect(last.searchParams.get('category')).toBe('train')
      expect(last.searchParams.get('origin')).toBe('New Delhi')
      expect(last.searchParams.get('destination')).toBe('Mumbai')
      expect(last.searchParams.get('date')).toBe('2027-01-28')
    })

    await user.click(within(search).getByRole('button', { name: /swap from and to/i }))
    expect(within(search).getByLabelText('From')).toHaveValue('Mumbai')
    expect(within(search).getByLabelText('To')).toHaveValue('New Delhi')
  })

  it('shows each journey as departure, duration and arrival', async () => {
    serve(() => ({ body: page([rajdhani]) }))
    renderApp('/trains')

    const row = await screen.findByRole('article', { name: /12951 mumbai rajdhani/i })
    expect(within(row).getByText('5:00 pm')).toBeInTheDocument()
    expect(within(row).getByText('9:00 am')).toBeInTheDocument()
    expect(within(row).getByText('+1 day')).toBeInTheDocument() // arrives the next morning
    expect(within(row).getByText(/16h/)).toBeInTheDocument()
    expect(within(row).getByText('New Delhi')).toBeInTheDocument()
    expect(within(row).getByText('Mumbai Central')).toBeInTheDocument()
    expect(within(row).getByText('₹3,200')).toBeInTheDocument()
    expect(within(row).getByText('120 seats left')).toBeInTheDocument()
    expect(within(row).getByRole('link', { name: /book/i })).toHaveAttribute('href', '/trains/book/trip-1')
  })
})

describe('ported from the old events page', () => {
  it('says sold out in words and offers no booking', async () => {
    serve(() => ({ body: page([makeTrip({ name: 'Gone Express', seats_available: 0, can_book: false })]) }))
    renderApp('/trains')

    const row = await screen.findByRole('article', { name: /gone express/i })
    expect(within(row).getByText('Sold out')).toBeInTheDocument()
    expect(within(row).queryByRole('link', { name: /book/i })).not.toBeInTheDocument()
  })

  it('keeps name and price behind one Filters button', async () => {
    const fetch = serve(() => ({ body: page([]) }))
    const user = userEvent.setup()
    renderApp('/flights')

    const filters = await screen.findByRole('button', { name: /filters/i })
    expect(filters).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByLabelText(/max price/i)).not.toBeInTheDocument()

    await user.click(filters)
    await user.type(screen.getByLabelText(/airline or flight/i), '6E')
    await user.type(screen.getByLabelText(/max price/i), '5000')
    await user.click(screen.getByRole('button', { name: /^search$/i }))

    await waitFor(() => {
      const last = searches(fetch).at(-1)!
      expect(last.searchParams.get('category')).toBe('flight')
      expect(last.searchParams.get('q')).toBe('6E')
      expect(last.searchParams.get('max_price')).toBe('5000')
    })
  })

  it('restores the search from the URL', async () => {
    const fetch = serve(() => ({ body: page([]) }))
    renderApp('/buses?origin=Pune&date=2027-02-01')

    expect(await screen.findByLabelText('From')).toHaveValue('Pune')
    await waitFor(() => expect(searches(fetch).at(-1)!.searchParams.get('origin')).toBe('Pune'))
  })

  it('explains when nothing matches', async () => {
    serve(() => ({ body: page([]) }))
    renderApp('/buses')

    expect(await screen.findByText(/no buses found/i)).toBeInTheDocument()
  })

  it('shows an error with a retry button when loading fails', async () => {
    let fail = true
    serve(() => (fail ? { status: 500, body: { error: { code: 'X', message: 'Server hiccup', details: null, request_id: 'r' } } } : { body: page([rajdhani]) }))
    const user = userEvent.setup()
    renderApp('/trains')

    expect(await screen.findByText('Server hiccup')).toBeInTheDocument()
    fail = false
    await user.click(screen.getByRole('button', { name: /try again/i }))
    expect(await screen.findByRole('article', { name: /rajdhani/i })).toBeInTheDocument()
  })
})

describe('booking a journey', () => {
  it('books by count and shows the seats the server assigned', async () => {
    const fetch = serve((url, init) => {
      if (url.pathname.endsWith('/seats')) {
        return { body: { scheme: 'train', rows: 1, columns: 8, aisles_after: [4], picks: 'server', seats: [] } }
      }
      if (url.pathname.endsWith('/book') && init?.method === 'POST') {
        return {
          status: 201,
          body: {
            id: 'b1', event_id: 'trip-1', tickets: 2, status: 'pending_payment', unit_price: '3200.00',
            total_price: '6400.00', seat_labels: ['3', '4'], expires_at: '2027-01-28T12:10:00Z',
            payment: { order_id: 'o', key_id: 'k', amount_paise: 640000, currency: 'INR' },
          },
        }
      }
      return { body: page([rajdhani]) }
    })
    const user = userEvent.setup()
    renderApp('/trains/book/trip-1?origin=New+Delhi')

    const howMany = await screen.findByRole('group', { name: /how many seats/i })
    await waitFor(() => expect(fetch.mock.calls.some(([u]) => String(u).endsWith('/seats'))).toBe(true))
    await user.click(within(howMany).getByRole('button', { name: '2' }))

    const review = await screen.findByRole('region', { name: /review/i })
    expect(within(review).getByText('3, 4')).toBeInTheDocument()
    expect(screen.queryByText(/screen this way|pick \d+ seats?/i)).not.toBeInTheDocument()
    const book = fetch.mock.calls.find(([u]) => String(u).endsWith('/book'))!
    expect(JSON.parse(String(book[1]!.body))).toEqual({ tickets: 2 })
  })
})
