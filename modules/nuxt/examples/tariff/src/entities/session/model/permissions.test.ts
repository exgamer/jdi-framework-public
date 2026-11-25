import { describe, expect, it } from 'vitest'
import { Permission, hasPermission, knownPermissions } from './permissions'

describe('knownPermissions', () => {
  it('drops names outside the catalog', () => {
    expect(knownPermissions(['parking.admin.tariffs.view', 'parking.admin.*', 'admin'])).toEqual([Permission.TariffsView])
  })
})

describe('hasPermission', () => {
  it('grants a listed permission', () => {
    expect(hasPermission([Permission.TariffsView], Permission.TariffsView)).toBe(true)
  })

  it('denies an unlisted one', () => {
    expect(hasPermission([Permission.TariffsView], Permission.TariffsDelete)).toBe(false)
  })

  it('denies when nothing is required: a page must name its permission', () => {
    expect(hasPermission(Object.values(Permission), undefined)).toBe(false)
  })
})
