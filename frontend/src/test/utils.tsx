import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { vi } from 'vitest'
import { AuthProvider } from '../auth/AuthContext'

type FakeResponse = { status: number; body?: unknown }

/** Replace fetch with a queue of canned responses. Returns the mock to inspect calls. */
export function mockFetch(...responses: FakeResponse[]) {
  const fn = vi.fn(async () => {
    const next = responses.shift() ?? { status: 500, body: {} }
    return new Response(next.body === undefined ? null : JSON.stringify(next.body), {
      status: next.status,
      headers: { 'Content-Type': 'application/json' },
    })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}

/** A JWT with the given claims (unsigned; the frontend only reads it). */
export function fakeToken(claims: Record<string, unknown>) {
  const encode = (o: object) => btoa(JSON.stringify(o)).replace(/=+$/, '')
  const exp = Math.floor(Date.now() / 1000) + 3600
  return `${encode({ alg: 'HS256' })}.${encode({ exp, ...claims })}.signature`
}

export function logInAs(role: 'user' | 'admin' = 'user') {
  localStorage.setItem('sanchara.token', fakeToken({ sub: 'user-1', role }))
}

/** Render a page inside the app's providers, with a router at `route`. */
export function renderAt(route: string, routes: ReactElement) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[route]}>
        <AuthProvider>
          <Routes>
            {routes}
            <Route path="*" element={<p>No route</p>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}
