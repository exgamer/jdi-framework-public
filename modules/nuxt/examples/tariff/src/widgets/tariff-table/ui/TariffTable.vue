<script setup lang="ts">
// TariffTable Tariff list with the partner filter, pages, row actions and every screen state; the filter lives in the page URL.
// Author: First Last <name@example.com>
import { DeleteTariffButton } from '@features/delete-tariff'
import { Permission, useSession } from '@entities/session'
import type { TariffFilter } from '@entities/tariff'
import { TariffStatus, formatPrice, useTariffList } from '@entities/tariff'
import { positiveIntParam } from '@shared/lib/queryParam'
import UiButton from '@shared/ui/UiButton.vue'
import UiInput from '@shared/ui/UiInput.vue'
import UiLoading from '@shared/ui/UiLoading.vue'
import UiPagination from '@shared/ui/UiPagination.vue'
import UiStateMessage from '@shared/ui/UiStateMessage.vue'
import UiTable from '@shared/ui/UiTable.vue'
import type { UiTableColumn } from '@shared/ui/UiTableColumn'

const props = defineProps<{
  filter: TariffFilter
}>()

const emit = defineEmits<{
  changeFilter: [filter: TariffFilter]
}>()

const COLUMNS: UiTableColumn[] = [
  { key: 'name', label: 'Name' },
  { key: 'partnerId', label: 'Partner', align: 'end' },
  { key: 'price', label: 'Price per hour', align: 'end' },
  { key: 'status', label: 'Status' },
  { key: 'actions', label: 'Actions', align: 'end' }
]

const { can } = useSession()
const { data, status, error, refresh } = useTariffList(() => props.filter)
const partnerInput = ref(props.filter.partnerId?.toString() ?? '')
watch(() => props.filter.partnerId, (partnerId) => {
  partnerInput.value = partnerId?.toString() ?? ''
})

const forbidden = computed(() => error.value?.statusCode === 403)
const filtered = computed(() => props.filter.partnerId !== undefined)
const empty = computed(() => data.value?.items.length === 0)

function applyPartner(): void {
  emit('changeFilter', { ...props.filter, partnerId: positiveIntParam(partnerInput.value, undefined), page: 1 })
}

function resetFilter(): void {
  emit('changeFilter', { ...props.filter, partnerId: undefined, page: 1 })
}
</script>

<template>
  <form
    class="tariff-table__filter"
    role="search"
    @submit.prevent="applyPartner"
  >
    <UiInput
      v-model="partnerInput"
      label="Partner ID"
      inputmode="numeric"
    />
    <UiButton type="submit">
      Apply
    </UiButton>
    <NuxtLink
      v-if="can(Permission.TariffsCreate)"
      class="tariff-table__create"
      to="/tariffs/new"
    >
      New tariff
    </NuxtLink>
  </form>

  <UiStateMessage
    v-if="forbidden"
    kind="forbidden"
    title="No access to tariffs"
    text="Ask an administrator for the tariff view permission."
  />
  <UiStateMessage
    v-else-if="error"
    kind="error"
    title="Tariffs did not load"
    text="Check the connection and try again."
  >
    <UiButton @click="refresh()">
      Retry
    </UiButton>
  </UiStateMessage>
  <UiLoading
    v-else-if="!data"
    label="Loading tariffs"
  />
  <template v-else-if="empty">
    <UiStateMessage
      v-if="filtered"
      kind="empty"
      title="Nothing found"
      text="No tariffs of this partner."
    >
      <UiButton @click="resetFilter">
        Reset filter
      </UiButton>
    </UiStateMessage>
    <UiStateMessage
      v-else
      kind="empty"
      title="No tariffs yet"
    />
  </template>
  <template v-else>
    <UiTable
      caption="Tariffs"
      :columns="COLUMNS"
      :rows="data.items"
      :busy="status === 'pending'"
    >
      <template #cell-name="{ row }">
        <NuxtLink :to="`/tariffs/${row.id}`">
          {{ row.name }}
        </NuxtLink>
      </template>
      <template #cell-price="{ row }">
        {{ formatPrice(row.price, row.currency) }}
      </template>
      <template #cell-status="{ row }">
        <TariffStatus :tariff="row" />
      </template>
      <template #cell-actions="{ row }">
        <DeleteTariffButton
          v-if="can(Permission.TariffsDelete)"
          :id="row.id"
          :name="row.name"
        />
      </template>
    </UiTable>
    <UiPagination
      :page="data.page"
      :per-page="data.perPage"
      :total="data.total"
      @change="page => emit('changeFilter', { ...props.filter, page })"
    />
  </template>
</template>

<style scoped>
.tariff-table__filter {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}

.tariff-table__create {
  margin-left: auto;
  padding: var(--space-2) var(--space-4);
  border-radius: var(--radius-md);
  background: var(--color-accent);
  color: var(--color-on-accent);
  text-decoration: none;
}
</style>
