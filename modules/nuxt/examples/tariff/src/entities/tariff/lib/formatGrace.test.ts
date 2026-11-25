import { describe, expect, it } from 'vitest'
import { formatGrace } from './formatGrace'

describe('formatGrace', () => {
  it('shows minutes', () => {
    expect(formatGrace(15)).toBe('15 min')
  })

  it('shows none for zero', () => {
    expect(formatGrace(0)).toBe('None')
  })
})
