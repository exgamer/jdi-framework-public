import type { Permission } from '@entities/session'

declare module '#app' {
  interface PageMeta {
    // permission The one the route needs; a page without it and without `public` is denied
    permission?: Permission
    public?: boolean
  }
}

export {}
