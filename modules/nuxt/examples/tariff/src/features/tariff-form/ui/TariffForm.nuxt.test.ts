import { mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import type { VueWrapper } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import TariffForm from './TariffForm.vue'

const tariffWire = { id: 5, partner_id: 7, name: 'Day', currency: 'KZT', grace_minutes: 15, price: 15_050, is_default: false, is_active: true }

function field(wrapper: VueWrapper, label: string) {
  const labelElement = wrapper.findAll('label').find(item => item.text() === label)
  if (!labelElement) {
    throw new Error(`no field labelled ${label}`)
  }

  return wrapper.get(`#${labelElement.attributes('for')}`)
}

async function fillCreateForm(wrapper: VueWrapper) {
  await field(wrapper, 'Partner ID').setValue('7')
  await field(wrapper, 'Name').setValue('Day')
  await field(wrapper, 'Price per hour').setValue('150.50')
}

describe('TariffForm', () => {
  it('checks the form before any request', async () => {
    const create = vi.fn()
    const unregister = registerEndpoint('/test-api/tariffs', { method: 'POST', handler: create })
    const wrapper = await mountSuspended(TariffForm)

    await wrapper.get('form').trigger('submit')

    expect(create).not.toHaveBeenCalled()
    expect(field(wrapper, 'Name').attributes('aria-invalid')).toBe('true')
    expect(wrapper.text()).toContain('Enter a name')
    unregister()
  })

  it('puts server validation errors on their fields', async () => {
    registerEndpoint('/test-api/tariffs', {
      method: 'POST',
      once: true,
      handler: (event) => {
        event.node.res.statusCode = 422

        return { error: { code: 'validation', message: 'Invalid fields', fields: { name: 'Name is taken' } } }
      }
    })
    const wrapper = await mountSuspended(TariffForm)
    await fillCreateForm(wrapper)

    await wrapper.get('form').trigger('submit')

    await vi.waitFor(() => expect(wrapper.text()).toContain('Name is taken'))
    expect(field(wrapper, 'Name').attributes('aria-invalid')).toBe('true')
    expect(wrapper.emitted('saved')).toBeUndefined()
  })

  it('emits saved with the new id', async () => {
    registerEndpoint('/test-api/tariffs', { method: 'POST', handler: () => ({ data: tariffWire }), once: true })
    const wrapper = await mountSuspended(TariffForm)
    await fillCreateForm(wrapper)

    await wrapper.get('form').trigger('submit')

    await vi.waitFor(() => expect(wrapper.emitted('saved')).toEqual([[5]]))
  })

  it('loads the record to edit', async () => {
    registerEndpoint('/test-api/tariffs/5', { method: 'GET', handler: () => ({ data: tariffWire }), once: true })
    const wrapper = await mountSuspended(TariffForm, { props: { id: 5 } })

    await vi.waitFor(() => expect((field(wrapper, 'Name').element as HTMLInputElement).value).toBe('Day'))
    expect(field(wrapper, 'Partner ID').attributes('disabled')).toBeDefined()
  })
})
