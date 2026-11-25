<script setup lang="ts">
// UiLoading Skeleton rows of the final layout while the first load runs.
// Author: First Last <name@example.com>
const props = withDefaults(defineProps<{
  label: string
  rows?: number
}>(), { rows: 5 })
</script>

<template>
  <div
    class="ui-loading"
    role="status"
    aria-busy="true"
  >
    <span class="visually-hidden">{{ props.label }}</span>
    <div
      v-for="row in props.rows"
      :key="row"
      class="ui-loading__row"
      aria-hidden="true"
    />
  </div>
</template>

<style scoped>
.ui-loading {
  display: grid;
  gap: var(--space-2);
}

.ui-loading__row {
  height: var(--control-height);
  border-radius: var(--radius-sm);
  background: var(--color-skeleton);
}
</style>
