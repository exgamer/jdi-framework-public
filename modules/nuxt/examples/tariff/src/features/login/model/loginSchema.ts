import { z } from 'zod'

/**
 * loginSchema Sign-in form rules: enough to catch a typo before the request; the identity service decides.
 *
 * Author: First Last <name@example.com>
 */
export const loginSchema = z.object({
  email: z.email('Enter an email').max(254),
  password: z.string().min(1, 'Enter the password').max(256)
})

export type LoginValues = z.input<typeof loginSchema>

export function createLoginDefaults(): LoginValues {
  return { email: '', password: '' }
}
