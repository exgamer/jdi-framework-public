import { z } from 'zod'
import type { Tariff, TariffCreate, TariffPatch } from '@entities/tariff'
import { CURRENCIES } from '@entities/tariff'

// Limits of the admin API; the server checks them again
const MAX_NAME_LENGTH = 255
const MAX_GRACE_MINUTES = 1440
const MAX_PRICE_MINOR = 100_000_000
const MINOR_UNITS = 100

/**
 * tariffFormSchema Rules of the tariff form: input strings in, API values out; edit reuses the same field rules.
 *
 * Author: First Last <name@example.com>
 */
export const tariffFormSchema = z.object({
  partnerId: z.string().regex(/^[1-9]\d*$/, 'Enter a partner ID').transform(Number),
  name: z.string().trim().min(1, 'Enter a name').max(MAX_NAME_LENGTH, `Up to ${MAX_NAME_LENGTH} characters`),
  currency: z.enum(CURRENCIES),
  graceMinutes: z.string()
    .regex(/^\d+$/, 'Whole minutes')
    .transform(Number)
    .pipe(z.number().max(MAX_GRACE_MINUTES, `At most ${MAX_GRACE_MINUTES} minutes`)),
  price: z.string()
    .regex(/^\d+(\.\d{1,2})?$/, 'An amount like 150 or 150.50')
    .transform(value => Math.round(Number(value) * MINOR_UNITS))
    .pipe(z.number().min(1, 'Above zero').max(MAX_PRICE_MINOR, 'Too large'))
})

// The API changes only the name and the grace time of an existing tariff
export const tariffEditSchema = tariffFormSchema.pick({ name: true, graceMinutes: true })

export type TariffFormValues = z.input<typeof tariffFormSchema>
export type TariffFormField = keyof TariffFormValues

export function createDefaults(): TariffFormValues {
  return { partnerId: '', name: '', currency: 'KZT', graceMinutes: '0', price: '' }
}

export function valuesFromTariff(tariff: Tariff): TariffFormValues {
  return {
    partnerId: String(tariff.partnerId),
    name: tariff.name,
    currency: tariff.currency,
    graceMinutes: String(tariff.graceMinutes),
    price: (tariff.price / MINOR_UNITS).toFixed(2)
  }
}

export function toCreate(values: z.output<typeof tariffFormSchema>): TariffCreate {
  return { ...values }
}

export function toPatch(values: z.output<typeof tariffEditSchema>): TariffPatch {
  return { name: values.name, graceMinutes: values.graceMinutes }
}

// firstFieldErrors The first message of each invalid field, as the form shows one at a time
export function firstFieldErrors(error: z.ZodError): Partial<Record<TariffFormField, string>> {
  const errors: Partial<Record<TariffFormField, string>> = {}
  for (const [field, messages] of Object.entries(z.flattenError(error).fieldErrors) as [TariffFormField, string[] | undefined][]) {
    if (messages?.[0]) {
      errors[field] = messages[0]
    }
  }

  return errors
}

const SERVER_FIELDS: Record<string, TariffFormField> = {
  partner_id: 'partnerId',
  name: 'name',
  currency: 'currency',
  grace_minutes: 'graceMinutes',
  price: 'price'
}

// fieldErrorsFromServer API field names mapped to form fields; a field the form lacks — into `rest` for the form message
export function fieldErrorsFromServer(fields: Record<string, string>) {
  const byField: Partial<Record<TariffFormField, string>> = {}
  const rest: string[] = []
  for (const [name, message] of Object.entries(fields)) {
    const field = SERVER_FIELDS[name]
    if (!field) {
      rest.push(message)
      continue
    }

    byField[field] = message
  }

  return { byField, rest }
}
