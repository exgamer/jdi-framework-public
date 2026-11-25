import type { LocationQuery } from 'vue-router'
import { positiveIntParam } from '@shared/lib/queryParam'
import type { TariffFilter } from '../types/tariff'

export const PER_PAGE_OPTIONS = [20, 50] as const
const DEFAULT_PER_PAGE = PER_PAGE_OPTIONS[0]

/**
 * parseTariffFilter The list filter from the URL query: each value parsed, a wrong one replaced by its default.
 *
 * Author: First Last <name@example.com>
 */
export function parseTariffFilter(query: LocationQuery): TariffFilter {
  const perPage = positiveIntParam(query.per_page, DEFAULT_PER_PAGE)

  return {
    partnerId: positiveIntParam(query.partner_id, undefined),
    page: positiveIntParam(query.page, 1),
    perPage: (PER_PAGE_OPTIONS as readonly number[]).includes(perPage) ? perPage : DEFAULT_PER_PAGE
  }
}

// tariffFilterToQuery Default values are left out so the plain list has a clean URL
export function tariffFilterToQuery(filter: TariffFilter): Record<string, string> {
  const query: Record<string, string> = {}
  if (filter.partnerId !== undefined) {
    query.partner_id = String(filter.partnerId)
  }
  if (filter.page > 1) {
    query.page = String(filter.page)
  }
  if (filter.perPage !== DEFAULT_PER_PAGE) {
    query.per_page = String(filter.perPage)
  }

  return query
}
