/**
 * safeReturnPath The path to come back to after login: only a same-origin relative path, otherwise the fallback.
 *
 * Author: First Last <name@example.com>
 */
export function safeReturnPath(value: unknown, fallback = '/'): string {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') || value.startsWith('/\\')) {
    return fallback
  }

  return value
}
