<script setup lang="ts">
// DeleteTariffButton Deletes one tariff after confirmation; its own busy flag, so other rows stay usable.
// Author: First Last <name@example.com>
import { useTariffApi, useTariffRefresh } from '@entities/tariff'
import { ApiError } from '@shared/api/ApiError'
import { reportError } from '@shared/lib/reportError'
import UiButton from '@shared/ui/UiButton.vue'

const props = defineProps<{
  id: number
  name: string
}>()

const emit = defineEmits<{
  deleted: [id: number]
}>()

const api = useTariffApi()
const refreshTariffs = useTariffRefresh()
const busy = ref(false)
const failure = ref<string | null>(null)

async function remove(): Promise<void> {
  if (busy.value || !window.confirm(`Delete tariff "${props.name}"?`)) {
    return
  }

  busy.value = true
  failure.value = null
  try {
    await api.remove(props.id)
    // emitted first: dropping the tariff unmounts a card showing it, and an unmounted component's emit is lost
    emit('deleted', props.id)
    await refreshTariffs(props.id, 'removed')
  } catch (error) {
    failure.value = error instanceof ApiError && error.statusCode === 403
      ? 'No permission to delete'
      : 'Could not delete. Try again.'
    reportError(error, { source: 'delete-tariff' })
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <UiButton
    variant="danger"
    :busy="busy"
    :aria-label="`Delete ${props.name}`"
    @click="remove"
  >
    Delete
  </UiButton>
  <span
    v-if="failure"
    class="delete-tariff__error"
    role="alert"
  >{{ failure }}</span>
</template>

<style scoped>
.delete-tariff__error {
  margin-left: var(--space-2);
  color: var(--color-danger);
  font-size: var(--font-size-sm);
}
</style>
