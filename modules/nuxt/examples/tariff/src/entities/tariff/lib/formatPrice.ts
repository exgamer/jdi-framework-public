import type { Currency } from '../types/tariff'

const MINOR_UNITS = 100

/**
 * formatPrice A price in minor units as a localized currency amount.
 *
 * Author: First Last <name@example.com>
 */
export function formatPrice(price: number, currency: Currency, locale = 'en'): string {
  return new Intl.NumberFormat(locale, { style: 'currency', currency }).format(price / MINOR_UNITS)
}
