import { useSession } from '@entities/session'

// Deny by default: a page is open only if its meta names a permission the administrator has, or marks it public
export default defineNuxtRouteMiddleware((to) => {
  if (to.meta.public) {
    return
  }

  const { session, can } = useSession()
  if (!session.value) {
    return navigateTo({ path: '/login', query: { return: to.fullPath } })
  }

  if (!can(to.meta.permission)) {
    return abortNavigation(createError({ statusCode: 403, statusMessage: 'Forbidden', fatal: true }))
  }
})
