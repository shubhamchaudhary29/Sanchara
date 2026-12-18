import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { logInAs, renderAt } from '../test/utils'
import { makeEvent, page } from '../test/fixtures'
import type { Event } from '../api/types'
import AdminPage from './AdminPage'

type Call = { method: string; path: string; body: unknown }

/** A tiny fake backend: GET returns `events`; writes are recorded and answered by `onWrite`. */
function fakeBackend(events: Event[], onWrite: (call: Call) => { status: number; body: unknown }) {
  const calls: Call[] = []
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input))
    const method = init?.method ?? 'GET'
    if (method === 'GET') return new Response(JSON.stringify(page(events)))
    const call = { method, path: url.pathname, body: init?.body ? JSON.parse(String(init.body)) : null }
    calls.push(call)
    const { status, body } = onWrite(call)
    return new Response(status === 204 ? null : JSON.stringify(body), { status })
  }))
  return calls
}

const routes = <Route path="/admin" element={<AdminPage />} />
const future = '2027-03-01T19:30'

async function fillForm(user: ReturnType<typeof userEvent.setup>, values: Record<string, string>) {
  for (const [label, value] of Object.entries(values)) {
    const field = screen.getByLabelText(new RegExp(`^${label}`, 'i'))
    if (field.tagName === 'SELECT') await user.selectOptions(field, value)
    else {
      await user.clear(field)
      await user.type(field, value)
    }
  }
}

describe('AdminPage', () => {
  beforeEach(() => logInAs('admin'))

  it('creates an event from the form', async () => {
    const calls = fakeBackend([], () => ({ status: 201, body: makeEvent({ name: 'Sunburn' }) }))
    const user = userEvent.setup()
    renderAt('/admin', routes)

    await user.click(await screen.findByRole('button', { name: /new event/i }))
    await fillForm(user, {
      Code: 'SB-GOA-27', Name: 'Sunburn', Venue: 'Vagator, Goa', Category: 'movie',
      Starts: future, 'Ticket price': '3499', Seats: '800',
    })
    await user.click(screen.getByRole('button', { name: /create event/i }))

    await waitFor(() => expect(calls).toHaveLength(1))
    expect(calls[0].method).toBe('POST')
    expect(calls[0].path).toBe('/api/events')
    expect(calls[0].body).toMatchObject({
      code: 'SB-GOA-27', name: 'Sunburn', venue: 'Vagator, Goa', category: 'movie',
      ticket_price: '3499', seats_available: 800,
    })
    expect(new Date((calls[0].body as { starts_at: string }).starts_at).getTime()).toBe(
      new Date(future).getTime(),
    )
  })

  it('shows route fields only for trains, buses and flights', async () => {
    fakeBackend([], () => ({ status: 201, body: {} }))
    const user = userEvent.setup()
    renderAt('/admin', routes)

    await user.click(await screen.findByRole('button', { name: /new event/i }))
    expect(screen.queryByLabelText(/^from/i)).not.toBeInTheDocument()

    await user.selectOptions(screen.getByLabelText(/^category/i), 'flight')

    expect(screen.getByLabelText(/^from/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/^to/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/^arrives/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/^operator/i)).toBeInTheDocument()
  })

  it('creates a train with its route', async () => {
    const calls = fakeBackend([], () => ({ status: 201, body: makeEvent() }))
    const user = userEvent.setup()
    renderAt('/admin', routes)

    await user.click(await screen.findByRole('button', { name: /new event/i }))
    await fillForm(user, {
      Code: 'TRN-12951', Name: 'Mumbai Rajdhani', Venue: 'New Delhi (NDLS)', Category: 'train',
      Starts: future, From: 'New Delhi', To: 'Mumbai Central', Arrives: '2027-03-02T08:30',
      Operator: 'Indian Railways', 'Ticket price': '3200', Seats: '400',
    })
    await user.click(screen.getByRole('button', { name: /create event/i }))

    await waitFor(() => expect(calls).toHaveLength(1))
    expect(calls[0].body).toMatchObject({
      category: 'train', origin: 'New Delhi', destination: 'Mumbai Central', operator: 'Indian Railways',
    })
    expect(new Date((calls[0].body as { arrives_at: string }).arrives_at).getTime()).toBe(
      new Date('2027-03-02T08:30').getTime(),
    )
  })

  it('needs an arrival after departure for a route', async () => {
    const calls = fakeBackend([], () => ({ status: 201, body: {} }))
    const user = userEvent.setup()
    renderAt('/admin', routes)

    await user.click(await screen.findByRole('button', { name: /new event/i }))
    await fillForm(user, {
      Code: 'BUS-1', Name: 'Volvo', Venue: 'ISBT', Category: 'bus', Starts: future,
      From: 'Delhi', To: 'Jaipur', Arrives: '2027-03-01T10:00', 'Ticket price': '899', Seats: '40',
    })
    await user.click(screen.getByRole('button', { name: /create event/i }))

    expect(await screen.findByText(/must be after departure/i)).toBeInTheDocument()
    expect(calls).toHaveLength(0)
  })

  it('checks the form before calling the server', async () => {
    const calls = fakeBackend([], () => ({ status: 201, body: {} }))
    const user = userEvent.setup()
    renderAt('/admin', routes)

    await user.click(await screen.findByRole('button', { name: /new event/i }))
    await fillForm(user, { Code: 'X-1', Starts: '2020-01-01T10:00', 'Ticket price': '-5', Seats: '10' })
    await user.click(screen.getByRole('button', { name: /create event/i }))

    expect(await screen.findByText(/name is required/i)).toBeInTheDocument()
    expect(screen.getByText(/must be in the future/i)).toBeInTheDocument()
    expect(screen.getByText(/can't be negative/i)).toBeInTheDocument()
    expect(calls).toHaveLength(0)
  })

  it('shows a duplicate code error on the code field', async () => {
    fakeBackend([], () => ({
      status: 409,
      body: { error: { code: 'EVENT_CODE_TAKEN', message: 'An event with this code already exists.' } },
    }))
    const user = userEvent.setup()
    renderAt('/admin', routes)

    await user.click(await screen.findByRole('button', { name: /new event/i }))
    await fillForm(user, {
      Code: 'DUP', Name: 'Show', Venue: 'Hall', Category: 'movie',
      Starts: future, 'Ticket price': '100', Seats: '10',
    })
    await user.click(screen.getByRole('button', { name: /create event/i }))

    expect(await screen.findByText(/already exists/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/^code/i)).toHaveAttribute('aria-invalid', 'true')
  })

  it('edits an event without sending seats', async () => {
    const event = makeEvent({ id: 'e1', name: 'Old name' })
    const calls = fakeBackend([event], () => ({ status: 200, body: { ...event, name: 'New name' } }))
    const user = userEvent.setup()
    renderAt('/admin', routes)

    const row = await screen.findByRole('row', { name: /old name/i })
    await user.click(within(row).getByRole('button', { name: /edit/i }))
    expect(screen.getByLabelText(/^name/i)).toHaveValue('Old name')
    expect(screen.queryByLabelText(/^seats/i)).not.toBeInTheDocument()
    await fillForm(user, { Name: 'New name' })
    await user.click(screen.getByRole('button', { name: /save changes/i }))

    await waitFor(() => expect(calls).toHaveLength(1))
    expect(calls[0]).toMatchObject({ method: 'PUT', path: '/api/events/e1' })
    expect(calls[0].body).toMatchObject({ name: 'New name' })
    expect(calls[0].body).not.toHaveProperty('seats_available')
  })

  it('confirms before deleting and shows why a delete was refused', async () => {
    const calls = fakeBackend([makeEvent({ id: 'e1', name: 'Booked show' })], () => ({
      status: 409,
      body: { error: { code: 'EVENT_HAS_BOOKINGS', message: 'This event still has confirmed bookings.' } },
    }))
    const user = userEvent.setup()
    renderAt('/admin', routes)

    const row = await screen.findByRole('row', { name: /booked show/i })
    await user.click(within(row).getByRole('button', { name: /^delete/i }))
    expect(calls).toHaveLength(0)
    await user.click(within(row).getByRole('button', { name: /yes, delete/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/still has confirmed bookings/i)
    expect(calls[0]).toMatchObject({ method: 'DELETE', path: '/api/events/e1' })
  })

  it('adds seats to an event', async () => {
    const event = makeEvent({ id: 'e1', name: 'Popular show', seats_available: 3 })
    const calls = fakeBackend([event], () => ({ status: 200, body: { ...event, seats_available: 53 } }))
    const user = userEvent.setup()
    renderAt('/admin', routes)

    const row = await screen.findByRole('row', { name: /popular show/i })
    await user.type(within(row).getByLabelText(/seats to add/i), '50')
    await user.click(within(row).getByRole('button', { name: /add seats/i }))

    await waitFor(() => expect(calls).toHaveLength(1))
    expect(calls[0]).toMatchObject({ method: 'POST', path: '/api/events/e1/add-seats', body: { seats: 50 } })
  })
})
