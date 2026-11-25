import { registerEndpoint } from '@nuxt/test-utils/runtime'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from './ApiError'
import { createApiClient } from './apiClient'

function client(onUnauthorized = vi.fn()) {
  return createApiClient({ baseURL: '/client-test', csrfToken: () => 'csrf-1', onUnauthorized })
}

describe('createApiClient', () => {
  it('sends the CSRF header only on state-changing requests', async () => {
    registerEndpoint('/client-test/echo', {
      handler: event => ({ csrf: event.node.req.headers['x-csrf-token'] ?? null })
    })
    const api = client()

    expect(await api('/echo')).toEqual({ csrf: null })
    expect(await api('/echo', { method: 'POST' })).toEqual({ csrf: 'csrf-1' })
  })

  it('normalizes an error body', async () => {
    registerEndpoint('/client-test/invalid', {
      handler: (event) => {
        event.node.res.statusCode = 422

        return { error: { code: 'validation', message: 'Invalid fields', fields: { price: 'Too large' } } }
      }
    })

    const error = await client()('/invalid').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ statusCode: 422, code: 'validation', fields: { price: 'Too large' }, isValidation: true })
  })

  it('hands a 401 to the one unauthorized handler', async () => {
    registerEndpoint('/client-test/private', {
      handler: (event) => {
        event.node.res.statusCode = 401

        return { error: { code: 'unauthenticated', message: 'Sign in again' } }
      }
    })
    const onUnauthorized = vi.fn()

    await expect(client(onUnauthorized)('/private')).rejects.toBeInstanceOf(ApiError)
    expect(onUnauthorized).toHaveBeenCalledOnce()
  })

  it('refuses an empty base URL', () => {
    expect(() => createApiClient({ baseURL: '', csrfToken: () => null, onUnauthorized: vi.fn() })).toThrow('NUXT_PUBLIC_API_BASE')
  })
})
