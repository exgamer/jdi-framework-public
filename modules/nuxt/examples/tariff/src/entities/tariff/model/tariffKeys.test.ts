import { describe, expect, it } from 'vitest'
import { isTariffListKey, tariffKey, tariffListKey } from './tariffKeys'

describe('tariffListKey', () => {
  it('differs for every filter parameter', () => {
    const base = { page: 1, perPage: 20 }
    const keys = new Set([
      tariffListKey(base),
      tariffListKey({ ...base, partnerId: 3 }),
      tariffListKey({ ...base, page: 2 }),
      tariffListKey({ ...base, perPage: 50 })
    ])

    expect(keys.size).toBe(4)
  })

  it('is told apart from an item key', () => {
    expect(isTariffListKey(tariffListKey({ page: 1, perPage: 20 }))).toBe(true)
    expect(isTariffListKey(tariffKey(1))).toBe(false)
  })
})
