/**
 * tariffStatusLabel Tariff state as text: active or off, and the default mark.
 *
 * Author: First Last <name@example.com>
 */
import type { Tariff } from '../types/tariff'

export function tariffStatusLabel(tariff: Pick<Tariff, 'isActive' | 'isDefault'>): string {
  const state = tariff.isActive ? 'Active' : 'Off'
  return tariff.isDefault ? `${state}, default` : state
}
