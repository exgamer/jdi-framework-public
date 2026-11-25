import { describe, expect, it } from 'vitest'
import { positiveIntParam } from './queryParam'

describe('positiveIntParam', () => {
  it.each([
    ['3', 3],
    [['7', '8'], 7]
  ])('parses %j', (value, expected) => {
    expect(positiveIntParam(value, 1)).toBe(expected)
  })

  it.each([undefined, null, '', '0', '-2', '1.5', 'abc', '99999999999999999999'])('falls back on %j', (value) => {
    expect(positiveIntParam(value, 1)).toBe(1)
    expect(positiveIntParam(value, undefined)).toBeUndefined()
  })
})
