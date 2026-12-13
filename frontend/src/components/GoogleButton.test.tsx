import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { loadGoogle } from '../lib/googleSignIn'
import { page } from '../test/fixtures'
import { renderApp } from '../test/renderApp'
import { fakeToken } from '../test/utils'

// Google's script, faked: renderButton draws a plain button that hands back a credential.
vi.mock('../lib/googleSignIn', () => ({ loadGoogle: vi.fn() }))

function fakeGoogle() {
  let callback: (r: { credential: string }) => void = () => {}
  vi.mocked(loadGoogle).mockResolvedValue({
    accounts: {
      id: {
        initialize: (options: { client_id: string; callback: typeof callback }) => {
          callback = options.callback
        },
        renderButton: (el: HTMLElement) => {
          const b = document.createElement('button')
          b.textContent = 'Continue with Google'
          b.onclick = () => callback({ credential: 'google-id-token' })
          el.appendChild(b)
        },
      },
    },
  })
}

function serve(reply: { status: number; body: unknown }) {
  const fn = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
    const isGoogle = String(input).endsWith('/api/auth/google')
    const { status, body } = isGoogle ? reply : { status: 200, body: page([]) }
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

describe('Continue with Google', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.mocked(loadGoogle).mockReset()
  })
  afterEach(() => vi.unstubAllEnvs())

  it('is not shown when no Google client id is configured', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '')
    fakeGoogle()
    renderApp('/login')

    await screen.findByRole('button', { name: /^log in$/i })
    expect(screen.queryByRole('button', { name: /continue with google/i })).not.toBeInTheDocument()
    expect(loadGoogle).not.toHaveBeenCalled()
  })

  it('swaps the Google credential for a token and takes you home', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'client-123.apps.googleusercontent.com')
    fakeGoogle()
    const fetch = serve({ status: 200, body: { access_token: fakeToken({ sub: 'u1', role: 'user' }), token_type: 'bearer' } })
    renderApp('/register')

    await userEvent.click(await screen.findByRole('button', { name: /continue with google/i }))

    expect(await screen.findByRole('heading', { name: /what would you like to book/i })).toBeInTheDocument()
    const call = fetch.mock.calls.find(([u]) => String(u).endsWith('/api/auth/google'))!
    expect(JSON.parse(String(call[1]!.body))).toEqual({ credential: 'google-id-token' })
  })

  it('explains when the account cannot be linked', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'client-123.apps.googleusercontent.com')
    fakeGoogle()
    serve({
      status: 409,
      body: { error: { code: 'GOOGLE_LINK_NOT_ALLOWED', message: 'An account with this email already exists. Log in with your password.', details: null, request_id: 'r' } },
    })
    renderApp('/login')

    await userEvent.click(await screen.findByRole('button', { name: /continue with google/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/log in with your password/i)
  })
})
