import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, useSearchParams } from 'react-router-dom'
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

function VerifyProbe() {
  const [params] = useSearchParams()
  return <p>Verify page for {params.get('email')}</p>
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

  it('sends you to enter the emailed code after signing up', async () => {
    mockFetch({ status: 202, body: { status: 'check_inbox' } })
    renderAt('/register', <>
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/verify-email" element={<VerifyProbe />} />
    </>)

    await submit()

    expect(await screen.findByText('Verify page for asha@example.com')).toBeInTheDocument()
  })

  it('shows a too-soon message inline', async () => {
    mockFetch({
      status: 429,
      body: { error: { code: 'TOO_SOON', message: 'Please wait a moment.', details: { retry_after: 42 } } },
    })
    renderAt('/register', routes)

    await submit()

    expect(await screen.findByRole('alert')).toHaveTextContent(/wait a moment/i)
  })
})
