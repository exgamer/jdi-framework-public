# Laravel checklist

Hard Laravel rules, one line each, for any Laravel project with or without an SDK. How to read and marks **E**/**W**/**I** — `core/checklist.md`, introduction.

## Container and config

1. **E** <a id="no-service-locator"></a>No `app()`/`resolve()`/`App::make()` in business code: a dependency — via the constructor, the container — only at composition (exception — migrations and `Artisan::command()` closures). — software [#deps-inward](../software/checklist.md#deps-inward); `conventions.md` item 1
2. **E** <a id="env-config"></a>`env()` — only in `config/*.php` and the module config, in code — `config('…')` (`env-outside-config`). — `conventions.md` item 2
1a. **E** <a id="facades"></a>A facade — only where allowed: `Log::` anywhere; `DB::`/`Schema::`, `Http::`/`Storage::`/`Cache::`/`Mail::` — Infrastructure and `Core` adapters; `Route::`/`Gate::define` — routes and providers; a job dispatch — after the commit (`global-mutable-state`). — core [#global-state](../software/checklist.md#global-state); `conventions.md` item 1a

## Queries and models

3. **W** <a id="query-whole"></a>A repository query is visible whole: columns explicit in every `select` (not a constant; one model needed whole — without `select`), no private piece methods returning a Builder, no model scopes (`query-split-into-pieces`). — backend [#repo-query-visible](../backend/checklist.md#repo-query-visible); `conventions.md` item 3
4. **E** <a id="one-query"></a>A repository method — one terminal operation; update — `whereKey($id)->update()` in one query, not `first()` → `fill()` → `save()` (`repository-multi-query`). — backend [#repo-one-query](../backend/checklist.md#repo-one-query); `conventions.md` item 4
5. **E** <a id="no-relations"></a>No Eloquent relations in models, no `with()`: related data — by a repository method in a batch by id (`model-has-eloquent-relations`). — `conventions.md` item 5
6. **E** <a id="state"></a>No `->status =` and no `status` in `fill()`/`update()`/`create()` outside a model method or a transition repository method; initial status — model or factory, not Request (`status-set-directly`). — backend [#state-transitions](../backend/checklist.md#state-transitions); `conventions.md` item 6
7. **E** <a id="mass-assignment"></a>Mass assignment — only via `$fillable`. — backend [#injection-input](../backend/checklist.md#injection-input); `conventions.md` item 7
8. **E** <a id="model-form"></a>Model: `@property`, description on non-obvious fields, `$table` — schema as in the project, `public` — no prefix, `$fillable`, `$casts` (enum → enum). — `style.md`, «Models»

## Entry

9. **E** <a id="form-request"></a>Input format — FormRequest `rules()`: types, required, `max:` for strings/arrays/numbers, allowed values — `Rule::enum()`. — backend [#input-format](../backend/checklist.md#input-format); `conventions.md` item 8
9a. **W** <a id="id-bounds"></a>An id in a Request — `integer` and a lower-bound rule object (`positive()`, `0` = "all" per legacy code — `nonNegative()`), no `max:`/`gt:`/`min:` (`validation-bound-duplicates-type-error`; with a legacy contract on error texts — **E**). — `conventions.md` item 8a
10. **E** <a id="request-no-db"></a>No SQL in a Request: no `exists:`/`unique:`/`Rule::exists/unique`, no own rules/closures with a model/`DB::`/repository. Existence — in the service/workflow, uniqueness — unique index + check in the service (`request-queries-db`). — backend [#thin-entry](../backend/checklist.md#thin-entry); `conventions.md` item 9
11. **E** <a id="put-full"></a>In `UpdateRequest` every field is `required`, a clearable one — `present|nullable` (`update-request-optional-fields`). — backend [#put-full](../backend/checklist.md#put-full); `conventions.md` item 10
12. **E** <a id="auth"></a>Permission — route middleware (`can:` with `Gate::define` in a provider, or SDK middleware), not `$this->authorize()`/`Gate::`/`hasRole` in controller, domain, workflow; current user — `$request->user()` in the controller, into domain and workflow — as a value; no `Auth::`/`auth()` there (`controller-auth-via-facade`). — backend [#thin-entry](../backend/checklist.md#thin-entry); `conventions.md` item 11
12a. **E** <a id="route-auth"></a>A new route — in a group with `auth`/`auth:<guard>`, like the domain's neighboring routes; response-format or locale middleware in the same group is not authentication; without authentication — only deliberately, with the reason in the MR (`missing-auth-middleware`, by program; signs — `security.md#missing-auth-middleware`). — backend [#auth-route](../backend/checklist.md#auth-route)

## Errors and response

13. **W** <a id="error-reported"></a>An error deliberately not propagated — `ExceptionHandler::report()`, not only `Log::*` (`error-not-reported`, by program). — core [#errors-reported](../../core/checklist.md#errors-reported); `conventions.md` item 12
14. **E** <a id="response"></a>Response — `response()->json(...)`, code — second argument when not 200 (`201`, delete — `204`); no facade macros or mixins (`Response::ok()`) (`controller-response-macro`). — `conventions.md` item 13
15. **W** <a id="route-middleware"></a>Middleware in routes — by string alias from `bootstrap/app.php`, not `::class` (`route-middleware-not-aliased`). — `conventions.md` item 14

## Process, performance, checks

16. **E** <a id="octane"></a>No request state in process memory (Octane) (`octane-state-leak`). — backend [#concurrency](../backend/checklist.md#concurrency); `conventions.md` item 15
17. **E** <a id="big-queries"></a>Large selections — `chunk()`/`chunkById()`/`cursor()`/`lazy()`; DB query timeout — `statement_timeout` in the Postgres connection settings (`config/database.php` → `pgsql.server_options`, value from env; none — analyzer candidate; minimum Laravel version, below it and behind pgbouncer — `conventions.md` item 16). — backend [#performance](../backend/checklist.md#performance); `conventions.md` item 16
18. **W** <a id="when"></a>`->when()` on a Builder or collection → `if` (`nested-call-chain`). — core [#readable](../../core/checklist.md#readable); `style.md`, «Code form»
19. **E** <a id="debug-output"></a>`dd()`, `dump()`, `->dd()`/`->dump()` on a collection or query — remove before commit (`debug-output-left`). — core [#no-debug-output](../../core/checklist.md#no-debug-output)
20. **E** <a id="db-actions"></a>`migrate:fresh`/`RefreshDatabase` on a shared DB — also only on "yes". — core [#db-actions](../../core/checklist.md#db-actions)
