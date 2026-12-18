import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { page } from '../test/fixtures'
import { logInAs, renderAt } from '../test/utils'
import AdminPage from './AdminPage'

const routes = <Route path="/admin" element={<AdminPage />} />

const applicant = (overrides = {}) => ({
  id: 'v1', business_name: 'Saket Talkies', contact_phone: '+91 98100 00000', categories: ['movie'],
  status: 'pending', status_reason: null, reviewed_at: null, created_at: '2026-12-13T10:00:00Z',
  user_name: 'Asha', user_email: 'asha@example.com', ...overrides,
})

type Reply = { status?: number; body: unknown }

function serve(handler: (url: URL, init?: RequestInit) => Reply | undefined) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), 'http://localhost')
    const { status = 200, body } = handler(url, init) ?? { body: page([]) }
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

const posts = (fn: ReturnType<typeof serve>) =>
  fn.mock.calls.filter(([, init]) => init?.method === 'POST').map(([u, init]) => ({
    path: new URL(String(u), 'http://localhost').pathname,
    body: init?.body ? JSON.parse(String(init.body)) : null,
  }))

describe('admin vendors tab', () => {
  beforeEach(() => logInAs('admin'))

  it('lists the pending queue and verifies a vendor', async () => {
    let verified = false
    const fetch = serve((url, init) => {
      if (url.pathname === '/api/admin/vendors/v1/verify' && init?.method === 'POST') {
        verified = true
        return { body: applicant({ status: 'verified' }) }
      }
      if (url.pathname === '/api/admin/vendors') {
        return { body: { items: verified ? [] : [applicant()], total: verified ? 0 : 1 } }
      }
      return undefined
    })
    const user = userEvent.setup()
    renderAt('/admin', routes)

    await user.click(await screen.findByRole('tab', { name: /vendors/i }))
    const card = await screen.findByRole('article', { name: /saket talkies/i })
    expect(within(card).getByText('asha@example.com')).toBeInTheDocument()
    const list = fetch.mock.calls.map(([u]) => new URL(String(u), 'http://localhost')).find((u) => u.pathname === '/api/admin/vendors')!
    expect(list.searchParams.get('status')).toBe('pending')

    await user.click(within(card).getByRole('button', { name: /verify/i }))

    await waitFor(() => expect(screen.queryByRole('article', { name: /saket talkies/i })).not.toBeInTheDocument())
    expect(posts(fetch)).toContainEqual({ path: '/api/admin/vendors/v1/verify', body: null })
  })

  it('asks for a reason before rejecting', async () => {
    const fetch = serve((url) =>
      url.pathname === '/api/admin/vendors' ? { body: { items: [applicant()], total: 1 } } : undefined,
    )
    const user = userEvent.setup()
    renderAt('/admin?tab=vendors', routes)

    const card = await screen.findByRole('article', { name: /saket talkies/i })
    await user.click(within(card).getByRole('button', { name: /^reject$/i }))

    const confirm = within(card).getByRole('button', { name: /confirm reject/i })
    expect(confirm).toBeDisabled()
    await user.type(within(card).getByLabelText(/reason/i), 'Phone number did not answer')
    await user.click(confirm)

    await waitFor(() =>
      expect(posts(fetch)).toContainEqual({ path: '/api/admin/vendors/v1/reject', body: { reason: 'Phone number did not answer' } }),
    )
  })

  it('offers suspend to verified vendors and reinstate to suspended ones', async () => {
    serve((url) => {
      if (url.pathname !== '/api/admin/vendors') return undefined
      const status = url.searchParams.get('status')
      return { body: { items: [applicant({ id: status, status, business_name: `${status} vendor` })], total: 1 } }
    })
    const user = userEvent.setup()
    renderAt('/admin?tab=vendors', routes)

    await screen.findByRole('article', { name: /pending vendor/i })
    const filter = screen.getByRole('group', { name: /status/i })

    await user.click(within(filter).getByRole('button', { name: /verified/i }))
    const verified = await screen.findByRole('article', { name: /verified vendor/i })
    expect(within(verified).getByRole('button', { name: /suspend/i })).toBeInTheDocument()
    expect(within(verified).queryByRole('button', { name: /reinstate/i })).not.toBeInTheDocument()

    await user.click(within(filter).getByRole('button', { name: /suspended/i }))
    const suspended = await screen.findByRole('article', { name: /suspended vendor/i })
    expect(within(suspended).getByRole('button', { name: /reinstate/i })).toBeInTheDocument()
    expect(within(suspended).queryByRole('button', { name: /suspend$/i })).not.toBeInTheDocument()
  })
})
