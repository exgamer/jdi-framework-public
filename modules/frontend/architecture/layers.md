# Layers of a web client

Same for any web stack (Vue/Nuxt, React/Next, Svelte, Angular); in code — the stack's slot `structure`. Module boundaries and dependency direction of any software — direction `software` (slot `architecture` (`modularity`)); here — their web form. A tag's finding level — in the tag catalog (`review-tags.md`; O-24).

---

## Layers (Feature-Sliced Design)

```
app → pages → widgets → features → entities → shared
```

Imports go **only down**. A wrong direction, a cross-import between slices and a bypass of a slice's `index` are checked mechanically: the direction's `lint` slot (`modules/frontend/lint/layers.py`; aliases from `tsconfig` paths; nothing is written into the project) — its finding is `domain-module-cross-import`; structure advice of Steiger (a slice without segments, a segment name) — a candidate the reviewer decides; a project's `steiger.config.*` — its rules decide Steiger's advice. The import check follows these rules in every project; a project rule that allows more (its own layer linter config) — named in the project rules, the reviewer accepts findings it allows.

| Layer | What it is | Imports |
|---|---|---|
| `app` | providers, initialization, global styles, router setup | everything below |
| `pages` | a route's page assembled from widgets and features | widgets, features, entities, shared |
| `widgets` | a large self-sufficient UI block (header, board, issue panel) | features, entities, shared |
| `features` | one user action — a verb (`move-issue`, `add-comment`) | entities, shared |
| `entities` | a business entity — a noun (`issue`, `project`, `user`) with its API, types, model and presentational UI | shared |
| `shared` | reusable without business meaning: UI kit, API client, lib, config | — |

<a id="layer-by-sign"></a>**Layer by sign:**
- portable to another project unchanged → `shared`;
- a noun with its own state and API → `entities`;
- one finished user action → `features`;
- assembles several entities or features → `widgets`;
- a modal is **not a layer**: placed by content — one action in it → a feature, several features → a widget.

A small project (a few screens) may stop at `pages` + `entities` + `shared`; layers are added when a second case appears, not "for growth".

<a id="framework-folders"></a>**Folders the framework fixes** (e.g. Nuxt `pages/`, `components/`, `composables/`, `layouts/` with auto-imports; Next `app/`) stay where the framework wants them — not a violation; features are grouped inside them (`components/<feature>/`, `composables/<feature>/`) or as the framework's layer packages (e.g. Nuxt `layers/<feature>/`), and the import direction above holds between those groups.

## Slice

```
entities/issue/
  api/      requests of the entity (methods of the project API client)
  model/    store or query hooks, derived values
  ui/       presentational components
  lib/      domain helpers
  types/    types and schemas
  index     public API of the slice
```

- Segments — by need; empty ones are not created.
- <a id="entity-api"></a>Requests and query keys of an entity — only in its `api/` and `model/`; a feature, widget or page calls them, never its own request to the entity's endpoint (`entity-request-outside-api`).
- <a id="public-api"></a>**Outside — only via `index`** at the slice root (`@entities/issue`); segments are private. No barrel files at the layer or segment level: they break tree-shaking. Test data builders other slices' tests share — `<slice>/test-factories.ts` at the slice root, imported directly only by test files and upper layers' `test-factories`, never exported from `index` (test code stays out of the public API).
- A heavy component — by a direct path (`@entities/issue/ui/IssueCard`) so that a small badge does not pull the whole UI of the entity.
- Slices of one layer do not import each other (`feature → feature`, `widget → widget`): need both — the layer above composes them.
- Between layers — path aliases (`@entities/...`); inside a slice — relative paths.

<a id="cross-entity"></a>**Two entities.** A type of one entity needed by another — an explicit cross-import facet (`entities/issue/@x/project`, only `import type`), or the type goes to `shared` when it is really common. A runtime dependency between entities — a sign the logic belongs in a feature or widget.

<a id="feature-rules"></a>**Features:**
- a feature is an action, not state: no global store in a feature; transient state (`loading`) — local to the action;
- an entity does not open a feature — it emits an intent upward (`open-issue`), the layer above mounts the feature;
- a multi-step flow of several features — a widget or a page.

<a id="paths"></a>**Paths** (slot `structure.paths`; a stack module with its own layout replaces it): `src/<layer>/<slice>/<segment>/` — slice in kebab-case (`features/move-issue/`), a component file named by its component (`ui/IssueCard.tsx`, `.vue`, `.svelte`), a hook `model/useIssue.ts`, a unit/component test next to its file (`IssueCard.test.tsx`), the slice API `index.ts` at its root, e2e — the project's e2e folder (slot `test.ui`); the project already has a convention — it wins.

## Component kinds

| Kind | Knows | Does not know |
|---|---|---|
| **Presentational** (`ui/` of any layer) | props in, events out; local UI state (open, hover) | API, stores, routes, business rules (`business-logic-in-component`) |
| **Container / smart** (feature, widget) | calls the feature model or query hooks, maps data to props | markup details of the UI kit |
| **Page** | route params, which widgets, page-level data | how a widget loads its data |

A form that saves itself (a feature) takes an `id` and emits `saved` / `cancelled`; the page decides what happens next.

## Framework parts outside the layers

Routing files, server routes (BFF), middleware, plugins, layouts — where the framework requires them. A routing file is a thin wrapper: route meta + import of the page from `pages/`. Business code does not live there.

## Data flow

```
user action → feature (handler) → entity API (project API client) → server
           ← entity model / query cache updated ← response
           ← presentational UI re-renders from props
```

A change of this document's agreements (a new layer, a new library, a cross-cutting change) — via `design.md` and the user's decision, not in passing.
