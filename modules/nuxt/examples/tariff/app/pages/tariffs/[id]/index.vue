<script setup lang="ts">
import { Permission } from '@entities/session'
import { TariffCardPage } from '@pages/tariff-card'
import { positiveIntParam } from '@shared/lib/queryParam'

definePageMeta({ permission: Permission.TariffsView })
useSeoMeta({ title: 'Tariff', description: 'Tariff details' })

const route = useRoute()
const id = positiveIntParam(route.params.id, undefined)
if (id === undefined) {
  throw createError({ statusCode: 404, statusMessage: 'Tariff not found', fatal: true })
}
</script>

<template>
  <TariffCardPage :id="id" />
</template>
