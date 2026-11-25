<script setup lang="ts">
// UiButton Kit button: variants by prop, busy state blocks repeated clicks and announces progress.
// Author: First Last <name@example.com>
const props = withDefaults(defineProps<{
  variant?: 'primary' | 'secondary' | 'danger'
  type?: 'button' | 'submit'
  busy?: boolean
  disabled?: boolean
}>(), { variant: 'secondary', type: 'button', busy: false, disabled: false })

const blocked = computed(() => props.disabled || props.busy)
</script>

<template>
  <button
    :type="props.type"
    :class="['ui-button', `ui-button--${props.variant}`]"
    :disabled="blocked"
    :aria-busy="props.busy || undefined"
  >
    <span
      v-if="props.busy"
      class="ui-button__spinner"
      aria-hidden="true"
    />
    <slot />
  </button>
</template>

<style scoped>
.ui-button {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-height: var(--control-height);
  padding: 0 var(--space-4);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: var(--color-text);
  font: inherit;
  cursor: pointer;
  transition: background var(--duration-fast);
}

.ui-button:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.ui-button--primary {
  border-color: var(--color-accent);
  background: var(--color-accent);
  color: var(--color-on-accent);
}

.ui-button--primary:hover:not(:disabled) {
  background: var(--color-accent-hover);
}

.ui-button--danger {
  border-color: var(--color-danger);
  background: var(--color-danger);
  color: var(--color-on-danger);
}

.ui-button__spinner {
  width: var(--space-4);
  height: var(--space-4);
  border: var(--border-width-strong) solid currentcolor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .ui-button__spinner {
    animation: none;
  }
}
</style>
