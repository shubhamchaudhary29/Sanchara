import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import { api } from '../api'
import { mockFetch, renderAt } from '../test/utils'
import ErrorDialog from './ErrorDialog'

function setup(route = '/somewhere') {
  return renderAt(
    route,
    <>
      <Route path="/" element={<p>Home page</p>} />
      <Route path="/somewhere" element={<><p>A page</p><ErrorDialog /></>} />
    </>,
  )
}

const fail = (status: number, code: string, message: string) => ({
  status,
  body: { error: { code, message, details: null, request_id: 'req-123' } },
})

async function call(options = {}) {
  await act(async () => {
    await api.request('/api/anything', options).catch(() => {})
  })
}

describe('ErrorDialog', () => {
  beforeEach(() => localStorage.clear())

  it('shows a big 403 Forbidden pop-up when the server refuses access', async () => {
    setup()
    mockFetch(fail(403, 'FORBIDDEN', 'Only admins can do this.'))

    await call()

    const dialog = await screen.findByRole('alertdialog')
    expect(dialog).toHaveTextContent('403')
    expect(dialog).toHaveTextContent(/forbidden/i)
    expect(dialog).toHaveTextContent('Only admins can do this.')
    expect(dialog).toHaveTextContent('req-123')
  })

  it('takes you home from a 403', async () => {
    setup()
    mockFetch(fail(403, 'VENDOR_NOT_VERIFIED', 'Only verified vendors can do this.'))
    await call()

    await userEvent.setup().click(await screen.findByRole('button', { name: /go home/i }))

    expect(screen.getByText('Home page')).toBeInTheDocument()
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
  })

  it('explains a server error and closes with Esc', async () => {
    setup()
    mockFetch(fail(500, 'INTERNAL_ERROR', 'Something went wrong.'))
    await call()

    const dialog = await screen.findByRole('alertdialog')
    expect(dialog).toHaveTextContent('500')
    expect(dialog).toHaveTextContent(/something went wrong/i)
    await userEvent.setup().keyboard('{Escape}')

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
  })

  it('says when you are offline', async () => {
    setup()
    mockFetch()
    globalThis.fetch = (() => Promise.reject(new TypeError('offline'))) as typeof fetch

    await call()

    expect(await screen.findByRole('alertdialog')).toHaveTextContent(/offline/i)
  })

  it.each([
    [409, 'SEAT_TAKEN', 'Sorry, someone just took C6.'],
    [422, 'VALIDATION_ERROR', 'Ticket count is invalid.'],
    [404, 'NOT_FOUND', 'Event not found.'],
  ])('leaves a %s to the page that asked', async (status, code, message) => {
    setup()
    mockFetch(fail(status, code, message))

    await call()

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
  })

  it('stays quiet when the page handles the error itself', async () => {
    setup()
    mockFetch(fail(403, 'FORBIDDEN', 'No.'))

    await call({ quiet: true })

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
  })

  it('makes the page behind it inert while open, and gives it back on close', async () => {
    setup()
    mockFetch(fail(500, 'INTERNAL', 'Boom'))

    await call()

    await screen.findByRole('alertdialog')
    expect(screen.getByText('A page').closest('[inert]')).not.toBeNull()
    expect(screen.getByRole('alertdialog').closest('[inert]')).toBeNull()

    await userEvent.setup().keyboard('{Escape}')
    expect(screen.getByText('A page').closest('[inert]')).toBeNull()
  })
})
