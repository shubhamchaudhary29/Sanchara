import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { mockFetch, renderAt } from '../test/utils'
import RegisterPage from './RegisterPage'

const routes = (
  <>
    <Route path="/register" element={<RegisterPage />} />
    <Route path="/login" element={<p>Login page</p>} />
  </>
)

async function submit(password = 'secret123') {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText(/name/i), 'Asha Verma')
  await user.type(screen.getByLabelText(/email/i), 'asha@example.com')
  await user.type(screen.getByLabelText(/password/i), password)
  await user.click(screen.getByRole('button', { name: /create account/i }))
}

describe('RegisterPage', () => {
  it('shows the server field error next to the field', async () => {
    mockFetch({
      status: 422,
      body: {
        error: {
          code: 'VALIDATION_ERROR',
          message: 'The request is invalid.',
          details: [{ field: 'password', message: 'String should have at least 8 characters' }],
        },
      },
    })
    renderAt('/register', routes)

    await submit('short')

    expect(await screen.findByText(/at least 8 characters/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toHaveAttribute('aria-invalid', 'true')
  })

  it('shows a clear message when the email is already registered', async () => {
    mockFetch({
      status: 409,
      body: { error: { code: 'EMAIL_TAKEN', message: 'An account with this email already exists.' } },
    })
    renderAt('/register', routes)

    await submit()

    expect(await screen.findByRole('alert')).toHaveTextContent(/already exists/i)
  })

  it('sends the user to the login page after signing up', async () => {
    mockFetch({ status: 201, body: { id: 'u1', email: 'asha@example.com', role: 'user' } })
    renderAt('/register', routes)

    await submit()

    expect(await screen.findByText('Login page')).toBeInTheDocument()
  })
})
