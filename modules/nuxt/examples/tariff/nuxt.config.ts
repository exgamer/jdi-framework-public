import { fileURLToPath } from 'node:url'

const layer = (name: string) => fileURLToPath(new URL(`./src/${name}`, import.meta.url))

export default defineNuxtConfig({
  modules: ['@nuxt/eslint', 'nuxt-security'],

  // Vite's dev server injects its own scripts; CSP is checked on a production build
  $development: {
    security: { headers: { contentSecurityPolicy: false } }
  },

  // FSD components are imported explicitly: auto-registration would hide an unregistered tag
  components: { dirs: [] },

  devtools: { enabled: false },

  app: {
    head: {
      htmlAttrs: { lang: 'en' },
      meta: [{ name: 'robots', content: 'noindex, nofollow' }]
    },
    // Pages stay mounted when the user leaves them (the list keeps its scroll); forms start clean every time
    keepalive: { exclude: ['TariffNewRoute', 'TariffEditRoute', 'LoginRoute'] }
  },

  css: ['@app/styles/tokens.css', '@app/styles/base.css'],

  // Values here are defaults; every key is overridden at run time by NUXT_* / NUXT_PUBLIC_* env
  runtimeConfig: {
    identityBaseUrl: '',
    identityServiceToken: '',
    mockApi: false,
    public: {
      apiBase: ''
    }
  },

  alias: {
    '@app': layer('app'),
    '@pages': layer('pages'),
    '@widgets': layer('widgets'),
    '@features': layer('features'),
    '@entities': layer('entities'),
    '@shared': layer('shared')
  },

  // A back office behind login: client rendering and never indexed
  routeRules: {
    '/': { redirect: '/tariffs' },
    '/**': { ssr: false, headers: { 'X-Robots-Tag': 'noindex, nofollow' } }
  },

  compatibilityDate: '2026-11-01',

  typescript: {
    strict: true,
    tsConfig: { include: ['../src/**/*'] }
  },

  eslint: {
    config: {
      stylistic: { commaDangle: 'never', braceStyle: '1tbs' }
    }
  },

  security: {
    headers: {
      contentSecurityPolicy: {
        'script-src': ["'self'", "'strict-dynamic'", "'nonce-{{nonce}}'"],
        'frame-ancestors': ["'none'"]
      }
    },
    // The gateway limits requests; an in-memory limiter would count per instance only
    rateLimiter: false,
    // Errors go to the tracker sink (shared/lib/reportError); dropping console calls would hide its fallback
    removeLoggers: false
  }
})
