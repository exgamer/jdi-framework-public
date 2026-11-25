<script setup lang="ts">
// AppHeader Top bar of signed-in pages: navigation, the administrator's name, sign-out.
// Author: First Last <name@example.com>
import { LogoutButton } from '@features/logout'
import { useSession } from '@entities/session'

const { session } = useSession()
</script>

<template>
  <header class="app-header">
    <nav aria-label="Main">
      <NuxtLink
        class="app-header__brand"
        to="/tariffs"
      >
        Tariff admin
      </NuxtLink>
    </nav>
    <div
      v-if="session"
      class="app-header__user"
    >
      <span>{{ session.admin.name }}</span>
      <LogoutButton />
    </div>
  </header>
</template>

<style scoped>
.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-3) var(--space-4);
  border-bottom: var(--border-width) solid var(--color-border);
  background: var(--color-surface);
}

.app-header__brand {
  color: var(--color-text);
  font-weight: var(--font-weight-bold);
  text-decoration: none;
}

.app-header__user {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}
</style>
