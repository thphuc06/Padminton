import { config } from '../config'
import type { QuotePrice } from './bookings'

// One error shape for every endpoint (src/backend/README.md, "API conventions").
export type FieldIssue = { field: string; code: string; message: string }

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly fields: FieldIssue[]
  readonly quote?: QuotePrice

  constructor(status: number, code: string, message: string, fields: FieldIssue[] = [], quote?: QuotePrice) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
    this.quote = quote
  }
}

type RequestOptions = {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  token?: string | null
  signal?: AbortSignal
}

/**
 * Call the Padminton API. Resolves with the JSON body, or rejects with an ApiError:
 * status 0 / code "network_error" when the server cannot be reached.
 */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {}
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (options.token) headers.Authorization = `Bearer ${options.token}`

  let response: Response
  try {
    response = await fetch(`${config.apiBaseUrl}${path}`, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, 'network_error', 'The server could not be reached.')
  }

  const payload: unknown = await response.json().catch(() => null)
  if (response.ok) return payload as T

  const error = (payload as { error?: Partial<ApiError> } | null)?.error
  throw new ApiError(
    response.status,
    typeof error?.code === 'string' ? error.code : 'http_error',
    typeof error?.message === 'string' ? error.message : `HTTP ${response.status}`,
    Array.isArray(error?.fields) ? (error.fields as FieldIssue[]) : [],
    error?.quote,
  )
}
