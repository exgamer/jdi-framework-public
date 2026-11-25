import { defineVitestProject } from '@nuxt/test-utils/config'
import { defineConfig } from 'vitest/config'

// Pure modules run in plain Node (layer aliases from tsconfig paths);
// *.nuxt.test.ts get the Nuxt runtime (auto-imports, registerEndpoint, mountSuspended)
export default defineConfig({
  test: {
    projects: [
      {
        resolve: { tsconfigPaths: true },
        test: {
          name: 'unit',
          include: ['src/**/*.test.ts', 'server/**/*.test.ts'],
          exclude: ['**/*.nuxt.test.ts'],
          environment: 'node'
        }
      },
      await defineVitestProject({
        test: {
          name: 'nuxt',
          include: ['src/**/*.nuxt.test.ts'],
          environment: 'nuxt',
          setupFiles: ['./vitest.setup.nuxt.ts'],
          environmentOptions: {
            nuxt: {
              domEnvironment: 'happy-dom',
              overrides: { runtimeConfig: { public: { apiBase: '/test-api' } } }
            }
          }
        }
      })
    ],
    coverage: {
      provider: 'v8',
      include: ['src/**', 'server/**', 'app/**'],
      exclude: ['**/*.test.ts']
    }
  }
})
