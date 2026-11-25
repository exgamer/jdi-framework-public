<script setup lang="ts">
// TariffEditPage Create (no id) and edit screens around the tariff form; after saving opens the tariff card.
// Author: First Last <name@example.com>
import { TariffForm } from '@features/tariff-form'

const props = defineProps<{
  id?: number
}>()

function close(savedId?: number): void {
  const target = savedId ?? props.id
  navigateTo(target === undefined ? '/tariffs' : `/tariffs/${target}`)
}
</script>

<template>
  <h1>{{ props.id === undefined ? 'New tariff' : 'Edit tariff' }}</h1>
  <TariffForm
    :id="props.id"
    @saved="close"
    @cancelled="close()"
  />
</template>
