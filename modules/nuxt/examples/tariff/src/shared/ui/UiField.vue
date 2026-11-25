<script setup lang="ts">
// UiField Label, hint and error around one control, linked by ids for screen readers.
// Author: First Last <name@example.com>
const props = defineProps<{
  label: string
  error?: string
  hint?: string
}>()

const id = useId()
const describedBy = computed(() => [props.error && `${id}-error`, props.hint && `${id}-hint`].filter(Boolean).join(' ') || undefined)
</script>

<template>
  <div class="ui-field">
    <label
      class="ui-field__label"
      :for="id"
    >{{ props.label }}</label>
    <slot
      :id="id"
      :described-by="describedBy"
      :invalid="Boolean(props.error)"
    />
    <p
      v-if="props.hint"
      :id="`${id}-hint`"
      class="ui-field__hint"
    >
      {{ props.hint }}
    </p>
    <p
      v-if="props.error"
      :id="`${id}-error`"
      class="ui-field__error"
    >
      {{ props.error }}
    </p>
  </div>
</template>

<style scoped>
.ui-field {
  display: grid;
  gap: var(--space-1);
}

.ui-field__label {
  font-weight: var(--font-weight-bold);
}

.ui-field__hint,
.ui-field__error {
  margin: 0;
  font-size: var(--font-size-sm);
}

.ui-field__hint {
  color: var(--color-text-muted);
}

.ui-field__error {
  color: var(--color-danger);
}
</style>
