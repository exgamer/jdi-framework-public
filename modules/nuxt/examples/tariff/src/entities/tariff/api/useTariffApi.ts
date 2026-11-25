import { useApi } from '@shared/api/useApi'
import type { Tariff, TariffCreate, TariffFilter, TariffPage, TariffPatch } from '../types/tariff'
import type { TariffListWire, TariffWire } from './tariffWire'
import { createToWire, fromWire, patchToWire } from './tariffWire'

/**
 * useTariffApi Tariff endpoints of the admin API on the app's client.
 *
 * Author: First Last <name@example.com>
 */
export function useTariffApi() {
  const { admin } = useApi()

  return {
    async list(filter: TariffFilter): Promise<TariffPage> {
      const response = await admin<TariffListWire>('/tariffs', {
        query: { partner_id: filter.partnerId, page: filter.page, per_page: filter.perPage }
      })

      return {
        items: response.data.map(fromWire),
        page: response.meta.page,
        perPage: response.meta.per_page,
        total: response.meta.total
      }
    },

    async get(id: number): Promise<Tariff> {
      const response = await admin<{ data: TariffWire }>(`/tariffs/${id}`)

      return fromWire(response.data)
    },

    async create(body: TariffCreate): Promise<Tariff> {
      const response = await admin<{ data: TariffWire }>('/tariffs', { method: 'POST', body: createToWire(body) })

      return fromWire(response.data)
    },

    async update(id: number, patch: TariffPatch): Promise<Tariff> {
      const response = await admin<{ data: TariffWire }>(`/tariffs/${id}`, { method: 'PATCH', body: patchToWire(patch) })

      return fromWire(response.data)
    },

    async remove(id: number): Promise<void> {
      await admin(`/tariffs/${id}`, { method: 'DELETE' })
    }
  }
}
