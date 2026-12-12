import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { logInAs, renderAt } from '../test/utils'
import { makeEvent, makeMyBooking, page } from '../test/fixtures'
import { openCheckout } from '../lib/razorpay'
import BookButton from './BookButton'

vi.mock('../lib/razorpay', () => ({ openCheckout: vi.fn() }))

const payment = { order_id: 'order_1', key_id: 'rzp_test_fake', amount_paise: 99900, currency: 'INR' }
const pending = {
  id: 'b1', tickets: 2, status: 'pending_payment', total_price: '999.00',
  expires_at: '2027-01-28T12:10:00Z', payment,
}
const paid = { razorpay_payment_id: 'pay_1', razorpay_order_id: 'order_1', razorpay_signature: 'sig' }

type Handler = (url: string, init?: RequestInit) => { status: number; body: unknown }

function serve(handler: Handler) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const { status, body } = handler(String(input), init)
    return new Response(JSON.stringify(body), { status })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

async function bookTwo(name = 'Rajdhani') {
  const user = userEvent.setup()
  renderAt('/', <Route path="/" element={<BookButton event={makeEvent({ name, ticket_price: '499.50' })} />} />)
  await user.click(screen.getByRole('button', { name: /^book$/i }))
  await user.click(screen.getByRole('button', { name: /add a ticket/i }))
  await user.click(screen.getByRole('button', { name: /confirm booking/i }))
  return user
}

describe('BookButton with payments', () => {
  beforeEach(() => {
    logInAs('user')
    vi.mocked(openCheckout).mockReset()
  })

  it('opens Razorpay Checkout with the order and amount from the server', async () => {
    serve(() => ({ status: 201, body: pending }))
    vi.mocked(openCheckout).mockReturnValue(new Promise(() => {}))

    await bookTwo('Rajdhani')

    await waitFor(() => expect(openCheckout).toHaveBeenCalledTimes(1))
    expect(vi.mocked(openCheckout).mock.calls[0][0]).toMatchObject({
      key: 'rzp_test_fake', order_id: 'order_1', amount: 99900, currency: 'INR', description: 'Rajdhani',
    })
  })

  it('verifies a successful payment and shows the confirmed booking', async () => {
    const fetch = serve((url) =>
      url.endsWith('/payment/verify')
        ? { status: 200, body: { ...pending, status: 'confirmed', payment: null } }
        : { status: 201, body: pending },
    )
    vi.mocked(openCheckout).mockResolvedValue(paid)

    await bookTwo()

    expect(await screen.findByText(/you're going/i)).toBeInTheDocument()
    const verify = fetch.mock.calls.find(([url]) => String(url).endsWith('/api/bookings/b1/payment/verify'))!
    expect(JSON.parse(String(verify[1]!.body))).toEqual({
      razorpay_payment_id: 'pay_1', razorpay_signature: 'sig',
    })
  })

  it('keeps the seats on hold and offers to try again if checkout is closed', async () => {
    serve(() => ({ status: 201, body: pending }))
    vi.mocked(openCheckout).mockRejectedValueOnce(new Error('closed')).mockReturnValue(new Promise(() => {}))
    const user = await bookTwo()

    expect(await screen.findByText(/payment not finished/i)).toBeInTheDocument()
    expect(screen.getByText(/held until 5:40 pm/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /pay now/i }))

    expect(openCheckout).toHaveBeenCalledTimes(2)
  })

  it('resumes an unpaid booking instead of making another', async () => {
    serve((url) =>
      url.includes('/book')
        ? { status: 409, body: { error: { code: 'PAYMENT_PENDING', message: 'You already have an unpaid booking.', details: { booking_id: 'b9' } } } }
        : { status: 200, body: page([makeMyBooking({ id: 'b9', status: 'pending_payment', payment: { ...payment, order_id: 'order_9' } })]) },
    )
    vi.mocked(openCheckout).mockReturnValue(new Promise(() => {}))

    await bookTwo()

    await waitFor(() => expect(openCheckout).toHaveBeenCalledTimes(1))
    expect(vi.mocked(openCheckout).mock.calls[0][0]).toMatchObject({ order_id: 'order_9' })
  })

  it('explains a payment that came too late', async () => {
    serve((url) =>
      url.endsWith('/payment/verify')
        ? { status: 409, body: { error: { code: 'HOLD_EXPIRED', message: 'Your seats were released before the payment arrived, so the payment will be refunded in full.' } } }
        : { status: 201, body: pending },
    )
    vi.mocked(openCheckout).mockResolvedValue(paid)

    await bookTwo()

    expect(await screen.findByText(/refunded in full/i)).toBeInTheDocument()
  })
})
