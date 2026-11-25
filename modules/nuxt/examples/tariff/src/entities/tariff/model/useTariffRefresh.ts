import { isTariffListKey, tariffKey } from './tariffKeys'

/**
 * useTariffRefresh After a change: refetch the cached tariff lists and drop the changed tariff, nothing else.
 *
 * Author: First Last <name@example.com>
 */
export function useTariffRefresh() {
  const nuxtApp = useNuxtApp()

  return async (changedId?: number) => {
    if (changedId !== undefined) {
      clearNuxtData(tariffKey(changedId))
    }

    const listKeys = Object.keys(nuxtApp.payload.data).filter(isTariffListKey)
    await refreshNuxtData(listKeys)
  }
}
