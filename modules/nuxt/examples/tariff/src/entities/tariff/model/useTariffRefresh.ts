import { isTariffListKey, tariffKey } from './tariffKeys'

/**
 * useTariffRefresh After a change: refetch the cached tariff lists and the changed tariff in place, nothing else.
 * A removed tariff is dropped instead of refetched (its GET is a 404); the screen showing it leaves first.
 *
 * Author: First Last <name@example.com>
 */
export function useTariffRefresh() {
  const nuxtApp = useNuxtApp()

  return async (changedId?: number, change: 'updated' | 'removed' = 'updated') => {
    const keys = Object.keys(nuxtApp.payload.data).filter(isTariffListKey)
    if (changedId !== undefined && change === 'removed') {
      clearNuxtData(tariffKey(changedId))
    } else if (changedId !== undefined) {
      // refetched, not cleared: a cleared key empties the screen showing it until something fetches again
      keys.push(tariffKey(changedId))
    }

    await refreshNuxtData(keys)
  }
}
