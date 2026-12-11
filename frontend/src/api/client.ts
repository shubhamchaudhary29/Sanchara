/** One place that talks to the API: adds the token, parses the error envelope, handles 401. */

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: unknown

  constructor(status: number, code: string, message: string, details: unknown = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }

  /** Field-level messages from a 422, keyed by field name. */
  fieldErrors(): Record<string, string> {
    if (!Array.isArray(this.details)) return {}
    const out: Record<string, string> = {}
    for (const item of this.details as { field?: string; message?: string }[]) {
      if (item.field && item.message && !out[item.field]) out[item.field] = item.message
    }
    return out
  }
}

export type ApiConfig = {
  baseUrl: string
  getToken: () => string | null
  onUnauthorized: () => void
}

export type RequestOptions = {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  body?: unknown
  headers?: Record<string, string>
}

export function createApiClient(config: ApiConfig) {
  async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const headers = new Headers(options.headers)
    headers.set('Accept', 'application/json')
    if (options.body !== undefined) headers.set('Content-Type', 'application/json')
    const token = config.getToken()
    if (token) headers.set('Authorization', `Bearer ${token}`)

    let response: Response
    try {
      response = await fetch(`${config.baseUrl}${path}`, {
        method: options.method ?? 'GET',
        headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
      })
    } catch {
      throw new ApiError(0, 'NETWORK_ERROR', "Can't reach the server. Check your connection and try again.")
    }

    const text = await response.text()
    const data = text ? JSON.parse(text) : null

    if (!response.ok) {
      if (response.status === 401) config.onUnauthorized()
      const error = data?.error ?? {}
      throw new ApiError(
        response.status,
        error.code ?? 'HTTP_ERROR',
        error.message ?? 'Something went wrong. Please try again.',
        error.details ?? null,
      )
    }
    return data as T
  }

  return { request }
}

export type ApiClient = ReturnType<typeof createApiClient>
