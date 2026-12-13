import { screen } from '@testing-library/react'
import { Route } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { fakeToken, logInAs, renderAt } from '../test/utils'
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
})
