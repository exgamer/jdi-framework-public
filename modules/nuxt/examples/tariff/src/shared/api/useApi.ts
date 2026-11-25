import type { ApiClient } from './apiClient'

/**
 * useApi Clients created once by the api plugin: `admin` — the admin API, `bff` — this app's server routes.
 *
 * Author: First Last <name@example.com>
 */
export function useApi(): { admin: ApiClient, bff: ApiClient } {
  const { $adminApi, $bffApi } = useNuxtApp()

  return { admin: $adminApi, bff: $bffApi }
}
