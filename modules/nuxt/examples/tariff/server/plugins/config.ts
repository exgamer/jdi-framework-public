// Required server settings are checked at start: an empty value fails loudly instead of on the first request
export default defineNitroPlugin(() => {
  const config = useRuntimeConfig()
  const missing = [
    ['NUXT_IDENTITY_BASE_URL', config.identityBaseUrl],
    ['NUXT_IDENTITY_SERVICE_TOKEN', config.identityServiceToken],
    ['NUXT_PUBLIC_API_BASE', config.public.apiBase]
  ].filter(([, value]) => !value).map(([name]) => name)

  if (missing.length > 0) {
    throw new Error(`missing settings: ${missing.join(', ')}`)
  }
})
