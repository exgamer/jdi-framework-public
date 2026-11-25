<script setup lang="ts">
// TariffForm Creates a tariff (no id) or edits one; the page decides where to go after `saved` or `cancelled`.
// Author: First Last <name@example.com>
import { CURRENCIES } from '@entities/tariff'
import UiButton from '@shared/ui/UiButton.vue'
import UiInput from '@shared/ui/UiInput.vue'
import UiLoading from '@shared/ui/UiLoading.vue'
import UiSelect from '@shared/ui/UiSelect.vue'
import { useTariffForm } from '../model/useTariffForm'

const props = defineProps<{
  id?: number
}>()

const emit = defineEmits<{
  saved: [id: number]
  cancelled: []
}>()

const { values, errors, formError, loading, busy, submit } = useTariffForm(() => props.id, id => emit('saved', id))
const editing = computed(() => props.id !== undefined)
</script>

<template>
  <UiLoading
    v-if="loading"
    label="Loading the tariff"
    :rows="4"
  />
  <form
    v-else
    class="tariff-form"
    novalidate
    @submit.prevent="submit"
  >
    <p
      v-if="formError"
      class="tariff-form__error"
      role="alert"
    >
      {{ formError }}
    </p>
    <UiInput
      v-model="values.partnerId"
      label="Partner ID"
      inputmode="numeric"
      :error="errors.partnerId"
      :hint="editing ? 'Set when the tariff is created' : undefined"
      :required="!editing"
      :disabled="editing"
    />
    <UiInput
      v-model="values.name"
      label="Name"
      :error="errors.name"
      required
    />
    <UiSelect
      v-model="values.currency"
      label="Currency"
      :options="CURRENCIES"
      :error="errors.currency"
      :disabled="editing"
    />
    <UiInput
      v-model="values.price"
      label="Price per hour"
      inputmode="numeric"
      :error="errors.price"
      :disabled="editing"
      :required="!editing"
    />
    <UiInput
      v-model="values.graceMinutes"
      label="Grace time, minutes"
      inputmode="numeric"
      hint="Extra time to leave after payment; 0 — none"
      :error="errors.graceMinutes"
    />
    <div class="tariff-form__actions">
      <UiButton
        type="submit"
        variant="primary"
        :busy="busy"
      >
        {{ editing ? 'Save' : 'Create' }}
      </UiButton>
      <UiButton
        :disabled="busy"
        @click="emit('cancelled')"
      >
        Cancel
      </UiButton>
    </div>
  </form>
</template>

<style scoped>
.tariff-form {
  display: grid;
  gap: var(--space-4);
  max-width: var(--form-width);
}

.tariff-form__error {
  margin: 0;
  padding: var(--space-3);
  border: var(--border-width) solid var(--color-danger);
  border-radius: var(--radius-md);
  color: var(--color-danger);
}

.tariff-form__actions {
  display: flex;
  gap: var(--space-3);
}
</style>
