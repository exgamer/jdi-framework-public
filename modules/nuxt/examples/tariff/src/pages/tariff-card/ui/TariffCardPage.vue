<script setup lang="ts">
// TariffCardPage One tariff with its actions; a missing tariff is the 404 page.
// Author: First Last <name@example.com>
import { DeleteTariffButton } from '@features/delete-tariff'
import { Permission, useSession } from '@entities/session'
import { TariffStatus, formatPrice, useTariff } from '@entities/tariff'
import UiButton from '@shared/ui/UiButton.vue'
import UiLoading from '@shared/ui/UiLoading.vue'
import UiStateMessage from '@shared/ui/UiStateMessage.vue'

const props = defineProps<{
  id: number
}>()

const { can } = useSession()
const { data: tariff, error, refresh } = useTariff(() => props.id)

watch(error, (failure) => {
  if (failure?.statusCode === 404) {
    showError(createError({ statusCode: 404, statusMessage: 'Tariff not found', fatal: true }))
  }
}, { immediate: true })
</script>

<template>
  <UiStateMessage
    v-if="error?.statusCode === 403"
    kind="forbidden"
    title="No access to this tariff"
  />
  <UiStateMessage
    v-else-if="error"
    kind="error"
    title="The tariff did not load"
  >
    <UiButton @click="refresh()">
      Retry
    </UiButton>
  </UiStateMessage>
  <UiLoading
    v-else-if="!tariff"
    label="Loading the tariff"
    :rows="4"
  />
  <article
    v-else
    class="tariff-card"
  >
    <h1>{{ tariff.name }}</h1>
    <dl class="tariff-card__fields">
      <dt>Partner</dt>
      <dd>{{ tariff.partnerId }}</dd>
      <dt>Price per hour</dt>
      <dd>{{ formatPrice(tariff.price, tariff.currency) }}</dd>
      <dt>Grace time</dt>
      <dd>{{ tariff.graceMinutes ? `${tariff.graceMinutes} min` : 'None' }}</dd>
      <dt>Status</dt>
      <dd><TariffStatus :tariff="tariff" /></dd>
    </dl>
    <div class="tariff-card__actions">
      <NuxtLink
        v-if="can(Permission.TariffsUpdate)"
        :to="`/tariffs/${tariff.id}/edit`"
      >
        Edit
      </NuxtLink>
      <DeleteTariffButton
        v-if="can(Permission.TariffsDelete)"
        :id="tariff.id"
        :name="tariff.name"
        @deleted="navigateTo('/tariffs')"
      />
    </div>
  </article>
</template>

<style scoped>
.tariff-card__fields {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--space-2) var(--space-6);
  margin: 0 0 var(--space-6);
}

.tariff-card__fields dt {
  color: var(--color-text-muted);
}

.tariff-card__fields dd {
  margin: 0;
}

.tariff-card__actions {
  display: flex;
  align-items: center;
  gap: var(--space-4);
}
</style>
