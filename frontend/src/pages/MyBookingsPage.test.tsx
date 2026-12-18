import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { MyBooking } from '../api/types'
import { openCheckout } from '../lib/razorpay'
import { makeMyBooking, page } from '../test/fixtures'
import { logInAs, renderAt } from '../test/utils'
import MyBookingsPage from './MyBookingsPage'

vi.mock('../lib/razorpay', () => ({ openCheckout: vi.fn() }))

const routes = <Route path="/bookings" element={<MyBookingsPage />} />
const event = makeMyBooking().event

type Handler = (url: URL, init?: RequestInit) => unknown

/** Upcoming and past lists by the `when` query, plus anything `extra` answers. */
function serve(upcoming: MyBooking[], past: MyBooking[] = [], extra: Handler = () => undefined) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), 'http://localhost')
    const body =
      extra(url, init) ?? page(url.searchParams.get('when') === 'past' ? past : upcoming)
    return new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

/** The row for a booking, found by its "View ticket" button. */
async function row(name: RegExp) {
  const open = await screen.findByRole('button', { name: new RegExp(`view ticket for ${name.source}`, 'i') })
  return open.closest('li') as HTMLElement
}

beforeEach(() => {
  logInAs('user')
  vi.mocked(openCheckout).mockReset()
})

describe('My bookings tabs', () => {
  it('splits upcoming from past and cancelled, with counts from the server', async () => {
    const fetch = serve(
      [makeMyBooking({ id: 'u1' })],
      [
        makeMyBooking({ id: 'p1', status: 'cancelled', can_cancel: false, event: { ...event, name: 'Old Show' } }),
        makeMyBooking({ id: 'p2', status: 'expired', can_cancel: false, event: { ...event, name: 'Missed Show' } }),
      ],
    )
    const user = userEvent.setup()
    renderAt('/bookings', routes)

    const upcomingTab = await screen.findByRole('tab', { name: /upcoming 1/i })
    expect(upcomingTab).toHaveAttribute('aria-selected', 'true')
    expect(await screen.findByRole('tab', { name: /past & cancelled 2/i })).toBeInTheDocument()
    expect(await row(/coldplay live/)).toBeInTheDocument()
    expect(screen.queryByText('Old Show')).not.toBeInTheDocument()

    await user.click(screen.getByRole('tab', { name: /past & cancelled/i }))

    expect(within(await row(/old show/)).getByText(/cancelled/i)).toBeInTheDocument()
    expect(within(await row(/missed show/)).getByText(/expired/i)).toBeInTheDocument()
    const asked = fetch.mock.calls.map(([u]) => new URL(String(u), 'http://localhost').searchParams.get('when'))
    expect(asked).toEqual(expect.arrayContaining(['upcoming', 'past']))
  })

  it('has a friendly empty state', async () => {
    serve([])
    renderAt('/bookings', routes)

    expect(await screen.findByText(/no upcoming bookings/i)).toBeInTheDocument()
  })
})

describe('booking rows', () => {
  it('shows date, name, seats, total, status and booking ref on one compact row', async () => {
    serve([makeMyBooking({ id: 'abcdef12-0000-0000-0000-000000000000', seat_labels: ['C5', 'C6'] })])
    renderAt('/bookings', routes)

    const r = await row(/coldplay live/)
    expect(within(r).getByText('₹5,000')).toBeInTheDocument()
    expect(within(r).getByText('Confirmed')).toBeInTheDocument()
    expect(within(r).getByText('C5, C6')).toBeInTheDocument()
    expect(within(r).getByText('ABCDEF12')).toBeInTheDocument()
    expect(within(r).getByText('28')).toBeInTheDocument() // the day in the date block
  })

  it('shortens a long seat list but keeps the full list for screen readers', async () => {
    const seats = ['A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A7', 'A8', 'A9', 'A10']
    serve([makeMyBooking({ seat_labels: seats, tickets: 10 })])
    renderAt('/bookings', routes)

    const r = await row(/coldplay live/)
    const list = within(r).getByLabelText(`Seats ${seats.join(', ')}`)
    expect(list).toHaveTextContent('A1, A2, A3, A4, A5, A6 +4 more')
  })

  it('opens the full ticket, where you can cancel after confirming', async () => {
    const booking = makeMyBooking({ id: 'b1', seat_labels: ['C5'] })
    let cancelled = false
    serve([booking], [], (url, init) => {
      if (url.pathname.endsWith('/api/bookings/b1/cancel') && init?.method === 'POST') {
        cancelled = true
        return { ...booking, status: 'cancelled' }
      }
      if (cancelled) return page(url.searchParams.get('when') === 'past' ? [{ ...booking, status: 'cancelled', can_cancel: false }] : [])
      return undefined
    })
    const user = userEvent.setup()
    renderAt('/bookings', routes)

    const r = await row(/coldplay live/)
    expect(within(r).queryByRole('button', { name: /cancel booking/i })).not.toBeInTheDocument()
    await user.click(within(r).getByRole('button', { name: /view ticket/i }))

    const ticket = within(r).getByRole('article', { name: /movie ticket: coldplay live/i })
    await user.click(within(ticket).getByRole('button', { name: /cancel booking/i }))
    expect(within(ticket).getByText(/seats go back on sale/i)).toBeInTheDocument()
    await user.click(within(ticket).getByRole('button', { name: /yes, cancel/i }))

    expect(await screen.findByRole('tab', { name: /past & cancelled 1/i })).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('button', { name: /view ticket for coldplay live/i })).not.toBeInTheDocument())
  })

  it('offers Pay now right on the row of an unpaid booking', async () => {
    const payment = { order_id: 'order_7', key_id: 'rzp_test_fake', amount_paise: 500000, currency: 'INR' }
    const fetch = serve(
      [makeMyBooking({ id: 'b7', status: 'pending_payment', can_cancel: false, payment, expires_at: '2027-01-28T12:10:00Z' })],
      [],
      (url) => (url.pathname.endsWith('/payment/verify') ? { ...makeMyBooking({ id: 'b7' }), status: 'confirmed' } : undefined),
    )
    vi.mocked(openCheckout).mockResolvedValue({
      razorpay_payment_id: 'pay_7', razorpay_order_id: 'order_7', razorpay_signature: 'sig',
    })
    const user = userEvent.setup()
    renderAt('/bookings', routes)

    const r = await row(/coldplay live/)
    expect(within(r).getByText(/awaiting payment/i)).toBeInTheDocument()
    expect(within(r).getByText(/pay by 5:40 pm/i)).toBeInTheDocument()
    await user.click(within(r).getByRole('button', { name: /pay now/i }))

    expect(vi.mocked(openCheckout).mock.calls[0][0]).toMatchObject({ order_id: 'order_7', amount: 500000 })
    await waitFor(() =>
      expect(fetch.mock.calls.some(([u]) => String(u).endsWith('/api/bookings/b7/payment/verify'))).toBe(true),
    )
  })

  it('says where each refund is', async () => {
    serve([], [
      makeMyBooking({ status: 'cancelled', can_cancel: false, refund: { status: 'processed', amount_paise: 500000 },
        event: { ...event, name: 'Refunded Show' } }),
      makeMyBooking({ status: 'cancelled', can_cancel: false, refund: { status: 'pending', amount_paise: 500000 },
        event: { ...event, name: 'Waiting Show' } }),
    ])
    const user = userEvent.setup()
    renderAt('/bookings', routes)

    await user.click(await screen.findByRole('tab', { name: /past & cancelled/i }))

    expect(within(await row(/refunded show/)).getByText(/₹5,000 refunded/i)).toBeInTheDocument()
    expect(within(await row(/waiting show/)).getByText(/refund of ₹5,000 on its way/i)).toBeInTheDocument()
  })

  it('opens each ticket in its own category, with berths for trains', async () => {
    serve([
      makeMyBooking({ id: 't1', seat_labels: ['3', '4'],
        event: { ...event, name: '12951 Mumbai Rajdhani', category: 'train', venue: 'New Delhi (NDLS)' } }),
    ])
    const user = userEvent.setup()
    renderAt('/bookings', routes)

    const r = await row(/12951 mumbai rajdhani/)
    expect(within(r).getByText(/berths/i)).toBeInTheDocument()
    await user.click(within(r).getByRole('button', { name: /view ticket/i }))

    expect(within(r).getByRole('article', { name: /train ticket: 12951 mumbai rajdhani/i })).toBeInTheDocument()
  })
})
