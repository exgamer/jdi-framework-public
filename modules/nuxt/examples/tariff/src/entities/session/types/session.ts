import type { Permission } from '../model/permissions'

/**
 * Session The signed-in administrator as the app's server returns it; the token itself stays in an httpOnly cookie.
 *
 * Author: First Last <name@example.com>
 */
export interface Session {
  admin: { id: number, name: string }
  permissions: Permission[]
}

export interface Credentials {
  email: string
  password: string
}

// SessionWire Body of GET /api/session/me; data null — nobody is signed in
export interface SessionWire {
  data: { admin: { id: number, name: string }, permissions: string[] } | null
}
