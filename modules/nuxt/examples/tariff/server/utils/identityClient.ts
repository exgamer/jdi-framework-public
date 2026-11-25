import type { H3Event } from 'h3'

const TIMEOUT_MS = 10_000

export interface IdentitySession {
  admin: { id: number, name: string }
  permissions: string[]
}

/**
 * useIdentityClient The server's only client of the identity service: base URL and service token from server
 * runtime config, timeout, upstream failures as 502/504. Methods return null where the service says «no session».
 *
 * Author: First Last <name@example.com>
 */
export function useIdentityClient(event: H3Event) {
  const config = useRuntimeConfig(event)
  const request = $fetch.create({
    baseURL: config.identityBaseUrl,
    timeout: TIMEOUT_MS,
    headers: { 'X-Service-Token': config.identityServiceToken },
    ignoreResponseError: true
  })

  async function call<T>(path: string, options: Parameters<typeof request.raw>[1], token?: string) {
    try {
      const response = await request.raw<T>(path, {
        ...options,
        headers: token ? { Authorization: `Bearer ${token}` } : undefined
      })
      if (response.status === 401 || response.status === 422) {
        return null
      }
      if (!response.ok) {
        throw createError({ statusCode: 502, statusMessage: 'Identity service error' })
      }

      return response._data ?? null
    } catch (error) {
      if (isError(error)) {
        throw error
      }

      throw createError({ statusCode: 504, statusMessage: 'Identity service unavailable', cause: error })
    }
  }

  return {
    createSession: (credentials: { email: string, password: string }) =>
      call<{ token: string, expires_in: number }>('/v1/sessions', { method: 'POST', body: credentials }),
    currentSession: (token: string) => call<IdentitySession>('/v1/sessions/current', { method: 'GET' }, token),
    endSession: (token: string) => call<null>('/v1/sessions/current', { method: 'DELETE' }, token)
  }
}
