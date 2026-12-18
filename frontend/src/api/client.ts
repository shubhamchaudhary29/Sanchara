/** One place that talks to the API: adds the token, parses the error envelope, handles 401. */

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: unknown
  readonly requestId: string | null

  constructor(status: number, code: string, message: string, details: unknown = null, requestId: string | null = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
    this.requestId = requestId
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
  /** Called for errors the whole app should hear about: 403, 5xx and network failures. */
  onError?: (error: ApiError) => void
}

export type RequestOptions = {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  body?: unknown
  headers?: Record<string, string>
  /** The caller shows its own message, so no app-wide pop-up. */
  quiet?: boolean
}

export function createApiClient(config: ApiConfig) {
  async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const headers = new Headers(options.headers)
    headers.set('Accept', 'application/json')
    if (options.body !== undefined) headers.set('Content-Type', 'application/json')
    const announce = (error: ApiError) => {
      const appWide = error.status === 403 || error.status >= 500 || error.status === 0
      if (appWide && !options.quiet) config.onError?.(error)
    }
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
      const offline = new ApiError(0, 'NETWORK_ERROR', "Can't reach the server. Check your connection and try again.")
      announce(offline)
      throw offline
    }

    const text = await response.text()
    const data = text ? JSON.parse(text) : null

    if (!response.ok) {
      if (response.status === 401) config.onUnauthorized()
      const error = data?.error ?? {}
      const failure = new ApiError(
        response.status,
        error.code ?? 'HTTP_ERROR',
        error.message ?? 'Something went wrong. Please try again.',
        error.details ?? null,
        error.request_id ?? null,
      )
      announce(failure)
      throw failure
    }
    return data as T
  }

  return { request }
}

export type ApiClient = ReturnType<typeof createApiClient>
