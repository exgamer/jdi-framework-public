import type { LocationQueryValue } from 'vue-router'

type QueryValue = LocationQueryValue | LocationQueryValue[] | undefined

/**
 * positiveIntParam A route query value as a positive integer; anything else — the fallback.
 *
 * Author: First Last <name@example.com>
 */
export function positiveIntParam<T extends number | undefined>(value: QueryValue, fallback: T): number | T {
  const raw = Array.isArray(value) ? value[0] : value
  if (!raw || !/^\d+$/.test(raw)) {
    return fallback
  }

  const parsed = Number(raw)

  return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : fallback
}
