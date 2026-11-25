import type { MaybeRefOrGetter } from 'vue'
import { useTariffApi } from '../api/useTariffApi'
import type { TariffFilter } from '../types/tariff'
import { tariffListKey } from './tariffKeys'

/**
 * useTariffList A page of tariffs for the filter; a new filter is a new key and a new request.
 *
 * Author: First Last <name@example.com>
 */
export function useTariffList(filter: MaybeRefOrGetter<TariffFilter>) {
  const api = useTariffApi()

  return useAsyncData(
    () => tariffListKey(toValue(filter)),
    () => api.list(toValue(filter))
  )
}
