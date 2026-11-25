import type { TariffFilter } from '../types/tariff'

const LIST_PREFIX = 'tariffs:list:'

// Data keys of tariff requests: every request parameter is part of the key

export function tariffListKey(filter: TariffFilter): string {
  return `${LIST_PREFIX}${filter.partnerId ?? 'all'}:${filter.page}:${filter.perPage}`
}

export function tariffKey(id: number): string {
  return `tariffs:item:${id}`
}

export function isTariffListKey(key: string): boolean {
  return key.startsWith(LIST_PREFIX)
}
