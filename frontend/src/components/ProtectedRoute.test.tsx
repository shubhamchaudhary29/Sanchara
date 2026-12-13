import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import LoginPage from '../pages/LoginPage'
import { fakeToken, logInAs, mockFetch, renderAt } from '../test/utils'
import { AdminRoute, ProtectedRoute } from './ProtectedRoute'

const routes = (
  <>
    <Route path="/login" element={<p>Login page</p>} />
    <Route path="/" element={<p>Home</p>} />
    <Route element={<ProtectedRoute />}>
      <Route path="/bookings" element={<p>My bookings</p>} />
    </Route>
    <Route element={<AdminRoute />}>
      <Route path="/admin" element={<p>Admin panel</p>} />
    </Route>
  </>
)

describe('route guards', () => {
  it('sends logged-out visitors to the login page', () => {
    renderAt('/bookings', routes)

    expect(screen.getByText('Login page')).toBeInTheDocument()
  })

  it('treats an expired token as logged out', () => {
    localStorage.setItem('sanchara.token', fakeToken({ sub: 'u1', role: 'user', exp: 1 }))
    renderAt('/bookings', routes)

    expect(screen.getByText('Login page')).toBeInTheDocument()
  })

  it('keeps you logged in with a token that has days left', () => {
    const sixDays = Math.floor(Date.now() / 1000) + 6 * 24 * 3600
    localStorage.setItem('sanchara.token', fakeToken({ sub: 'u1', role: 'user', exp: sixDays }))
    renderAt('/bookings', routes)

    expect(screen.getByText('My bookings')).toBeInTheDocument()
  })

  it('lets logged-in users through', () => {
    logInAs('user')
    renderAt('/bookings', routes)

    expect(screen.getByText('My bookings')).toBeInTheDocument()
  })

  it('shows normal users a 403 Forbidden page on the admin panel', () => {
    logInAs('user')
    renderAt('/admin', routes)

    expect(screen.getByRole('heading', { name: /forbidden/i })).toBeInTheDocument()
    expect(screen.getByText('403')).toBeInTheDocument()
    expect(screen.queryByText('Admin panel')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: /go home/i })).toHaveAttribute('href', '/')
  })

  it('lets admins into the admin panel', () => {
    logInAs('admin')
    renderAt('/admin', routes)

    expect(screen.getByText('Admin panel')).toBeInTheDocument()
  })

  it('brings admins back to the admin panel after logging in', async () => {
    mockFetch({ status: 200, body: { access_token: fakeToken({ sub: 'a1', role: 'admin' }) } })
    const user = userEvent.setup()
    renderAt('/admin', <>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/" element={<p>Home</p>} />
      <Route element={<AdminRoute />}>
        <Route path="/admin" element={<p>Admin panel</p>} />
      </Route>
    </>)

    await user.type(screen.getByLabelText(/email/i), 'admin@sanchara.dev')
    await user.type(screen.getByLabelText(/password/i), 'admin12345')
    await user.click(screen.getByRole('button', { name: /log in/i }))

    expect(await screen.findByText('Admin panel')).toBeInTheDocument()
  })
})
