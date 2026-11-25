<script setup lang="ts">
// LoginForm Signs the administrator in through the app's server; emits `signed-in`, the page picks the next route.
// Author: First Last <name@example.com>
import { useSession } from '@entities/session'
import { ApiError } from '@shared/api/ApiError'
import { reportError } from '@shared/lib/reportError'
import UiButton from '@shared/ui/UiButton.vue'
import UiInput from '@shared/ui/UiInput.vue'
import type { LoginValues } from '../model/loginSchema'
import { createLoginDefaults, loginSchema } from '../model/loginSchema'

const emit = defineEmits<{
  signedIn: []
}>()

const { signIn } = useSession()
const values = ref<LoginValues>(createLoginDefaults())
const errors = ref<Partial<Record<keyof LoginValues, string>>>({})
const formError = ref<string | null>(null)
const busy = ref(false)

async function submit(): Promise<void> {
  if (busy.value) {
    return
  }

  errors.value = {}
  formError.value = null
  const parsed = loginSchema.safeParse(values.value)
  if (!parsed.success) {
    for (const issue of parsed.error.issues) {
      errors.value[issue.path[0] as keyof LoginValues] ??= issue.message
    }

    return
  }

  busy.value = true
  try {
    await signIn(parsed.data)
    emit('signedIn')
  } catch (error) {
    if (error instanceof ApiError && error.statusCode === 422) {
      formError.value = error.message

      return
    }

    formError.value = 'Sign-in is unavailable. Try again later.'
    reportError(error, { source: 'login' })
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form
    class="login-form"
    novalidate
    @submit.prevent="submit"
  >
    <p
      v-if="formError"
      class="login-form__error"
      role="alert"
    >
      {{ formError }}
    </p>
    <UiInput
      v-model="values.email"
      label="Email"
      type="email"
      autocomplete="username"
      :error="errors.email"
      required
    />
    <UiInput
      v-model="values.password"
      label="Password"
      type="password"
      autocomplete="current-password"
      :error="errors.password"
      required
    />
    <UiButton
      type="submit"
      variant="primary"
      :busy="busy"
    >
      Sign in
    </UiButton>
  </form>
</template>

<style scoped>
.login-form {
  display: grid;
  gap: var(--space-4);
}

.login-form__error {
  margin: 0;
  color: var(--color-danger);
}
</style>
