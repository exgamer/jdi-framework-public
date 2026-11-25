<script setup lang="ts">
import { Permission } from '@entities/session'
import { TariffEditPage } from '@pages/tariff-edit'
import { positiveIntParam } from '@shared/lib/queryParam'

defineOptions({ name: 'TariffEditRoute' })
definePageMeta({ permission: Permission.TariffsUpdate })
useSeoMeta({ title: 'Edit tariff', description: 'Edit a partner tariff' })

const route = useRoute()
const id = positiveIntParam(route.params.id, undefined)
if (id === undefined) {
  throw createError({ statusCode: 404, statusMessage: 'Tariff not found', fatal: true })
}
</script>

<template>
  <TariffEditPage :id="id" />
</template>
