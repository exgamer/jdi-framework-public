import { describe, expect, it } from 'vitest'
import { formatPrice } from './formatPrice'

describe('formatPrice', () => {
  it('formats minor units as the currency amount', () => {
    expect(formatPrice(12_550, 'USD')).toBe('$125.50')
  })

  it('keeps zero', () => {
    expect(formatPrice(0, 'USD')).toBe('$0.00')
  })
})
