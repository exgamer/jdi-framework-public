import { describe, expect, it } from 'vitest'
import { createDefaults, fieldErrorsFromServer, firstFieldErrors, tariffEditSchema, tariffFormSchema, toCreate, valuesFromTariff } from './tariffFormSchema'

const valid = { partnerId: '7', name: ' Day ', currency: 'KZT', graceMinutes: '15', price: '150.50' } as const

describe('tariffFormSchema', () => {
  it('maps input strings to API values', () => {
    const parsed = tariffFormSchema.parse(valid)

    expect(toCreate(parsed)).toEqual({ partnerId: 7, name: 'Day', currency: 'KZT', graceMinutes: 15, price: 15_050 })
  })

  it('rejects the defaults with a message per required field', () => {
    const result = tariffFormSchema.safeParse(createDefaults())

    expect(result.success).toBe(false)
    expect(Object.keys(firstFieldErrors(result.error!)).sort()).toEqual(['name', 'partnerId', 'price'])
  })

  it.each([
    ['partnerId', '0'],
    ['partnerId', '07'],
    ['graceMinutes', '1441'],
    ['graceMinutes', '-1'],
    ['price', '0'],
    ['price', '1.555'],
    ['price', '1000001'],
    ['name', 'x'.repeat(256)]
  ])('rejects %s = %s', (field, value) => {
    const result = tariffFormSchema.safeParse({ ...valid, [field]: value })

    expect(firstFieldErrors(result.error!)).toHaveProperty(field)
  })
})

describe('tariffEditSchema', () => {
  it('keeps only editable fields with the same rules', () => {
    expect(tariffEditSchema.parse(valid)).toEqual({ name: 'Day', graceMinutes: 15 })
    expect(tariffEditSchema.safeParse({ ...valid, name: '' }).success).toBe(false)
  })
})

describe('valuesFromTariff', () => {
  it('round-trips a tariff through the form', () => {
    const tariff = { id: 1, partnerId: 7, name: 'Day', currency: 'USD', graceMinutes: 15, price: 15_050, isDefault: false, isActive: true } as const

    expect(toCreate(tariffFormSchema.parse(valuesFromTariff(tariff)))).toEqual({ partnerId: 7, name: 'Day', currency: 'USD', graceMinutes: 15, price: 15_050 })
  })
})

describe('fieldErrorsFromServer', () => {
  it('puts API field messages on form fields', () => {
    expect(fieldErrorsFromServer({ grace_minutes: 'too long', ids: 'unknown' })).toEqual({
      byField: { graceMinutes: 'too long' },
      rest: ['unknown']
    })
  })
})
