<script setup lang="ts">
// Error page of fatal errors: no access, not found, anything else with a way back.
// Author: First Last <name@example.com>
import type { NuxtError } from '#app'

const props = defineProps<{
  error: NuxtError
}>()

const view = computed(() => {
  switch (props.error.statusCode) {
    case 403:
      return { title: 'No access', text: 'Your account has no permission for this page.' }
    case 404:
      return { title: 'Not found', text: 'The page or record does not exist or was deleted.' }
    default:
      return { title: 'Something went wrong', text: 'Try again in a minute. The error has been reported.' }
  }
})

useSeoMeta({ title: () => view.value.title })
</script>

<template>
  <main class="error-page">
    <h1>{{ view.title }}</h1>
    <p>{{ view.text }}</p>
    <button
      type="button"
      class="error-page__back"
      @click="clearError({ redirect: '/tariffs' })"
    >
      Back to tariffs
    </button>
  </main>
</template>

<style scoped>
.error-page {
  max-width: var(--form-width);
  margin: var(--space-8) auto;
  padding: 0 var(--space-4);
}

.error-page__back {
  min-height: var(--control-height);
  padding: 0 var(--space-4);
  border: none;
  border-radius: var(--radius-md);
  background: var(--color-accent);
  color: var(--color-on-accent);
  font: inherit;
  cursor: pointer;
}
</style>
