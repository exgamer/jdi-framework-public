export const CURRENCIES = ['KZT', 'RUB', 'USD'] as const

export type Currency = typeof CURRENCIES[number]

/**
 * Tariff A partner's parking tariff; `isDefault` and `isActive` change only through the API's transitions.
 *
 * Author: First Last <name@example.com>
 */
export interface Tariff {
  id: number
  partnerId: number
  name: string
  currency: Currency
  // graceMinutes Extra time to leave after payment, minutes; 0 — none
  graceMinutes: number
  // price Price of an hour in minor currency units (tiyn for KZT)
  price: number
  isDefault: boolean
  isActive: boolean
}

export interface TariffPage {
  items: Tariff[]
  page: number
  perPage: number
  total: number
}

export interface TariffFilter {
  // partnerId undefined — all partners the admin may see
  partnerId?: number
  page: number
  perPage: number
}

export interface TariffCreate {
  partnerId: number
  name: string
  currency: Currency
  graceMinutes: number
  price: number
}

// TariffPatch A field left undefined is not changed
export interface TariffPatch {
  name?: string
  graceMinutes?: number
}
