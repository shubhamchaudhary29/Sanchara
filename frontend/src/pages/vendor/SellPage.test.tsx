import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { page } from '../../test/fixtures'
import { renderApp } from '../../test/renderApp'
import { logInAs } from '../../test/utils'

const vendor = (overrides = {}) => ({
  id: 'v1',
  business_name: 'Saket Talkies',
  contact_phone: '+91 98100 00000',
  categories: ['movie'],
  status: 'pending',
  status_reason: null,
  reviewed_at: null,
  created_at: '2026-12-13T10:00:00Z',
  ...overrides,
})

const notFound = { status: 404, body: { error: { code: 'NOT_FOUND', message: 'No vendor', details: null, request_id: 'r' } } }

function serve(handler: (url: string, init?: RequestInit) => { status?: number; body: unknown }) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const { status = 200, body } = handler(String(input), init)
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

describe('Sell on Sanchara', () => {
  beforeEach(() => logInAs('user'))

  it('submits the application and then shows it as pending', async () => {
    let applied = false
    const fetch = serve((url, init) => {
      if (url.endsWith('/api/vendor/application') && init?.method === 'POST') {
        applied = true
        return { status: 201, body: vendor() }
      }
      if (url.endsWith('/api/vendor/me')) return applied ? { body: vendor() } : notFound
      return { body: page([]) }
    })
    const user = userEvent.setup()
    renderApp('/sell')

    await user.type(await screen.findByLabelText(/business name/i), 'Saket Talkies')
    await user.type(screen.getByLabelText(/phone/i), '+91 98100 00000')
    const what = screen.getByRole('group', { name: /what will you sell/i })
    await user.click(within(what).getByRole('checkbox', { name: /movies/i }))
    await user.click(screen.getByRole('button', { name: /apply/i }))

    expect(await screen.findByRole('heading', { name: /application received/i })).toBeInTheDocument()
    const post = fetch.mock.calls.find(([u, i]) => String(u).endsWith('/application') && i?.method === 'POST')!
    expect(JSON.parse(String(post[1]!.body))).toEqual({
      business_name: 'Saket Talkies',
      contact_phone: '+91 98100 00000',
      categories: ['movie'],
    })
  })

  it('shows a verified vendor the way to their dashboard', async () => {
    serve((url) => (url.endsWith('/api/vendor/me') ? { body: vendor({ status: 'verified' }) } : { body: page([]) }))
    renderApp('/sell')

    expect(await screen.findByRole('heading', { name: /you're verified/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /open your dashboard/i })).toHaveAttribute('href', '/vendor')
  })

  it('shows why an application was rejected and lets you apply again', async () => {
    serve((url) =>
      url.endsWith('/api/vendor/me')
        ? { body: vendor({ status: 'rejected', status_reason: 'Phone number did not answer' }) }
        : { body: page([]) },
    )
    renderApp('/sell')

    expect(await screen.findByRole('heading', { name: /not approved/i })).toBeInTheDocument()
    expect(screen.getByText('Phone number did not answer')).toBeInTheDocument()
    expect(screen.getByLabelText(/business name/i)).toHaveValue('Saket Talkies')
    expect(screen.getByRole('button', { name: /apply again/i })).toBeInTheDocument()
  })

  it('offers Sell to users but not to admins', async () => {
    serve(() => ({ body: page([]) }))
    const { unmount } = renderApp('/')
    await userEvent.click(await screen.findByRole('button', { name: /account menu/i }))
    expect(screen.getByRole('menuitem', { name: /sell on sanchara/i })).toHaveAttribute('href', '/sell')
    unmount()

    logInAs('admin')
    renderApp('/')
    await userEvent.click(await screen.findByRole('button', { name: /account menu/i }))
    expect(screen.getByRole('menuitem', { name: /admin/i })).toBeInTheDocument()
    expect(screen.queryByRole('menuitem', { name: /sell on sanchara/i })).not.toBeInTheDocument()
  })
})
