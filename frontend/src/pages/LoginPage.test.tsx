import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { fakeToken, mockFetch, renderAt } from '../test/utils'
import LoginPage from './LoginPage'

const routes = (
  <>
    <Route path="/login" element={<LoginPage />} />
    <Route path="/" element={<p>Events home</p>} />
  </>
)

async function fillAndSubmit() {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText(/email/i), 'asha@example.com')
  await user.type(screen.getByLabelText(/password/i), 'secret123')
  await user.click(screen.getByRole('button', { name: /log in/i }))
}

describe('LoginPage', () => {
  it('shows the server message when the email or password is wrong', async () => {
    mockFetch({
      status: 401,
      body: { error: { code: 'INVALID_CREDENTIALS', message: 'Incorrect email or password.' } },
    })
    renderAt('/login', routes)

    await fillAndSubmit()

    expect(await screen.findByRole('alert')).toHaveTextContent('Incorrect email or password.')
  })

  it('stores the token and goes to the events page after logging in', async () => {
    mockFetch({ status: 200, body: { access_token: fakeToken({ sub: 'u1', role: 'user' }) } })
    renderAt('/login', routes)

    await fillAndSubmit()

    expect(await screen.findByText('Events home')).toBeInTheDocument()
    expect(localStorage.getItem('sanchara.token')).toBeTruthy()
  })

  it('disables the button while the request is in flight', async () => {
    let release: () => void = () => {}
    const pending = new Promise<Response>((resolve) => {
      release = () => resolve(new Response(JSON.stringify({ access_token: fakeToken({}) })))
    })
    globalThis.fetch = () => pending
    renderAt('/login', routes)

    await fillAndSubmit()

    expect(screen.getByRole('button', { name: /logging in/i })).toBeDisabled()
    release()
    await waitFor(() => expect(screen.getByText('Events home')).toBeInTheDocument())
  })
})

describe('LoginPage rate limit', () => {
  it('says how long to wait after too many attempts', async () => {
    mockFetch({
      status: 429,
      body: {
        error: { code: 'TOO_MANY_ATTEMPTS', message: 'Too many attempts.', details: { retry_after: 840 }, request_id: 'r' },
      },
    })
    renderAt('/login', <Route path="/login" element={<LoginPage />} />)

    const user = userEvent.setup()
    await user.type(screen.getByLabelText(/email/i), 'asha@example.com')
    await user.type(screen.getByLabelText(/password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: /^log in$/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/too many tries.*14 minutes/i)
  })
})
