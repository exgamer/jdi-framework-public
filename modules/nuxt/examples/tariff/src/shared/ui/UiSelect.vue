<script setup lang="ts" generic="T extends string">
// UiSelect Kit native select over a fixed option list.
// Author: First Last <name@example.com>
import UiField from './UiField.vue'

const props = defineProps<{
  label: string
  options: readonly T[]
  error?: string
  disabled?: boolean
}>()

const model = defineModel<T>({ required: true })
</script>

<template>
  <UiField
    v-slot="{ id, describedBy, invalid }"
    :label="props.label"
    :error="props.error"
  >
    <select
      :id="id"
      v-model="model"
      class="ui-select"
      :disabled="props.disabled"
      :aria-invalid="invalid || undefined"
      :aria-describedby="describedBy"
    >
      <option
        v-for="option in props.options"
        :key="option"
        :value="option"
      >
        {{ option }}
      </option>
    </select>
  </UiField>
</template>

<style scoped>
.ui-select {
  min-height: var(--control-height);
  padding: 0 var(--space-3);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: var(--color-text);
  font: inherit;
}
</style>
