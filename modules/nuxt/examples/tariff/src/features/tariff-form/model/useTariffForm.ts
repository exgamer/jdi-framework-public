import type { MaybeRefOrGetter } from 'vue'
import { useTariffApi, useTariffRefresh } from '@entities/tariff'
import { ApiError } from '@shared/api/ApiError'
import { reportError } from '@shared/lib/reportError'
import type { TariffFormField, TariffFormValues } from './tariffFormSchema'
import { createDefaults, fieldErrorsFromServer, firstFieldErrors, tariffEditSchema, tariffFormSchema, toCreate, toPatch, valuesFromTariff } from './tariffFormSchema'

const GENERIC_ERROR = 'Could not save the tariff. Try again.'

/**
 * useTariffForm Create or edit a tariff: loads the record for an id, validates, saves once at a time, maps server errors to fields.
 *
 * Author: First Last <name@example.com>
 */
export function useTariffForm(id: MaybeRefOrGetter<number | undefined>, onSaved: (id: number) => void) {
  const api = useTariffApi()
  const refreshTariffs = useTariffRefresh()
  const values = ref<TariffFormValues>(createDefaults())
  const errors = ref<Partial<Record<TariffFormField, string>>>({})
  const formError = ref<string | null>(null)
  const loading = ref(false)
  const busy = ref(false)

  async function load(tariffId: number | undefined): Promise<void> {
    values.value = createDefaults()
    errors.value = {}
    formError.value = null
    if (tariffId === undefined) {
      return
    }

    loading.value = true
    try {
      values.value = valuesFromTariff(await api.get(tariffId))
    } catch (error) {
      formError.value = 'Could not load the tariff.'
      reportError(error, { source: 'tariff-form', info: 'load' })
    } finally {
      loading.value = false
    }
  }

  watch(() => toValue(id), load, { immediate: true })

  async function save(tariffId: number | undefined): Promise<number | null> {
    if (tariffId === undefined) {
      const parsed = tariffFormSchema.safeParse(values.value)
      if (!parsed.success) {
        errors.value = firstFieldErrors(parsed.error)

        return null
      }

      return (await api.create(toCreate(parsed.data))).id
    }

    const parsed = tariffEditSchema.safeParse(values.value)
    if (!parsed.success) {
      errors.value = firstFieldErrors(parsed.error)

      return null
    }

    return (await api.update(tariffId, toPatch(parsed.data))).id
  }

  async function submit(): Promise<void> {
    if (busy.value) {
      return
    }

    busy.value = true
    errors.value = {}
    formError.value = null
    try {
      const savedId = await save(toValue(id))
      if (savedId === null) {
        return
      }

      await refreshTariffs(savedId)
      onSaved(savedId)
    } catch (error) {
      if (error instanceof ApiError && error.isValidation) {
        const { byField, rest } = fieldErrorsFromServer(error.fields)
        errors.value = byField
        formError.value = rest.join(' ') || null

        return
      }

      formError.value = GENERIC_ERROR
      reportError(error, { source: 'tariff-form', info: 'submit' })
    } finally {
      busy.value = false
    }
  }

  return { values, errors, formError, loading, busy, submit }
}
