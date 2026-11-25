import type { MaybeRefOrGetter } from 'vue'
import { useTariffApi } from '../api/useTariffApi'
import { tariffKey } from './tariffKeys'

/**
 * useTariff One tariff by id.
 *
 * Author: First Last <name@example.com>
 */
export function useTariff(id: MaybeRefOrGetter<number>) {
  const api = useTariffApi()

  return useAsyncData(
    () => tariffKey(toValue(id)),
    () => api.get(toValue(id))
  )
}
