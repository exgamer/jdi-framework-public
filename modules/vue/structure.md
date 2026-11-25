# Vue project structure

What a Vue 3 + Vite app defines. Layers, slices and the path layout — direction `frontend` (`../frontend/architecture/layers.md`, `#paths`); a meta-framework module replaces the layout (slots `structure.*` — `replace`, `core/contract.md`).

---

<a id="files"></a>
## Files

| File | Contents |
|---|---|
| `package.json` + one lock file | dependencies, scripts `dev`, `build`, `test`, `lint`, `typecheck` (`vue-tsc --noEmit`) |
| `vite.config.ts` | plugins, path aliases of the layers (`@shared`, `@entities`, …) — the same as `tsconfig` `paths` |
| `tsconfig.json` | `strict: true`; `paths` of the layer aliases (the layer check reads them) |
| `eslint.config.*` | flat config with `eslint-plugin-vue` (`flat/recommended`) and `typescript-eslint` |
| `src/main.ts` | app creation: plugins (router, Pinia, i18n) set up from `src/app/` |
| `src/app/styles/` | global styles: reset, the token file (`tokens.css` — CSS variables), typography base — `../frontend/patterns/design-system.md#tokens` |
| `src/shared/ui/` | the UI kit: presentational components themed by tokens, variants by props |

- One component — one `.vue` file named by the component (`ui/TariffCard.vue`); a composable — `model/use<Name>.ts`.
- A new environment variable — `VITE_*` only for public values, in `.env.example` in the same change (`../frontend/security.md#secrets`).

<a id="tests"></a>
## Tests

- Vitest with `@vue/test-utils` (or Testing Library), DOM — happy-dom; a test `*.test.ts` next to its file; coverage — v8.
- Run: `npx vitest run`; types — `npx vue-tsc --noEmit`; levels and what to test — `../frontend/patterns/testing.md`.
