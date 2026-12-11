import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { logInAs, renderAt } from '../test/utils'
import { makeEvent } from '../test/fixtures'
import type { Event } from '../api/types'
import BookButton from './BookButton'

function renderButton(event: Event) {
  return renderAt('/', <Route path="/" element={<BookButton event={event} />} />)
}

type Reply = { status: number; body: unknown } | 'network-error'

function serve(...replies: Reply[]) {
  const fn = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) => {
    const reply = replies.shift() ?? { status: 500, body: {} }
    if (reply === 'network-error') throw new TypeError('Failed to fetch')
    return new Response(JSON.stringify(reply.body), { status: reply.status })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

const keyOf = (call: unknown[]) => new Headers((call[1] as RequestInit).headers).get('Idempotency-Key')

describe('BookButton', () => {
  beforeEach(() => logInAs('user'))

  it('is disabled and says "Sold out" when no seats are left', () => {
    renderButton(makeEvent({ seats_available: 0, can_book: false }))

    expect(screen.getByRole('button', { name: /sold out/i })).toBeDisabled()
  })

  it('is disabled and says "Started" once the event has begun', () => {
    renderButton(makeEvent({ seats_available: 40, can_book: false }))

    expect(screen.getByRole('button', { name: /started/i })).toBeDisabled()
  })

  it('books the chosen number of tickets and shows the live total', async () => {
    const fetch = serve({ status: 201, body: { id: 'b1', tickets: 3, total_price: '7500.00' } })
    const user = userEvent.setup()
    renderButton(makeEvent({ name: 'Coldplay Live', ticket_price: '2500.00', seats_available: 50 }))

    await user.click(screen.getByRole('button', { name: /^book$/i }))
    await user.click(screen.getByRole('button', { name: /add a ticket/i }))
    await user.click(screen.getByRole('button', { name: /add a ticket/i }))
    expect(screen.getByText('₹7,500')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /confirm booking/i }))

    expect(await screen.findByText(/you're going/i)).toBeInTheDocument()
    const [url, init] = fetch.mock.calls[0]
    expect(String(url)).toMatch(/\/api\/events\/.+\/book$/)
    expect((init as RequestInit).body).toBe(JSON.stringify({ tickets: 3 }))
    expect(keyOf(fetch.mock.calls[0])).toBeTruthy()
  })

  it('reuses the same Idempotency-Key when retrying after a failure', async () => {
    const fetch = serve('network-error', { status: 201, body: { id: 'b1', tickets: 1 } })
    const user = userEvent.setup()
    renderButton(makeEvent({ seats_available: 5 }))

    await user.click(screen.getByRole('button', { name: /^book$/i }))
    await user.click(screen.getByRole('button', { name: /confirm booking/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/can't reach the server/i)
    await user.click(screen.getByRole('button', { name: /confirm booking/i }))

    expect(await screen.findByText(/you're going/i)).toBeInTheDocument()
    expect(keyOf(fetch.mock.calls[1])).toBe(keyOf(fetch.mock.calls[0]))
  })

  it('explains when the seats ran out in the meantime', async () => {
    serve({
      status: 409,
      body: { error: { code: 'NOT_ENOUGH_SEATS', message: 'Only 1 seats are left for this event.' } },
    })
    const user = userEvent.setup()
    renderButton(makeEvent({ seats_available: 5 }))

    await user.click(screen.getByRole('button', { name: /^book$/i }))
    await user.click(screen.getByRole('button', { name: /add a ticket/i }))
    await user.click(screen.getByRole('button', { name: /confirm booking/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/only 1 seats are left/i)
  })

  it('never offers more tickets than are left (and at most 10)', async () => {
    const user = userEvent.setup()
    renderButton(makeEvent({ seats_available: 2 }))

    await user.click(screen.getByRole('button', { name: /^book$/i }))
    const add = screen.getByRole('button', { name: /add a ticket/i })
    await user.click(add)

    expect(add).toBeDisabled()
    expect(screen.getByLabelText(/tickets/i)).toHaveTextContent('2')
  })
})
