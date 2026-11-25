import { describe, expect, it } from 'vitest'
import { csrfMatches } from './session'

describe('csrfMatches', () => {
  it('accepts the same value', () => {
    expect(csrfMatches('3f2a', '3f2a')).toBe(true)
  })

  it.each([
    ['3f2a', '3f2b'],
    ['3f2a', '3f2a0'],
    [undefined, '3f2a'],
    ['3f2a', undefined],
    ['', '']
  ])('rejects %j against %j', (header, cookie) => {
    expect(csrfMatches(header, cookie)).toBe(false)
  })
})
