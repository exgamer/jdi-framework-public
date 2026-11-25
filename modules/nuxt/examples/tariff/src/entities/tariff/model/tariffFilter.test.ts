import { describe, expect, it } from 'vitest'
import { parseTariffFilter, tariffFilterToQuery } from './tariffFilter'

describe('parseTariffFilter', () => {
  it('reads every parameter', () => {
    expect(parseTariffFilter({ partner_id: '4', page: '3', per_page: '50' })).toEqual({ partnerId: 4, page: 3, perPage: 50 })
  })

  it('replaces wrong values by defaults', () => {
    expect(parseTariffFilter({ partner_id: 'x', page: '0', per_page: '1000' })).toEqual({ partnerId: undefined, page: 1, perPage: 20 })
  })
})

describe('tariffFilterToQuery', () => {
  it('leaves defaults out', () => {
    expect(tariffFilterToQuery({ page: 1, perPage: 20 })).toEqual({})
  })

  it('round-trips through the URL', () => {
    const filter = { partnerId: 9, page: 2, perPage: 50 }

    expect(parseTariffFilter(tariffFilterToQuery(filter))).toEqual(filter)
  })
})
