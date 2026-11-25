<script setup lang="ts">
// Layout of signed-in pages: skip link, header, main content.
// Author: First Last <name@example.com>
import { AppHeader } from '@widgets/app-header'
</script>

<template>
  <a
    class="skip-link"
    href="#main"
  >Skip to content</a>
  <AppHeader />
  <main
    id="main"
    class="layout-main"
  >
    <slot />
  </main>
</template>

<style scoped>
.skip-link {
  position: absolute;
  top: calc(-1 * var(--space-8) * 2);
  left: var(--space-4);
  padding: var(--space-2) var(--space-4);
  background: var(--color-surface);
}

.skip-link:focus {
  top: var(--space-2);
}

.layout-main {
  max-width: var(--content-width);
  margin: 0 auto;
  padding: var(--space-6) var(--space-4);
}
</style>
