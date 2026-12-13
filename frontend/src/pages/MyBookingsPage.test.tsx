import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { logInAs, renderAt } from '../test/utils'
import { makeMyBooking, page } from '../test/fixtures'
import { openCheckout } from '../lib/razorpay'
import MyBookingsPage from './MyBookingsPage'

vi.mock('../lib/razorpay', () => ({ openCheckout: vi.fn() }))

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

describe('MyBookingsPage with payments', () => {
  beforeEach(() => {
    logInAs('user')
    vi.mocked(openCheckout).mockReset()
  })

  it('lets me pay for an unpaid booking before it expires', async () => {
    const payment = { order_id: 'order_7', key_id: 'rzp_test_fake', amount_paise: 500000, currency: 'INR' }
    const fetch = vi.fn(async (input: RequestInfo | URL) =>
      String(input).endsWith('/payment/verify')
        ? new Response(JSON.stringify({ ...makeMyBooking({ id: 'b7' }), status: 'confirmed' }))
        : new Response(JSON.stringify(page([
          makeMyBooking({ id: 'b7', status: 'pending_payment', can_cancel: false, payment,
            expires_at: '2027-01-28T12:10:00Z' }),
        ]))),
    )
    vi.stubGlobal('fetch', fetch)
    vi.mocked(openCheckout).mockResolvedValue({
      razorpay_payment_id: 'pay_7', razorpay_order_id: 'order_7', razorpay_signature: 'sig',
    })
    const user = userEvent.setup()
    renderAt('/bookings', routes)

    const row = await screen.findByRole('article', { name: /coldplay live/i })
    expect(within(row).getByText(/awaiting payment/i)).toBeInTheDocument()
    expect(within(row).getByText(/pay by 5:40 pm/i)).toBeInTheDocument()
    await user.click(within(row).getByRole('button', { name: /pay now/i }))

    expect(vi.mocked(openCheckout).mock.calls[0][0]).toMatchObject({ order_id: 'order_7', amount: 500000 })
    await waitFor(() =>
      expect(fetch.mock.calls.some(([u]) => String(u).endsWith('/api/bookings/b7/payment/verify'))).toBe(true),
    )
  })

  it('shows expired bookings and where each refund is', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(page([
      makeMyBooking({ id: 'e1', status: 'expired', can_cancel: false,
        event: { ...makeMyBooking().event, name: 'Missed Show' } }),
      makeMyBooking({ id: 'r1', status: 'cancelled', can_cancel: false,
        refund: { status: 'processed', amount_paise: 500000 },
        event: { ...makeMyBooking().event, name: 'Refunded Show' } }),
      makeMyBooking({ id: 'r2', status: 'cancelled', can_cancel: false,
        refund: { status: 'pending', amount_paise: 500000 },
        event: { ...makeMyBooking().event, name: 'Waiting Show' } }),
    ])))))
    renderAt('/bookings', routes)

    const expired = await screen.findByRole('article', { name: /missed show/i })
    expect(within(expired).getByText(/expired/i)).toBeInTheDocument()
    expect(within(expired).queryByRole('button', { name: /pay now/i })).not.toBeInTheDocument()
    expect(within(screen.getByRole('article', { name: /refunded show/i })).getByText(/₹5,000 refunded/i))
      .toBeInTheDocument()
    expect(within(screen.getByRole('article', { name: /waiting show/i })).getByText(/refund of ₹5,000 on its way/i))
      .toBeInTheDocument()
  })
})

describe('bookings as tickets', () => {
  beforeEach(() => logInAs('user'))

  it('shows each booking as a ticket of its own category, with its seats', async () => {
    const event = makeMyBooking().event
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(page([
      makeMyBooking({ id: 'm1', seat_labels: ['C5', 'C6'] }),
      makeMyBooking({ id: 't1', seat_labels: ['3', '4'],
        event: { ...event, name: '12951 Mumbai Rajdhani', category: 'train', venue: 'New Delhi (NDLS)' } }),
      makeMyBooking({ id: 'f1', tickets: 1, seat_labels: ['14A'],
        event: { ...event, name: '6E 2134 Delhi to Mumbai', category: 'flight', venue: 'Delhi (DEL)' } }),
    ])))))
    renderAt('/bookings', routes)

    const movie = await screen.findByRole('article', { name: /movie ticket.*coldplay live/i })
    expect(within(movie).getByText('C5, C6')).toBeInTheDocument()

    const train = screen.getByRole('article', { name: /train ticket.*rajdhani/i })
    expect(within(train).getByText('Berths')).toBeInTheDocument()
    expect(within(train).getByText('3, 4')).toBeInTheDocument()

    const flight = screen.getByRole('article', { name: /boarding pass.*6e 2134/i })
    expect(within(flight).getByText('14A')).toBeInTheDocument()
    expect(within(flight).getByText(/booking ref/i)).toBeInTheDocument()
  })
})
