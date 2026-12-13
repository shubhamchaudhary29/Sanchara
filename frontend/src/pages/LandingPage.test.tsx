import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { page } from '../test/fixtures'
import { renderApp } from '../test/renderApp'
import { fakeToken, logInAs } from '../test/utils'

beforeEach(() => {
  localStorage.clear()
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const body = String(input).endsWith('/api/auth/login')
      ? { access_token: fakeToken({ sub: 'u1', role: 'user' }), token_type: 'bearer' }
      : page([])
    return new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } })
  }))
})

describe('landing page', () => {
  it('greets a visitor with what Sanchara is, and the way in', async () => {
    renderApp('/')

    expect(await screen.findByRole('heading', { level: 1, name: /movies, trains, buses and flights/i })).toBeInTheDocument()
    const hero = screen.getByRole('region', { name: /welcome/i })
    expect(within(hero).getByRole('link', { name: /get started/i })).toHaveAttribute('href', '/register')
    expect(within(hero).getByRole('link', { name: /log in/i })).toHaveAttribute('href', '/login')
    expect(screen.getByRole('heading', { name: /how it works/i })).toBeInTheDocument()
    for (const name of ['Movies', 'Trains', 'Buses', 'Flights']) {
      expect(screen.getByRole('link', { name: new RegExp(`^${name}`) })).toBeInTheDocument()
    }
    expect(screen.queryByRole('heading', { name: /what would you like to book/i })).not.toBeInTheDocument()
  })

  it('shows logged-in people the booking tiles instead', async () => {
    logInAs('user')
    renderApp('/')

    expect(await screen.findByRole('heading', { name: /what would you like to book/i })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: /welcome/i })).not.toBeInTheDocument()
  })

  it('a category asks a visitor to log in, then takes them there', async () => {
    const user = userEvent.setup()
    renderApp('/')

    await user.click(await screen.findByRole('link', { name: /^trains/i }))
    expect(await screen.findByRole('heading', { name: /welcome back/i })).toBeInTheDocument()

    await user.type(screen.getByLabelText(/email/i), 'asha@example.com')
    await user.type(screen.getByLabelText(/password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: /^log in$/i }))

    expect(await screen.findByRole('search', { name: /find trains/i })).toBeInTheDocument()
  })
})
