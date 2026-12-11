import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { logInAs, renderAt } from '../test/utils'
import { makeMyBooking, page } from '../test/fixtures'
import MyBookingsPage from './MyBookingsPage'

const routes = <Route path="/bookings" element={<MyBookingsPage />} />

describe('MyBookingsPage', () => {
  beforeEach(() => logInAs('user'))

  it('lists my bookings with totals, and Cancel only where it is allowed', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(page([
      makeMyBooking({ id: 'b1', total_price: '5000.00', can_cancel: true }),
      makeMyBooking({ id: 'b2', status: 'cancelled', can_cancel: false,
        event: { ...makeMyBooking().event, name: 'Old Show' } }),
    ])))))
    renderAt('/bookings', routes)

    const active = await screen.findByRole('article', { name: /coldplay live/i })
    expect(within(active).getByText('₹5,000')).toBeInTheDocument()
    expect(within(active).getByText(/confirmed/i)).toBeInTheDocument()
    expect(within(active).getByRole('button', { name: /cancel booking/i })).toBeInTheDocument()

    const cancelled = screen.getByRole('article', { name: /old show/i })
    expect(within(cancelled).getByText(/cancelled/i)).toBeInTheDocument()
    expect(within(cancelled).queryByRole('button', { name: /cancel booking/i })).not.toBeInTheDocument()
  })

  it('asks before cancelling, then cancels and refreshes the list', async () => {
    const booking = makeMyBooking({ id: 'b1' })
    let cancelled = false
    const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith('/api/bookings/b1/cancel') && init?.method === 'POST') {
        cancelled = true
        return new Response(JSON.stringify({ ...booking, status: 'cancelled' }))
      }
      const current = cancelled ? { ...booking, status: 'cancelled', can_cancel: false } : booking
      return new Response(JSON.stringify(page([current])))
    })
    vi.stubGlobal('fetch', fetch)
    const user = userEvent.setup()
    renderAt('/bookings', routes)

    await user.click(await screen.findByRole('button', { name: /cancel booking/i }))
    expect(screen.getByText(/seats go back on sale/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /yes, cancel/i }))

    const card = await screen.findByRole('article', { name: /coldplay live/i })
    expect(await within(card).findByText(/cancelled/i)).toBeInTheDocument()
    expect(within(card).queryByRole('button', { name: /cancel booking/i })).not.toBeInTheDocument()
  })

  it('has a friendly empty state', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(page([])))))
    renderAt('/bookings', routes)

    expect(await screen.findByText(/no bookings yet/i)).toBeInTheDocument()
  })
})
