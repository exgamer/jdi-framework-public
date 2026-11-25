# Nuxt project structure

Nuxt 4 app layout: framework folders where Nuxt wants them, business code in Feature-Sliced Design layers. Layers, slices and their imports — `../frontend/architecture/layers.md`; this file replaces its `#paths` (slots `structure.*` — `replace`, `core/contract.md`). Vue app files — `../vue/structure.md`.

---

<a id="paths"></a>
## Path layout

```
app/                         Nuxt source folder: framework parts only
  app.vue  error.vue         root and the error page (403, 404, other)
  pages/<route>.vue          thin wrappers: meta, SEO, import of the page slice (conventions.md item 1)
  layouts/  middleware/  plugins/
  components/                optional: app-level components only, with pathPrefix
src/                         FSD layers: app → pages → widgets → features → entities → shared
  app/                       providers set up by app/plugins, styles/ (tokens.css, base)
  pages/<slice>/             page slices: TariffListPage.vue + index.ts
  widgets/  features/  entities/<slice>/{api,model,ui,lib,types}/  index.ts
  shared/{api,ui,lib,config}/  API client, UI kit on tokens, helpers
server/
  api/<path>/<name>.<method>.ts   BFF routes (conventions.md item 20)
  middleware/  utils/        server client, session helpers (auto-imported on the server)
shared/                      Nuxt shared folder: types and pure helpers used by app/ and server/, no Vue
public/
nuxt.config.ts  app.config.ts  eslint.config.mjs  tsconfig.json
Dockerfile  .dockerignore  .env.example  .editorconfig
```

- Layer aliases — `alias` in `nuxt.config.ts` (`@shared` → `src/shared`, …, `@pages` → `src/pages`); Nuxt writes them into `.nuxt/tsconfig.*.json`.
- Slice and file names — `../frontend/architecture/layers.md#paths`: slice in kebab-case, a component file named by its component, `index.ts` at the slice root.
- `app/pages/` and `src/pages/` are different things: the route file only imports the page slice.

<a id="existing-layout"></a>
## Existing domain-folder layout

A project with the classic Nuxt folders (`components/<domain>/`, `composables/`, `utils/`, `stores/`) keeps them: the layer check does not run there (no FSD layers). New code — by `../frontend/patterns/migration.md`: a new feature in the target layers when the project started the move, otherwise grouped by domain inside the existing folders (`../frontend/architecture/layers.md#framework-folders`). The project's convention is named in its rules.

<a id="tests"></a>
## Tests

- Vitest with `@nuxt/test-utils`: `vitest.config.ts` — `defineVitestProject` for tests that need the Nuxt runtime (environment `nuxt`, DOM — happy-dom), a plain project for pure logic; coverage — v8.
- A test `*.test.ts` next to its file (`src/entities/tariff/model/schema.test.ts`); server routes — tests of the handler logic in `server/utils/`.
- Run: `npx vitest run`; types — `npx nuxi typecheck`; e2e — the project's e2e folder (slot `test.ui`).

<a id="checks"></a>
## Analyzer and project files

- ESLint — flat config through `@nuxt/eslint` (`withNuxt`), stylistic on (`commaDangle: 'never'`, `braceStyle: '1tbs'`), `vue/no-multiple-template-root: off`, `vue/block-lang` (`ts`), `max-lines` for `*.vue`.
- `tsconfig.json` — references `.nuxt/tsconfig.app.json`, `.nuxt/tsconfig.server.json`, `.nuxt/tsconfig.shared.json`, `.nuxt/tsconfig.node.json`; type check — `nuxi typecheck`.
- `.env.example` — every variable, empty or a placeholder, no dev addresses; `.dockerignore` — `.env*` (except the example), `node_modules`, `.nuxt`, `.output`.

<a id="deploy"></a>
## Deploy image

Multi-stage `Dockerfile` (tag `nuxt-deploy-image`): the build stage installs from the lock file and runs `nuxi build`; the runtime stage copies only `.output/`, runs as a non-root user, `HOST=0.0.0.0`, `CMD ["node", ".output/server/index.mjs"]`. Public config comes from `NUXT_PUBLIC_*` at run time — one image for every environment (conventions.md item 13).
