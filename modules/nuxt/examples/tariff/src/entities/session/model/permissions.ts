/**
 * Permission The permission catalog of the app: names as the admin API grants them.
 * A page states the one it needs; anything not in this catalog is never granted.
 *
 * Author: First Last <name@example.com>
 */
export const Permission = {
  TariffsView: 'parking.admin.tariffs.view',
  TariffsCreate: 'parking.admin.tariffs.create',
  TariffsUpdate: 'parking.admin.tariffs.update',
  TariffsDelete: 'parking.admin.tariffs.delete'
} as const

export type Permission = typeof Permission[keyof typeof Permission]

const KNOWN = new Set<string>(Object.values(Permission))

// knownPermissions Names from the server reduced to the catalog: an unknown or misspelled name grants nothing
export function knownPermissions(names: readonly string[]): Permission[] {
  return names.filter((name): name is Permission => KNOWN.has(name))
}

export function hasPermission(granted: readonly Permission[], required: Permission | undefined): boolean {
  return required !== undefined && granted.includes(required)
}
