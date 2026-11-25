<script setup lang="ts">
// LoginPage Sign-in screen; returns to the page that asked for login when its path is safe.
// Author: First Last <name@example.com>
import { LoginForm } from '@features/login'
import { safeReturnPath } from '@shared/lib/returnPath'

const route = useRoute()

function proceed(): void {
  navigateTo(safeReturnPath(route.query.return, '/tariffs'), { replace: true })
}
</script>

<template>
  <main class="login-page">
    <h1>Sign in</h1>
    <LoginForm @signed-in="proceed" />
  </main>
</template>

<style scoped>
.login-page {
  max-width: var(--form-width);
  margin: var(--space-8) auto;
  padding: var(--space-6);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}
</style>
