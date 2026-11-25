import { useSessionApi } from '../api/useSessionApi'
import type { Credentials, Session } from '../types/session'
import type { Permission } from './permissions'
import { hasPermission } from './permissions'

/**
 * useSession The current administrator and permissions, per request on the server and shared by every route.
 *
 * Author: First Last <name@example.com>
 */
export function useSession() {
  const api = useSessionApi()
  const session = useState<Session | null>('session', () => null)
  const loaded = useState('session-loaded', () => false)

  async function load(): Promise<void> {
    if (loaded.value) {
      return
    }

    session.value = await api.current()
    loaded.value = true
  }

  async function signIn(credentials: Credentials): Promise<void> {
    await api.login(credentials)
    loaded.value = false
    await load()
  }

  // reset Forget the user and every cached response: the next user starts clean
  function reset(): void {
    session.value = null
    loaded.value = true
    clearNuxtData()
  }

  async function signOut(): Promise<void> {
    await api.logout()
    reset()
  }

  return {
    session: readonly(session),
    load,
    signIn,
    signOut,
    reset,
    can: (permission: Permission | undefined) => hasPermission(session.value?.permissions ?? [], permission)
  }
}
