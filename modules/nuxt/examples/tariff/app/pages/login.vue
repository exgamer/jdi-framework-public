<script setup lang="ts">
import { LoginPage } from '@pages/login'

defineOptions({ name: 'LoginRoute' })
definePageMeta({ public: true, layout: false })
useSeoMeta({ title: 'Sign in', description: 'Sign in to the tariff admin' })
</script>

<template>
  <LoginPage />
</template>
