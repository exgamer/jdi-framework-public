<script setup lang="ts">
// LogoutButton Ends the session on the server, clears client state and opens the login page.
// Author: First Last <name@example.com>
import { useSession } from '@entities/session'
import { reportError } from '@shared/lib/reportError'
import UiButton from '@shared/ui/UiButton.vue'

const { signOut, reset } = useSession()
const busy = ref(false)

async function logout(): Promise<void> {
  if (busy.value) {
    return
  }

  busy.value = true
  try {
    await signOut()
  } catch (error) {
    // The server session may outlive this; the client is cleared anyway so the next user starts clean
    reportError(error, { source: 'logout' })
    reset()
  } finally {
    busy.value = false
  }

  await navigateTo('/login')
}
</script>

<template>
  <UiButton
    :busy="busy"
    @click="logout"
  >
    Sign out
  </UiButton>
</template>
