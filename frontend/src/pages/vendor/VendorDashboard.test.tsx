import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { makeEvent, page } from '../../test/fixtures'
import { renderApp } from '../../test/renderApp'
import { logInAs } from '../../test/utils'

const vendor = (overrides = {}) => ({
  id: 'v1', business_name: 'Saket Talkies', contact_phone: '+91 98100 00000',
  categories: ['movie', 'bus'], status: 'verified', status_reason: null, reviewed_at: null,
  created_at: '2026-12-13T10:00:00Z', ...overrides,
})

const sales = {
  items: [
    { listing_id: 'e1', code: 'INT-1', name: 'Interstellar', category: 'movie', starts_at: '2027-01-28T13:30:00Z',
      deleted: false, bookings: 3, tickets: 7, revenue: '2100.00' },
  ],
  totals: { bookings: 3, tickets: 7, revenue: '2100.00' },
}

function serve(me: unknown, extra: (url: string, init?: RequestInit) => { status?: number; body: unknown } | undefined = () => undefined) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    const reply = extra(url, init) ??
      (url.endsWith('/api/vendor/me') ? { body: me }
        : url.includes('/api/vendor/sales') ? { body: sales }
          : url.includes('/api/vendor/listings') ? { body: page([makeEvent({ id: 'e1', name: 'Interstellar' })]) }
            : { body: page([]) })
    return new Response(JSON.stringify(reply.body), { status: reply.status ?? 200, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

describe('vendor dashboard', () => {
  beforeEach(() => logInAs('user'))

  it('shows sales totals and each listing', async () => {
    serve(vendor())
    renderApp('/vendor')

    const totals = await screen.findByRole('region', { name: /sales/i })
    expect(within(totals).getByText('₹2,100')).toBeInTheDocument()
    expect(within(totals).getByText('7')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: /saket talkies/i })).toBeInTheDocument()
    expect(await screen.findByRole('cell', { name: 'Interstellar' })).toBeInTheDocument()
  })

  it('only offers the categories the vendor was approved for', async () => {
    serve(vendor({ categories: ['movie', 'bus'] }))
    const user = userEvent.setup()
    renderApp('/vendor')

    await user.click(await screen.findByRole('button', { name: /new listing/i }))
    const options = within(screen.getByLabelText('Category')).getAllByRole('option').map((o) => o.textContent)
    expect(options).toEqual(['Movie', 'Bus'])
  })

  it('creates a listing through the vendor endpoint', async () => {
    const fetch = serve(vendor({ categories: ['movie'] }), (url, init) =>
      url.endsWith('/api/vendor/listings') && init?.method === 'POST' ? { status: 201, body: makeEvent() } : undefined,
    )
    const user = userEvent.setup()
    renderApp('/vendor')

    await user.click(await screen.findByRole('button', { name: /new listing/i }))
    await user.type(screen.getByLabelText('Code'), 'INT-2')
    await user.type(screen.getByLabelText('Name'), 'Interstellar')
    await user.type(screen.getByLabelText('Venue'), 'Saket Talkies, Screen 1')
    await user.type(screen.getByLabelText('Starts at'), '2030-01-28T19:00')
    await user.type(screen.getByLabelText(/price/i), '300')
    await user.type(screen.getByLabelText(/seats/i), '96')
    await user.click(screen.getByRole('button', { name: /save|create/i }))

    await waitFor(() => {
      const post = fetch.mock.calls.find(([u, i]) => String(u).endsWith('/api/vendor/listings') && i?.method === 'POST')
      expect(post).toBeDefined()
      expect(JSON.parse(String(post![1]!.body))).toMatchObject({ code: 'INT-2', category: 'movie', seats_available: 96 })
    })
    expect(fetch.mock.calls.some(([u, i]) => String(u).endsWith('/api/events') && i?.method === 'POST')).toBe(false)
  })

  it('shows a 403 page to someone who is not a vendor', async () => {
    serve({}, (url) =>
      url.endsWith('/api/vendor/me')
        ? { status: 404, body: { error: { code: 'NOT_FOUND', message: 'No vendor', details: null, request_id: 'r' } } }
        : undefined,
    )
    renderApp('/vendor')

    expect(await screen.findByRole('heading', { name: /forbidden/i })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /account menu/i }))
    expect(screen.getByRole('menuitem', { name: /sell on sanchara/i })).toBeInTheDocument()
  })
})
