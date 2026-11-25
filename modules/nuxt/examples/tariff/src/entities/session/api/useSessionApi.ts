import { useApi } from '@shared/api/useApi'
import { knownPermissions } from '../model/permissions'
import type { Credentials, Session, SessionWire } from '../types/session'

/**
 * useSessionApi Session routes of the app's own server (they set and clear the httpOnly cookie).
 *
 * Author: First Last <name@example.com>
 */
export function useSessionApi() {
  const { bff } = useApi()

  return {
    async current(): Promise<Session | null> {
      const response = await bff<SessionWire>('/session/me')
      if (!response.data) {
        return null
      }

      return { admin: response.data.admin, permissions: knownPermissions(response.data.permissions) }
    },

    async login(credentials: Credentials): Promise<void> {
      await bff('/session/login', { method: 'POST', body: credentials })
    },

    async logout(): Promise<void> {
      await bff('/session/logout', { method: 'POST' })
    }
  }
}
