import { ApiError } from './ApiError'

export interface ApiClientOptions {
  baseURL: string
  // csrfToken Value of the CSRF cookie set by the login route; sent on state-changing requests only
  csrfToken: () => string | null | undefined
  onUnauthorized: () => void
}

export type ApiClient = ReturnType<typeof createApiClient>

const STATE_CHANGING = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])
const TIMEOUT_MS = 15_000

/**
 * createApiClient The app's only HTTP client: base URL, CSRF header, timeout, error normalization and the 401 handler.
 *
 * Author: First Last <name@example.com>
 */
export function createApiClient(options: ApiClientOptions) {
  if (!options.baseURL) {
    throw new Error('API base URL is empty: set NUXT_PUBLIC_API_BASE')
  }

  return $fetch.create({
    baseURL: options.baseURL,
    credentials: 'same-origin',
    timeout: TIMEOUT_MS,
    onRequest({ options: request }) {
      const method = (request.method ?? 'GET').toUpperCase()
      const token = options.csrfToken()
      if (!STATE_CHANGING.has(method) || !token) {
        return
      }

      request.headers.set('X-CSRF-Token', token)
    },
    onResponseError({ response }) {
      if (response.status === 401) {
        options.onUnauthorized()
      }

      throw new ApiError(response.status, response._data)
    }
  })
}
