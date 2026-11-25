<script setup lang="ts">
import { Permission } from '@entities/session'
import { TariffEditPage } from '@pages/tariff-edit'

defineOptions({ name: 'TariffNewRoute' })
definePageMeta({ permission: Permission.TariffsCreate })
useSeoMeta({ title: 'New tariff', description: 'Create a partner tariff' })
</script>

<template>
  <TariffEditPage />
</template>
