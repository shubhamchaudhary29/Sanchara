import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { page } from '../test/fixtures'
import { renderApp } from '../test/renderApp'
import { logInAs } from '../test/utils'

describe('account menu', () => {
  beforeEach(() => logInAs('user'))

  it('logs out everywhere: tells the server, forgets the token, goes to login', async () => {
    const fetch = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) =>
      String(input).endsWith('/api/auth/logout-all')
        ? new Response(null, { status: 204 })
        : new Response(JSON.stringify(page([])), { status: 200, headers: { 'Content-Type': 'application/json' } }),
    )
    vi.stubGlobal('fetch', fetch)
    const user = userEvent.setup()
    renderApp('/bookings')

    await user.click(await screen.findByRole('button', { name: /account menu/i }))
    await user.click(screen.getByRole('menuitem', { name: /log out everywhere/i }))

    expect(await screen.findByRole('button', { name: /^log in$/i })).toBeInTheDocument()
    expect(fetch.mock.calls.some(([u, init]) => String(u).endsWith('/api/auth/logout-all') && init?.method === 'POST')).toBe(true)
    expect(localStorage.getItem('sanchara.token')).toBeNull()
  })
})
