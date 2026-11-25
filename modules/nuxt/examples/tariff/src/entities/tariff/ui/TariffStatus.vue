<script setup lang="ts">
// TariffStatus Tariff state as text: active or off, and the default mark.
// Author: First Last <name@example.com>
import type { Tariff } from '../types/tariff'
import { tariffStatusLabel } from '../lib/tariffStatusLabel'

const props = defineProps<{
  tariff: Pick<Tariff, 'isActive' | 'isDefault'>
}>()
</script>

<template>
  <span :class="['tariff-status', { 'tariff-status--off': !props.tariff.isActive }]">
    {{ tariffStatusLabel(props.tariff) }}
  </span>
</template>

<style scoped>
.tariff-status {
  color: var(--color-success);
  font-weight: var(--font-weight-bold);
}

.tariff-status--off {
  color: var(--color-text-muted);
}
</style>
