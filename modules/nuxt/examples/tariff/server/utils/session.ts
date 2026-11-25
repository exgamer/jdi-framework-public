import { timingSafeEqual } from 'node:crypto'
import type { H3Event } from 'h3'
import type { ApiErrorBody } from '#shared/types/apiError'

export const SESSION_COOKIE = 'tariff_session'
export const CSRF_COOKIE = 'tariff_csrf'
const CSRF_HEADER = 'x-csrf-token'

/**
 * setSessionCookies The token — httpOnly, never readable by scripts; the CSRF value — readable, sent back as a header.
 *
 * Author: First Last <name@example.com>
 */
export function setSessionCookies(event: H3Event, token: string, maxAge: number): void {
  const common = { secure: !import.meta.dev, sameSite: 'strict', path: '/', maxAge } as const
  setCookie(event, SESSION_COOKIE, token, { ...common, httpOnly: true })
  setCookie(event, CSRF_COOKIE, crypto.randomUUID(), { ...common, httpOnly: false })
}

export function clearSessionCookies(event: H3Event): void {
  deleteCookie(event, SESSION_COOKIE, { path: '/' })
  deleteCookie(event, CSRF_COOKIE, { path: '/' })
}

export function csrfMatches(header: string | undefined, cookie: string | undefined): boolean {
  if (!header || !cookie || header.length !== cookie.length) {
    return false
  }

  return timingSafeEqual(Buffer.from(header), Buffer.from(cookie))
}

export function assertCsrf(event: H3Event): void {
  if (!csrfMatches(getHeader(event, CSRF_HEADER), getCookie(event, CSRF_COOKIE))) {
    throw createError({ statusCode: 403, statusMessage: 'CSRF token mismatch' })
  }
}

// apiError The error body of the admin API, so the browser client reads server routes the same way
export function apiError(event: H3Event, status: number, code: string, message: string): ApiErrorBody {
  setResponseStatus(event, status)

  return { error: { code, message } }
}
