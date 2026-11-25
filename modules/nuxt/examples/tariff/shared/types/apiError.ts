/**
 * ApiErrorBody Error response of the admin API and of this app's server routes.
 *
 * Author: First Last <name@example.com>
 */
export interface ApiErrorBody {
  error: {
    code: string
    message: string
    // fields Message per request field; only on 422
    fields?: Record<string, string>
  }
}
