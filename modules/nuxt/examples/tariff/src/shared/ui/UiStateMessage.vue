<script setup lang="ts">
// UiStateMessage Empty, error and no-permission states: why the screen has no data and what to do next (the slot).
// Author: First Last <name@example.com>
const props = defineProps<{
  kind: 'empty' | 'error' | 'forbidden'
  title: string
  text?: string
}>()
</script>

<template>
  <section
    class="ui-state"
    :class="`ui-state--${props.kind}`"
    :role="props.kind === 'error' ? 'alert' : undefined"
  >
    <h2 class="ui-state__title">
      {{ props.title }}
    </h2>
    <p
      v-if="props.text"
      class="ui-state__text"
    >
      {{ props.text }}
    </p>
    <slot />
  </section>
</template>

<style scoped>
.ui-state {
  display: grid;
  justify-items: center;
  gap: var(--space-3);
  padding: var(--space-8) var(--space-4);
  border: var(--border-width) dashed var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  text-align: center;
}

.ui-state__title {
  margin: 0;
  font-size: var(--font-size-lg);
}

.ui-state--error .ui-state__title {
  color: var(--color-danger);
}

.ui-state__text {
  margin: 0;
  color: var(--color-text-muted);
}
</style>
