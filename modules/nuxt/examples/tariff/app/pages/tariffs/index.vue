<script setup lang="ts">
import { Permission } from '@entities/session'
import { TariffListPage } from '@pages/tariff-list'

definePageMeta({ permission: Permission.TariffsView })
useSeoMeta({ title: 'Tariffs', description: 'Partner parking tariffs' })
</script>

<template>
  <TariffListPage />
</template>
