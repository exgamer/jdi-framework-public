import { describe, expect, it } from 'vitest'
import { tariffStatusLabel } from './tariffStatusLabel'

describe('tariffStatusLabel', () => {
  it('shows an active tariff', () => {
    expect(tariffStatusLabel({ isActive: true, isDefault: false })).toBe('Active')
  })

  it('shows an inactive tariff', () => {
    expect(tariffStatusLabel({ isActive: false, isDefault: false })).toBe('Off')
  })

  it('adds the default mark', () => {
    expect(tariffStatusLabel({ isActive: true, isDefault: true })).toBe('Active, default')
  })
})
