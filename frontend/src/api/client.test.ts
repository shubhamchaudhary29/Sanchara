import { describe, expect, it, vi } from 'vitest'
import { mockFetch } from '../test/utils'
import { ApiError, createApiClient } from './client'

const config = (overrides = {}) => ({
  baseUrl: 'http://api.test',
  getToken: () => 'abc.def.ghi',
  onUnauthorized: vi.fn(),
  ...overrides,
})

describe('api client', () => {
  it('sends the bearer token and JSON body, and returns the parsed response', async () => {
    const fetch = mockFetch({ status: 201, body: { id: 'b1' } })
    const api = createApiClient(config())

    const result = await api.request('/api/events/e1/book', { method: 'POST', body: { tickets: 2 } })

    expect(result).toEqual({ id: 'b1' })
    const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toBe('http://api.test/api/events/e1/book')
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer abc.def.ghi')
    expect(init.body).toBe(JSON.stringify({ tickets: 2 }))
  })

  it('turns the error envelope into an ApiError with code, message and details', async () => {
    mockFetch({
      status: 409,
      body: {
        error: {
          code: 'NOT_ENOUGH_SEATS',
          message: 'Only 3 seats are left for this event.',
          details: { requested: 5, available: 3 },
          request_id: 'r1',
        },
      },
    })
    const api = createApiClient(config())

    const error = (await api.request('/api/x').catch((e) => e)) as ApiError

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(409)
    expect(error.code).toBe('NOT_ENOUGH_SEATS')
    expect(error.message).toBe('Only 3 seats are left for this event.')
    expect(error.details).toEqual({ requested: 5, available: 3 })
  })

  it('calls onUnauthorized when the server says the session is no longer valid', async () => {
    mockFetch({ status: 401, body: { error: { code: 'UNAUTHENTICATED', message: 'Expired' } } })
    const onUnauthorized = vi.fn()
    const api = createApiClient(config({ onUnauthorized }))

    await expect(api.request('/api/bookings/me')).rejects.toBeInstanceOf(ApiError)
    expect(onUnauthorized).toHaveBeenCalledOnce()
  })

  it('reports a network failure as a readable ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const api = createApiClient(config())

    const error = (await api.request('/api/events').catch((e) => e)) as ApiError

    expect(error.code).toBe('NETWORK_ERROR')
    expect(error.message).toMatch(/can't reach the server/i)
  })
})
