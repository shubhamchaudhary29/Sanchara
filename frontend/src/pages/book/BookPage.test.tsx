import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { openCheckout } from '../../lib/razorpay'
import { bookedHeadline } from './BookedDialog'
import { makeEvent, page } from '../../test/fixtures'
import { renderApp } from '../../test/renderApp'
import { logInAs } from '../../test/utils'

vi.mock('../../lib/razorpay', () => ({ openCheckout: vi.fn() }))

const show = makeEvent({ id: 'show-1', name: 'Interstellar', venue: 'PVR Saket', ticket_price: '300.00', seats_available: 5 })

/** One row of six seats, aisle after the third. */
function seatMap(taken: string[] = []) {
  return {
    scheme: 'movie',
    rows: 1,
    columns: 6,
    aisles_after: [3],
    picks: 'customer',
    seats: ['A1', 'A2', 'A3', 'A4', 'A5', 'A6'].map((label, col) => ({ label, row: 0, col, taken: taken.includes(label) })),
  }
}

type Reply = { status: number; body: unknown }
type Handler = (url: string, init?: RequestInit) => Reply | undefined

/** The show list and seat map, plus whatever `extra` answers first. */
function serve(seatMaps: unknown[], extra: Handler = () => undefined) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    const reply =
      extra(url, init) ??
      (url.includes('/api/events/search')
        ? { status: 200, body: page([show]) }
        : url.endsWith('/seats')
          ? { status: 200, body: seatMaps.length > 1 ? seatMaps.shift() : seatMaps[0] }
          : { status: 404, body: {} })
    return new Response(JSON.stringify(reply.body), { status: reply.status, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

const seat = (label: string) => screen.getByRole('button', { name: new RegExp(`^seat ${label}\\b`, 'i') })

async function chooseHowMany(n: number) {
  const user = userEvent.setup()
  renderApp('/movies/Interstellar/book/show-1')
  const howMany = await screen.findByRole('group', { name: /how many seats/i })
  await user.click(within(howMany).getByRole('button', { name: String(n) }))
  await screen.findByText(/screen this way/i)
  return user
}

beforeEach(() => {
  logInAs('user')
  vi.mocked(openCheckout).mockReset()
})

describe('booking a movie', () => {
  it('asks how many seats, then lets you pick that many on the map', async () => {
    serve([seatMap()])
    const user = await chooseHowMany(2)

    const go = screen.getByRole('button', { name: /continue/i })
    expect(go).toBeDisabled()

    await user.click(seat('A1'))
    await user.click(seat('A2'))
    expect(seat('A1')).toHaveAttribute('aria-pressed', 'true')
    expect(go).toBeEnabled()

    await user.click(seat('A5')) // a third seat swaps out the first
    expect(seat('A1')).toHaveAttribute('aria-pressed', 'false')
    expect(seat('A5')).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText(/A2, A5/)).toBeInTheDocument()
  })

  it("won't select a taken seat, and a 409 marks the seat taken and refreshes the map", async () => {
    serve([seatMap(['A2']), seatMap(['A2', 'A4'])], (url, init) =>
      url.endsWith('/book') && init?.method === 'POST'
        ? {
            status: 409,
            body: { error: { code: 'SEAT_TAKEN', message: 'Seat taken', details: { taken: ['A4'] }, request_id: 'r' } },
          }
        : undefined,
    )
    const user = await chooseHowMany(2)

    expect(seat('A2')).toBeDisabled()
    expect(seat('A2')).toHaveAccessibleName(/taken/i)

    await user.click(seat('A3'))
    await user.click(seat('A4'))
    await user.click(screen.getByRole('button', { name: /continue/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/A4.*just taken/i)
    await waitFor(() => expect(seat('A4')).toBeDisabled())
    expect(seat('A3')).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: /continue/i })).toBeDisabled()
  })

  it('holds the seats, shows the review with the total and hold time, then pays', async () => {
    const held = {
      id: 'b1', event_id: 'show-1', tickets: 2, status: 'pending_payment', total_price: '600.00', unit_price: '300.00',
      seat_labels: ['A3', 'A4'], expires_at: '2027-01-28T12:10:00Z',
      payment: { order_id: 'order_1', key_id: 'rzp_test_fake', amount_paise: 60000, currency: 'INR' },
    }
    const fetch = serve([seatMap()], (url, init) => {
      if (url.endsWith('/book') && init?.method === 'POST') return { status: 201, body: held }
      if (url.endsWith('/payment/verify')) return { status: 200, body: { ...held, status: 'confirmed', payment: null } }
      return undefined
    })
    vi.mocked(openCheckout).mockResolvedValue({
      razorpay_payment_id: 'pay_1', razorpay_order_id: 'order_1', razorpay_signature: 'sig',
    })
    const user = await chooseHowMany(2)

    await user.click(seat('A3'))
    await user.click(seat('A4'))
    await user.click(screen.getByRole('button', { name: /continue/i }))

    const review = await screen.findByRole('region', { name: /review/i })
    expect(within(review).getByText('A3, A4')).toBeInTheDocument()
    expect(within(review).getByText('₹600')).toBeInTheDocument()
    expect(within(review).getByText(/seats held till 5:40 pm/i)).toBeInTheDocument()
    const bookCall = fetch.mock.calls.find(([u]) => String(u).endsWith('/book'))!
    expect(JSON.parse(String(bookCall[1]!.body))).toEqual({ seats: ['A3', 'A4'] })

    await user.click(within(review).getByRole('button', { name: /pay ₹600/i }))

    expect(await screen.findByText(/you're going/i)).toBeInTheDocument()
    expect(openCheckout).toHaveBeenCalledTimes(1)

    // You land on the ticket itself, with the seats on it.
    const ticket = screen.getByRole('article', { name: /movie ticket/i })
    expect(within(ticket).getByText('Interstellar')).toBeInTheDocument()
    expect(within(ticket).getByText('A3, A4')).toBeInTheDocument()
    expect(within(ticket).getByText('Confirmed')).toBeInTheDocument()
    expect(within(ticket).getByText('₹600')).toBeInTheDocument()
  })
})

describe('ported from the old booking dialog', () => {
  const held = {
    id: 'b1', event_id: 'show-1', tickets: 1, status: 'pending_payment', total_price: '300.00', unit_price: '300.00',
    seat_labels: ['A1'], expires_at: '2027-01-28T12:10:00Z',
    payment: { order_id: 'order_1', key_id: 'rzp_test_fake', amount_paise: 30000, currency: 'INR' },
  }
  const paid = { razorpay_payment_id: 'pay_1', razorpay_order_id: 'order_1', razorpay_signature: 'sig' }
  const isBook = (url: string, init?: RequestInit) => url.endsWith('/book') && init?.method === 'POST'

  async function holdA1() {
    const user = await chooseHowMany(1)
    await user.click(seat('A1'))
    await user.click(screen.getByRole('button', { name: /continue/i }))
    return user
  }

  it('never offers more seats than are left', async () => {
    serve([seatMap()])
    renderApp('/movies/Interstellar/book/show-1')

    const howMany = await screen.findByRole('group', { name: /how many seats/i })
    expect(within(howMany).getAllByRole('button').map((b) => b.textContent)).toEqual(['1', '2', '3', '4', '5'])
  })

  it('reuses the same Idempotency-Key when retrying after a failure', async () => {
    let calls = 0
    const fetch = serve([seatMap()], (url, init) => {
      if (!isBook(url, init)) return undefined
      calls += 1
      return calls === 1
        ? { status: 503, body: { error: { code: 'UNAVAILABLE', message: 'Try again', details: null, request_id: 'r' } } }
        : { status: 201, body: held }
    })
    const user = await holdA1()
    await screen.findAllByText(/try again/i)
    await user.click(screen.getByRole('button', { name: /^continue$/i }))

    await screen.findByRole('region', { name: /review/i })
    const keys = fetch.mock.calls
      .filter(([u, init]) => isBook(String(u), init))
      .map(([, init]) => new Headers(init!.headers).get('Idempotency-Key'))
    expect(keys).toHaveLength(2)
    expect(keys[0]).toBe(keys[1])
  })

  it('keeps the seats held and lets you pay again if checkout is closed', async () => {
    serve([seatMap()], (url, init) => {
      if (isBook(url, init)) return { status: 201, body: held }
      if (url.endsWith('/payment/verify')) return { status: 200, body: { ...held, status: 'confirmed', payment: null } }
      return undefined
    })
    vi.mocked(openCheckout).mockRejectedValueOnce(new Error('closed')).mockResolvedValueOnce(paid)
    const user = await holdA1()

    const review = await screen.findByRole('region', { name: /review/i })
    await user.click(within(review).getByRole('button', { name: /pay ₹300/i }))
    expect(await screen.findByText(/payment not finished/i)).toBeInTheDocument()

    await user.click(within(review).getByRole('button', { name: /pay ₹300/i }))
    expect(await screen.findByText(/you're going/i)).toBeInTheDocument()
  })

  it('picks up an unpaid booking for this show instead of making another', async () => {
    serve([seatMap()], (url, init) => {
      if (isBook(url, init)) {
        return {
          status: 409,
          body: { error: { code: 'PAYMENT_PENDING', message: 'Pay first', details: { booking_id: 'b1' }, request_id: 'r' } },
        }
      }
      if (url.includes('/api/bookings/me')) return { status: 200, body: page([{ ...held, can_cancel: true, refund: null, event: show }]) }
      return undefined
    })
    await holdA1()

    const review = await screen.findByRole('region', { name: /review/i })
    expect(within(review).getByText('A1')).toBeInTheDocument()
  })
})

describe('review fixes (TB-66)', () => {
  it('waits for the seat layout before asking how many', async () => {
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) =>
      String(input).endsWith('/seats')
        ? new Promise<Response>(() => {}) // the layout never arrives
        : Promise.resolve(new Response(JSON.stringify(page([show])), { status: 200 })),
    ))
    renderApp('/movies/Interstellar/book/show-1')

    const howMany = await screen.findByRole('group', { name: /how many seats/i })
    for (const button of within(howMany).getAllByRole('button')) expect(button).toBeDisabled()
  })

  it('says sold out instead of opening the booking flow', async () => {
    serve([seatMap()], (url) =>
      url.includes('/api/events/search')
        ? { status: 200, body: page([{ ...show, seats_available: 0, can_book: false }]) }
        : undefined,
    )
    renderApp('/movies/Interstellar/book/show-1')

    expect(await screen.findByRole('heading', { name: /sold out/i })).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: /how many seats/i })).not.toBeInTheDocument()
  })

  it('marks the chosen count in words and moves focus to each step', async () => {
    serve([seatMap()])
    const user = await chooseHowMany(2)

    expect(document.activeElement).toHaveTextContent(/pick 2 seats/i)

    await user.click(screen.getByRole('button', { name: /2 seats · change/i }))
    const howMany = screen.getByRole('group', { name: /how many seats/i })
    expect(within(howMany).getByRole('button', { name: '2' })).toHaveAttribute('aria-pressed', 'true')
    expect(within(howMany).getByRole('button', { name: '1' })).toHaveAttribute('aria-pressed', 'false')
  })
})

describe('booked pop-up (TB-77)', () => {
  const confirmed = {
    id: 'b7', event_id: 'show-1', tickets: 1, status: 'confirmed', total_price: '300.00', unit_price: '300.00',
    seat_labels: ['A1'], expires_at: null, payment: null,
  }

  async function bookA1(reply: { status: number; body: unknown }) {
    serve([seatMap()], (url, init) => (url.endsWith('/book') && init?.method === 'POST' ? reply : undefined))
    const user = await chooseHowMany(1)
    await user.click(seat('A1'))
    await user.click(screen.getByRole('button', { name: /continue/i }))
    return user
  }

  it("celebrates a confirmed booking in the category's words", async () => {
    await bookA1({ status: 201, body: confirmed })

    const dialog = await screen.findByRole('dialog', { name: /yay! your show is booked/i })
    expect(within(dialog).getByText('Interstellar')).toBeInTheDocument()
    expect(within(dialog).getByText(/A1/)).toBeInTheDocument()
    expect(within(dialog).getByText('₹300')).toBeInTheDocument()
    expect(within(dialog).getByText(/on its way to your inbox/i)).toBeInTheDocument()
    expect(within(dialog).getByRole('link', { name: /my bookings/i })).toHaveAttribute('href', '/bookings')
  })

  it('focuses View ticket, which closes it to show the ticket; Esc closes it too', async () => {
    const user = await bookA1({ status: 201, body: confirmed })

    const view = await screen.findByRole('button', { name: /view ticket/i })
    expect(view).toHaveFocus()
    await user.click(view)
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('article', { name: /movie ticket/i })).toBeInTheDocument()
  })

  it('Esc closes the pop-up', async () => {
    const user = await bookA1({ status: 201, body: confirmed })

    await screen.findByRole('dialog', { name: /booked/i })
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('waits for payment before celebrating', async () => {
    const held = {
      ...confirmed, status: 'pending_payment', expires_at: '2027-01-28T12:10:00Z',
      payment: { order_id: 'order_7', key_id: 'rzp_test_fake', amount_paise: 30000, currency: 'INR' },
    }
    serve([seatMap()], (url, init) => {
      if (url.endsWith('/book') && init?.method === 'POST') return { status: 201, body: held }
      if (url.endsWith('/payment/verify')) return { status: 200, body: confirmed }
      return undefined
    })
    vi.mocked(openCheckout).mockResolvedValue({ razorpay_payment_id: 'p', razorpay_order_id: 'order_7', razorpay_signature: 's' })
    const user = await chooseHowMany(1)
    await user.click(seat('A1'))
    await user.click(screen.getByRole('button', { name: /continue/i }))

    const review = await screen.findByRole('region', { name: /review/i })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    await user.click(within(review).getByRole('button', { name: /pay ₹300/i }))

    expect(await screen.findByRole('dialog', { name: /yay! your show is booked/i })).toBeInTheDocument()
  })
})

describe('booked headline', () => {
  it.each([
    ['movie', 'Yay! Your show is booked'],
    ['train', 'Yay! Your train is booked'],
    ['bus', 'Yay! Your bus is booked'],
    ['flight', 'Yay! Your flight is booked'],
  ] as const)('%s → %s', (category, headline) => {
    expect(bookedHeadline(category)).toBe(headline)
  })
})
