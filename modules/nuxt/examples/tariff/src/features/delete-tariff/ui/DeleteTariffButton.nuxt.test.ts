import { mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import { afterEach, describe, expect, it, vi } from 'vitest'
import DeleteTariffButton from './DeleteTariffButton.vue'

const props = { id: 5, name: 'Day' }

// The test DOM has no confirm dialog: the answer is set per test, the original put back after it
const originalConfirm = window.confirm

function answerConfirm(answer: boolean): void {
  window.confirm = vi.fn(() => answer)
}

describe('DeleteTariffButton', () => {
  afterEach(() => {
    window.confirm = originalConfirm
  })

  it('sends nothing when the confirmation is declined', async () => {
    answerConfirm(false)
    const remove = vi.fn()
    const unregister = registerEndpoint('/test-api/tariffs/5', { method: 'DELETE', handler: remove })
    const wrapper = await mountSuspended(DeleteTariffButton, { props })

    await wrapper.get('button').trigger('click')

    expect(remove).not.toHaveBeenCalled()
    unregister()
  })

  it('sends one request for repeated clicks and emits deleted', async () => {
    answerConfirm(true)
    const remove = vi.fn(() => null)
    const unregister = registerEndpoint('/test-api/tariffs/5', { method: 'DELETE', handler: remove })
    const wrapper = await mountSuspended(DeleteTariffButton, { props })

    await wrapper.get('button').trigger('click')
    await wrapper.get('button').trigger('click')

    await vi.waitFor(() => expect(wrapper.emitted('deleted')).toEqual([[5]]))
    expect(remove).toHaveBeenCalledTimes(1)
    unregister()
  })

  it('shows a refusal next to the action', async () => {
    answerConfirm(true)
    registerEndpoint('/test-api/tariffs/5', {
      method: 'DELETE',
      once: true,
      handler: (event) => {
        event.node.res.statusCode = 403

        return { error: { code: 'forbidden', message: 'No permission' } }
      }
    })
    const wrapper = await mountSuspended(DeleteTariffButton, { props })

    await wrapper.get('button').trigger('click')

    await vi.waitFor(() => expect(wrapper.get('[role="alert"]').text()).toBe('No permission to delete'))
    expect(wrapper.emitted('deleted')).toBeUndefined()
  })
})
