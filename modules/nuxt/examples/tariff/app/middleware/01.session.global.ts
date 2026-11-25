import { useSession } from '@entities/session'

// Runs first (global middleware run by name): the access check after it needs the session
export default defineNuxtRouteMiddleware(async () => {
  await useSession().load()
})
