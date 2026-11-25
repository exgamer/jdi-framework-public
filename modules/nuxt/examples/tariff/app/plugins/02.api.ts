import { useSession } from '@entities/session'
import { createApiClient } from '@shared/api/apiClient'

const CSRF_COOKIE = 'tariff_csrf'

// Creates the app's API clients once: the admin API (public base URL from runtime config) and this app's server routes
export default defineNuxtPlugin((nuxtApp) => {
  const config = useRuntimeConfig()
  const csrf = useCookie<string | null>(CSRF_COOKIE, { readonly: true })
  const router = useRouter()

  // A 401 can come long after setup: the Nuxt context is restored for the session composable
  const onUnauthorized = () => nuxtApp.runWithContext(() => {
    useSession().reset()
    const current = router.currentRoute.value
    if (current.meta.public) {
      return
    }

    return navigateTo({ path: '/login', query: { return: current.fullPath } })
  })

  const options = { csrfToken: () => csrf.value, onUnauthorized }

  return {
    provide: {
      adminApi: createApiClient({ ...options, baseURL: config.public.apiBase }),
      bffApi: createApiClient({ ...options, baseURL: '/api' })
    }
  }
})
