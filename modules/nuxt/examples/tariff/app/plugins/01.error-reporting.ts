import { reportError } from '@shared/lib/reportError'

// Before other plugins, so an error while they start is reported too
export default defineNuxtPlugin({
  name: 'error-reporting',
  enforce: 'pre',
  setup(nuxtApp) {
    nuxtApp.hook('vue:error', (error, _instance, info) => reportError(error, { source: 'vue', info }))
    nuxtApp.hook('app:error', error => reportError(error, { source: 'app' }))
  }
})
