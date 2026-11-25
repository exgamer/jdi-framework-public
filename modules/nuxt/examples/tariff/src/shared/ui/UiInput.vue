<script setup lang="ts">
// UiInput Kit text input with a visible label and an error bound to the field.
// Author: First Last <name@example.com>
import UiField from './UiField.vue'

const props = withDefaults(defineProps<{
  label: string
  error?: string
  hint?: string
  type?: 'text' | 'email' | 'password'
  inputmode?: 'text' | 'numeric'
  autocomplete?: string
  required?: boolean
  disabled?: boolean
}>(), { type: 'text', inputmode: 'text', autocomplete: 'off', required: false, disabled: false })

const model = defineModel<string>({ required: true })
</script>

<template>
  <UiField
    v-slot="{ id, describedBy, invalid }"
    :label="props.label"
    :error="props.error"
    :hint="props.hint"
  >
    <input
      :id="id"
      v-model="model"
      class="ui-input"
      :type="props.type"
      :inputmode="props.inputmode"
      :autocomplete="props.autocomplete"
      :required="props.required"
      :disabled="props.disabled"
      :aria-invalid="invalid || undefined"
      :aria-describedby="describedBy"
    >
  </UiField>
</template>

<style scoped>
.ui-input {
  min-height: var(--control-height);
  padding: 0 var(--space-3);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: var(--color-text);
  font: inherit;
}

.ui-input:disabled {
  background: var(--color-bg);
  color: var(--color-text-muted);
}

.ui-input[aria-invalid] {
  border-color: var(--color-danger);
}
</style>
