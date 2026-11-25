import { mockIdentity } from '../../mock/mockIdentity'
import { mockTariffs } from '../../mock/mockTariffs'

// Local fixture backend for screens without the real services; answers 404 unless NUXT_MOCK_API=true
export default defineEventHandler((event) => {
  if (!useRuntimeConfig(event).mockApi) {
    throw createError({ statusCode: 404 })
  }

  const path = getRouterParam(event, 'path') ?? ''
  if (path.startsWith('identity/')) {
    return mockIdentity(event, path.slice('identity/'.length))
  }
  if (path.startsWith('admin/v1/')) {
    return mockTariffs(event, path.slice('admin/v1/'.length))
  }

  throw createError({ statusCode: 404 })
})
