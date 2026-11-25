import type { H3Event } from 'h3'
import { MOCK_ACCOUNTS } from './fixtures'

const SESSION_SECONDS = 8 * 60 * 60

/**
 * mockIdentity Stand-in for the identity service: fixed accounts, the token is the account's fixed string.
 *
 * Author: First Last <name@example.com>
 */
export async function mockIdentity(event: H3Event, path: string) {
  const method = event.method
  if (path === 'v1/sessions' && method === 'POST') {
    const body = await readBody<{ email?: string, password?: string }>(event)
    const account = MOCK_ACCOUNTS.find(item => item.email === body?.email && item.password === body?.password)
    if (!account) {
      throw createError({ statusCode: 401 })
    }

    return { token: account.token, expires_in: SESSION_SECONDS }
  }

  if (path !== 'v1/sessions/current') {
    throw createError({ statusCode: 404 })
  }

  const token = getHeader(event, 'authorization')?.replace(/^Bearer /, '')
  const account = MOCK_ACCOUNTS.find(item => item.token === token)
  if (!account) {
    throw createError({ statusCode: 401 })
  }

  if (method === 'DELETE') {
    setResponseStatus(event, 204)

    return null
  }

  return account.session
}

export function mockAccountByToken(token: string | undefined) {
  return MOCK_ACCOUNTS.find(item => item.token === token)
}
