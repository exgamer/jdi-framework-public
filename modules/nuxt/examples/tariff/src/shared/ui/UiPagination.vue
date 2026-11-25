<script setup lang="ts">
// UiPagination Previous/next pager with the current position announced.
// Author: First Last <name@example.com>
import UiButton from './UiButton.vue'

const props = defineProps<{
  page: number
  perPage: number
  total: number
}>()

const emit = defineEmits<{
  change: [page: number]
}>()

const pages = computed(() => Math.max(1, Math.ceil(props.total / props.perPage)))
</script>

<template>
  <nav
    class="ui-pagination"
    aria-label="Pagination"
  >
    <UiButton
      :disabled="props.page <= 1"
      @click="emit('change', props.page - 1)"
    >
      Previous
    </UiButton>
    <span aria-live="polite">Page {{ props.page }} of {{ pages }}</span>
    <UiButton
      :disabled="props.page >= pages"
      @click="emit('change', props.page + 1)"
    >
      Next
    </UiButton>
  </nav>
</template>

<style scoped>
.ui-pagination {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-4);
  padding-top: var(--space-4);
}
</style>
