import type { ApiErrorBody } from '#shared/types/apiError'

/**
 * ApiError A failed API call normalized once by the client: screens read the status and field messages, never raw bodies.
 *
 * Author: First Last <name@example.com>
 */
export class ApiError extends Error {
  // statusCode Named as in h3 errors, so useAsyncData keeps it on its error
  readonly statusCode: number
  readonly code: string
  readonly fields: Record<string, string>

  constructor(status: number, body: unknown) {
    const error = isErrorBody(body) ? body.error : undefined
    super(error?.message ?? `request failed with status ${status}`)
    this.name = 'ApiError'
    this.statusCode = status
    this.code = error?.code ?? 'unknown'
    this.fields = error?.fields ?? {}
  }

  get isValidation(): boolean {
    return this.statusCode === 422 && Object.keys(this.fields).length > 0
  }
}

function isErrorBody(body: unknown): body is ApiErrorBody {
  return typeof body === 'object' && body !== null && 'error' in body
    && typeof (body as ApiErrorBody).error?.message === 'string'
}
