<script setup lang="ts">
// TariffListPage Tariff list screen: the filter is read from and written to the URL, so reload and links keep the view.
// Author: First Last <name@example.com>
import { TariffTable } from '@widgets/tariff-table'
import type { TariffFilter } from '@entities/tariff'
import { parseTariffFilter, tariffFilterToQuery } from '@entities/tariff'

const route = useRoute()
const router = useRouter()
const filter = computed(() => parseTariffFilter(route.query))

function changeFilter(next: TariffFilter): void {
  router.push({ query: tariffFilterToQuery(next) })
}
</script>

<template>
  <h1>Tariffs</h1>
  <TariffTable
    :filter="filter"
    @change-filter="changeFilter"
  />
</template>
