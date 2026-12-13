import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { page } from '../test/fixtures'
import { renderApp } from '../test/renderApp'
import { fakeToken } from '../test/utils'

type Reply = { status: number; body: unknown }

function serve(handler: (path: string, body: unknown) => Reply | undefined) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = new URL(String(input), 'http://localhost').pathname
    const reply = handler(path, init?.body ? JSON.parse(String(init.body)) : null) ?? { status: 200, body: page([]) }
    return new Response(JSON.stringify(reply.body), { status: reply.status, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

const error = (status: number, code: string, message: string, details: unknown = null): Reply => ({
  status,
  body: { error: { code, message, details, request_id: 'r' } },
})

describe('verify email page', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => vi.useRealTimers())

  it('logs you in with the right code and takes you home', async () => {
    const fetch = serve((path) =>
      path === '/api/auth/verify-email'
        ? { status: 200, body: { access_token: fakeToken({ sub: 'u1', role: 'user' }), token_type: 'bearer' } }
        : undefined,
    )
    const user = userEvent.setup()
    renderApp('/verify-email?email=asha%40example.com')

    expect(screen.getByText(/asha@example.com/)).toBeInTheDocument()
    const code = screen.getByLabelText(/6-digit code/i)
    expect(code).toHaveAttribute('autocomplete', 'one-time-code')
    expect(code).toHaveAttribute('inputmode', 'numeric')
    await user.type(code, '123456')
    // Opened directly (e.g. after a refresh), the page can't know the password: it asks.
    await user.type(screen.getByLabelText(/^password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: /verify/i }))

    expect(await screen.findByRole('heading', { name: /what would you like to book/i })).toBeInTheDocument()
    const call = fetch.mock.calls.find(([u]) => String(u).endsWith('/verify-email'))!
    expect(JSON.parse(String(call[1]!.body))).toEqual({
      email: 'asha@example.com',
      code: '123456',
      password: 'secret123',
    })
  })

  it('carries the password over from Register, so it is not asked twice', async () => {
    const fetch = serve((path) => {
      if (path === '/api/auth/register') return { status: 202, body: { status: 'check_inbox' } }
      if (path === '/api/auth/verify-email') {
        return { status: 200, body: { access_token: fakeToken({ sub: 'u1', role: 'user' }), token_type: 'bearer' } }
      }
      return undefined
    })
    const user = userEvent.setup()
    renderApp('/register')

    await user.type(await screen.findByLabelText(/name/i), 'Asha Verma')
    await user.type(screen.getByLabelText(/email/i), 'asha@example.com')
    await user.type(screen.getByLabelText(/password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: /create account/i }))
    await user.type(await screen.findByLabelText(/6-digit code/i), '123456')

    expect(screen.queryByLabelText(/^password/i)).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /verify/i }))

    await screen.findByRole('heading', { name: /what would you like to book/i })
    const call = fetch.mock.calls.find(([u]) => String(u).endsWith('/verify-email'))!
    expect(JSON.parse(String(call[1]!.body))).toMatchObject({ password: 'secret123' })
  })

  it('shows a wrong code inline, not as a pop-up', async () => {
    serve((path) =>
      path === '/api/auth/verify-email' ? error(400, 'INVALID_CODE', "That code isn't right.") : undefined,
    )
    const user = userEvent.setup()
    renderApp('/verify-email?email=asha%40example.com')

    await user.type(screen.getByLabelText(/6-digit code/i), '000000')
    await user.type(screen.getByLabelText(/^password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: /verify/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/isn't right/i)
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
  })

  it('counts down before you can resend, and respects retry_after', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const fetch = serve((path) =>
      path === '/api/auth/resend-code' ? error(429, 'TOO_SOON', 'Please wait.', { retry_after: 45 }) : undefined,
    )
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderApp('/verify-email?email=asha%40example.com')

    expect(screen.getByRole('button', { name: /resend code in 60s/i })).toBeDisabled()
    await act(async () => {
      vi.advanceTimersByTime(60_000)
    })
    const resend = screen.getByRole('button', { name: /^resend code$/i })
    expect(resend).toBeEnabled()

    await user.click(resend)

    expect(await screen.findByRole('button', { name: /resend code in 45s/i })).toBeDisabled()
    expect(fetch.mock.calls.some(([u]) => String(u).endsWith('/api/auth/resend-code'))).toBe(true)
  })

  it('a resend that works starts the 60 second wait again', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    serve((path) => (path === '/api/auth/resend-code' ? { status: 202, body: { status: 'check_inbox' } } : undefined))
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderApp('/verify-email?email=asha%40example.com')

    await act(async () => {
      vi.advanceTimersByTime(60_000)
    })
    await user.click(screen.getByRole('button', { name: /^resend code$/i }))

    expect(await screen.findByText(/new code is on its way/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /resend code in 60s/i })).toBeDisabled()
  })
})
