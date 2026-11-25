import { registerEndpoint } from '@nuxt/test-utils/runtime'

// The test app starts on a route: its session middleware asks the server who is signed in — nobody
registerEndpoint('/api/session/me', () => ({ data: null }))
