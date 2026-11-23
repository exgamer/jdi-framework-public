# Layers, data flow, modules, DI

How a mobile app is split, for any stack (native iOS and Android, Flutter, React Native, KMP). The stack form (library names, folders) — the stack's slots `structure` and `conventions`. A tag's finding level — `review-tags.md`. Modules and dependency direction — `software` (slot `architecture` (`modularity`)).

---

## <a id="layers"></a>Layers

| Layer | Holds | Knows |
|---|---|---|
| **UI** — screen, view, widget, composable | layout, user events, rendering of one screen state | its model only |
| **Presentation** — ViewModel, BLoC/Cubit, store, presenter | screen state, event handling, calls of use cases | domain and data interfaces; not the UI framework |
| **Domain** (optional) — use cases, entities | business rules shared by 2+ screens | nothing platform-specific |
| **Data** — repositories | one source of truth per entity, cache policy, sync | sources through interfaces |
| **Sources** — API client, DB, platform services | network, local DB, files, sensors, keychain | platform SDKs |

- The UI has no business rules, no requests and no DB access (`logic-in-view`).
- The presentation layer does not import the UI framework: no `Context`, `View`, `UIView`, `BuildContext`, navigation controller (`logic-in-view`). It gets platform things (strings, permissions, clock) through interfaces.
- A domain layer is added when a rule is shared by 2+ screens or is complex. A thin use case that only calls one repository method — not needed.
- A repository returns domain models, not DTOs or DB rows. Mapping — at the data layer boundary.

Platform notes:
- Android — ViewModel + `StateFlow`, Compose or Views; Hilt/Koin for DI.
- iOS — SwiftUI with `@Observable`/`ObservableObject` model or TCA; UIKit with MVVM or coordinators.
- Flutter — BLoC/Cubit or Riverpod; widgets stay presentational.
- React Native — screen hooks over a store (Redux Toolkit, Zustand) and a query layer (TanStack Query).
- KMP — domain, data and presentation models in shared code; UI per platform.

## <a id="udf"></a>Unidirectional data flow

```
UI ──event──▶ model ──calls──▶ use case / repository
 ▲                                   │
 └──────── one immutable state ◀─────┘
```

- The screen sends events (`onRefresh`, `onSubmit(form)`). The model handles them and emits one immutable screen state.
- Only the model changes state (`state-mutated-outside-flow`). The screen does not keep its own copy of server data.
- One-off effects (navigate, show a toast, open a permission dialog) — a separate effect channel consumed once, not a flag in state that fires again on recreation.
- State is a value type: a data class, `struct`, freezed class, plain object. No mutable lists inside.

```kotlin
// bad: two sources, screen changes the list
val items = mutableListOf<Item>(); var loading = false

// good: one state, changed only in the model
data class ListState(val items: List<Item> = emptyList(), val loading: Boolean = false, val error: UiError? = null)
private val _state = MutableStateFlow(ListState()); val state: StateFlow<ListState> = _state
```

## <a id="declarative-ui"></a>Declarative UI

- New screens — in the declarative toolkit of the stack (Jetpack Compose, SwiftUI, Flutter, React Native), unless the project decided otherwise. Mixing with Views/UIKit — through the interop APIs, one screen at a time.
- State hoisting: a composable/view/widget gets its state and callbacks as parameters; the stateful wrapper holding the model sits at the screen root. Stateless components are reusable and previewable.
- A component has a preview (`@Preview`, `#Preview`, a widgetbook/Storybook entry) for its main states; previews feed snapshot tests (`patterns/testing.md`).
- Side effects run in the effect APIs (`LaunchedEffect`, `.task`, `useEffect`), never in the body that renders.
- React Native — the New Architecture (Fabric, TurboModules, bridgeless) for new projects and native modules; a library without its support — a question.

## <a id="concurrency"></a>Concurrency

- Structured concurrency: Kotlin coroutines and `Flow`, Swift `async`/`await` with `Task` and actors, Dart `async`/`Stream`. No raw threads, `GlobalScope`, detached tasks or callbacks for new code.
- Every job has an owner scope tied to the lifecycle (`architecture/lifecycle.md#scopes`); leaving the screen cancels it. Cancellation is not swallowed: rethrow `CancellationException`, check `Task.isCancelled` in long loops.
- Shared mutable state — inside an actor, a `Mutex`, or a single-threaded owner. UI state is updated on the main thread/actor (`@MainActor`, `Dispatchers.Main`).
- I/O dispatchers are injected so tests use a test dispatcher or clock.

## <a id="feature-modules"></a>Feature modules

- Code is grouped by feature (`feature/orders`, `feature/profile`), with shared parts in `core/*` (network, DB, design system, analytics).
- A feature does not import another feature (`domain-module-cross-import` — `software`). Cross-feature navigation — by a route or an interface in a shared module.
- Build modules (Gradle modules, Swift packages, Dart packages) — when the app is large or several teams work on it. Folders with the same import rule are enough for a small app.
- A new shared module — only when 2+ features need it.
- Build speed matters for large apps: modules with `api`/`impl` split so a change rebuilds only dependents, build cache (Gradle configuration and build cache, remote cache in CI), no annotation processing where KSP or Swift macros exist.

## <a id="di"></a>Dependency injection

- Dependencies come through the constructor (or the DI container of the stack): no global state and no container lookups in working code — slot `architecture` (`modularity`), `#no-global-state`, «Dependency direction — inward» (`global-mutable-state`, `di-resolve-in-business-code`); a stateless global singleton reached directly inside a model or repository — `hidden-dependency`.
- Scope matches lifetime: app scope — API client, DB, session; screen scope — model; user scope — what is cleared at logout (`architecture/lifecycle.md#session-reset`).
- Interfaces at the data boundary let tests swap the network and the DB for fakes (`patterns/testing.md`).
- No DI framework in a small app is fine: a manual composition root in `Application`/`App`/`main` that builds the graph.

## <a id="screen-states"></a>Screen states

States, the error message by kind, refresh with data on screen — slot `patterns` (`code-client`), `#screen-states`. On mobile the "no network" state is always there (with cached data shown, if any) (`missing-screen-states`).
