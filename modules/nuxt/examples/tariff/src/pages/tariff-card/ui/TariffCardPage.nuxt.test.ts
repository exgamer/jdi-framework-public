import { mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import { describe, expect, it, vi } from 'vitest'
import { useTariffRefresh } from '@entities/tariff'
import TariffCardPage from './TariffCardPage.vue'

const tariffWire = { id: 5, partner_id: 7, name: 'Day', currency: 'KZT', grace_minutes: 15, price: 15_050, is_default: false, is_active: true }

describe('TariffCardPage', () => {
  it('stays on the tariff and shows the change after a refresh', async () => {
    let name = 'Day'
    const unregister = registerEndpoint('/test-api/tariffs/5', () => ({ data: { ...tariffWire, name } }))
    const wrapper = await mountSuspended(TariffCardPage, { props: { id: 5 } })
    await vi.waitFor(() => expect(wrapper.find('h1').text()).toBe('Day'))

    name = 'Night'
    await useTariffRefresh()(5)

    await vi.waitFor(() => expect(wrapper.find('h1').text()).toBe('Night'))
    unregister()
  })
})
