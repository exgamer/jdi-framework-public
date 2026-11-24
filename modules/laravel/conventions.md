# Coding rules (Laravel)

Laravel framework rules for writing and review, any Laravel project with or without an SDK. Language rules — `../php/conventions.md`; how to use a model — SDK topic `model` (`sdk/model.md`). A violation is a review finding with the item's tag; chain module order — `core/contract.md`, «How a role takes a slot».

---

## Container and config

1. <a id="no-service-locator"></a>**Dependencies — via the constructor, not from the container** (core: `../backend/architecture/layers.md`, «Layer rules», «DI — only at composition»). `app()`/`resolve()`/`App::make()` inside business code are forbidden. The container — only at composition (providers and binding files). Exception — places without a constructor: migrations and `Artisan::command()` closures in the commands file; there — `app(...)`.
2. <a id="env-config"></a>**`env()` — only in configs** (tag `env-outside-config`). `env()` is read in `config/*.php` and in the module config the provider includes via `mergeConfigFrom()` (`structure.md`, «Module config»); in code — `config('…')` (after `config:cache` `env()` outside configs returns `null`).
1a. <a id="facades"></a>**Facades — only in these places** (tag `global-mutable-state`; general rule — `../software/architecture/modularity.md#no-global-state`). A class with a constructor prefers the injected contract (`Psr\Log\LoggerInterface`, `Illuminate\Http\Client\Factory`, `Illuminate\Contracts\Cache\Repository`). Allowed:
    - `Log::` — anywhere; `Context::` — in `Core` mechanics (request id, log context);
    - `Route::`, `Schedule::`, `Gate::define`, `Auth::viaRequest` — routes files, `bootstrap/app.php`, `console.php`, providers;
    - `DB::`, `Schema::` — Infrastructure repositories, the transaction manager, migrations (item 3, `structure.md`);
    - `Http::`, `Storage::`, `Cache::`, `Mail::` — Infrastructure adapters and `Core` clients; domain and workflow — through a port;
    - a job dispatch (`Job::dispatch()`, `Queue::`, `Bus::`) — in a workflow or service, after the commit (`../backend/checklist.md#tx-no-side-effects`);
    - `Auth::`/`auth()`, `Gate::` checks — item 11; request or user state — never in a static or singleton (item 15);
    - tests — any facade and its fake (`Http::fake()`, `Queue::fake()`).

## Queries and models

3. <a id="query-whole"></a>**The query is visible whole** (tag `query-split-into-pieces`; rule, limits and "why" — `../backend/architecture/layers.md`, «Layer rules»; here — Laravel). Order in a public repository method: query start (`{Model}::query()` or the builder the project SDK provides) → conditions → inline subqueries → sorting → `select` → terminal operation (`get`/`first`/`paginate`; for `list<{E}Entity>` — building the entity from a row). A query piece in Laravel is a private method returning or extending a Builder (`service(Closure)`, `activeQuery()`, `ownQuery($userId)`, `withBuilding($query)`); there are none.
    - A subquery (limit 2–3 methods) in Laravel — `whereExists`/`whereNotExists`, `selectSub`, `fromSub`, `joinSub`, a subquery in `whereIn`. `join` and simple `where` (owner, activity by dates, recipient and channel, `withTrashed()`) are repeated in each method without limit — not extracted into a private method, scope or constant.

      ```php
      // bad: owner condition extracted to save lines
      private function ownQuery(int $userId): Builder
      {
          return CommunityCard::query()->withTrashed()->where('user_id', $userId);
      }

      // good: the condition is repeated in each method, SQL visible whole
      $query = CommunityCard::query()
          ->withTrashed()
          ->where('community_cards.user_id', $userId)
          ->where('community_cards.id', $id);
      ```
    - A large query — core rule (`../backend/architecture/layers.md`, «Layer rules»); no queries outside the repository — no `DB::`, no `Model::where`/`query()`/`find`, no Builder returned from a repository (tag `service-direct-db-query`). An `EXISTS`/`JOIN` subquery on another module's table inside a repository method — read-only and with a comment whose table it is (`../backend/architecture/cross-domain.md`); preferred — a repository method of that module.
    - **No column constants** (`private const COLUMNS = [...]`): the list — explicit in each `select`/`paginate` (same tag). Exception — reading one model needed whole (cache, response): `whereKey($id)->first()` without `select` (`../backend/architecture/layers.md`, «The query is visible whole»); lists and partial selections — explicit columns. Value constants (`QUANTITY_BASED_SERVICE_TYPES`, status names) stay.
    - No model scopes (`scopeActive`) — a query lives only in the repository (`sdk/model.md`).
4. <a id="one-query"></a>**A repository method — one query** (tag `repository-multi-query`; rule and "why" — `../backend/architecture/layers.md`, «Layer rules»; here — Laravel). A public method has one terminal operation: `get`/`first`/`pluck`/`exists`/`count`/`paginate`/`update`/`delete`/`insert`/`upsert`/`save`. Two in a row — split into two methods; order and transaction — in the service, Command or workflow (`../backend/patterns/transactions.md`).

    ```php
    // bad: lock and delete in one repository method
    public function deleteForOwner(MediaOwnerDto $owner, string $collectionName): void
    {
        $lockedUuids = Media::query()
            ->where('model_type', $owner->getModelType())
            ->where('model_id', $owner->getModelId())
            ->where('collection_name', $collectionName)
            ->lockForUpdate()
            ->pluck('uuid')
            ->all();

        Media::query()
            ->whereIn('uuid', $lockedUuids)
            ->delete();
    }

    // good: two repository methods, order and transaction — in the service
    public function lockUuidsForOwner(MediaOwnerDto $owner, string $collectionName): array { /* one SELECT … FOR UPDATE */ }

    public function deleteByUuids(array $uuids): int { /* one DELETE */ }
    ```

    Update — `whereKey($id)->update($columns)`: one query, returns the row count; not `first()` → `fill()` → `save()`. Builder sets `updated_at` itself only if the model has `$timestamps = true`; otherwise — a DB trigger or explicitly in the column list. Builder does not apply `$casts` — an enum is passed to `update()` as `->value`.
5. <a id="no-relations"></a>**No Eloquent relations in models** (`BelongsTo`, `HasMany`…, tag `model-has-eloquent-relations`), no `with()`. Related data — by a repository method in a batch by id (`whereIn`), assembly — in the service (a model without queries — `../backend/architecture/layers.md`, «Layer rules»).
6. <a id="state"></a>**State — via model methods** (O-26, O-28; `../backend/architecture/entity.md`, «State transition»): whether a transition is allowed — a domain model method, not a mutator: without SDK — a domain entity (plain class, `canArchive()`/`archive()`), the Eloquent model is only a table mapping in Infrastructure (`structure.md#layer-contents`); with SDK — per the SDK module's conventions (e.g. an Eloquent model method, P-4); the write — a repository method of the specific transition (`archive(int $id): bool`) with a conditional `UPDATE`. A direct status write outside them (`->status =`, `status` in `fill()`/`update()`/`create()`; initial status from the Request rather than the model or factory) — `status-set-directly`; a `status` field or another state flag in `UpdateRequest`/PATCH — `status-in-update-request`.
7. <a id="mass-assignment"></a>**Mass assignment — only via `$fillable`** (core: `core/checklist.md`, «Security»; backend: `../backend/security.md`, «Write from request»): fields the client does not set (status, state flags, owner) are not in `$fillable` — they are changed by a model method and a repository method of the specific transition (item 6).

## Entry

8. <a id="form-request"></a>**Request shape — in FormRequest** (`rules()`): types, required, `max:` for strings/arrays/numbers, allowed values — `Rule::enum()`. No access check — that is middleware, item 11 (`grep:request-authorize`; format ≠ access — `../backend/architecture/layers.md`, «Validation, access and data filter»).
8a. <a id="id-bounds"></a>**Id bound in a Request** (tag `validation-bound-duplicates-type-error`): an id has no upper bound — `integer` holds it (Laravel checks it via `FILTER_VALIDATE_INT`: above `PHP_INT_MAX`, which is also the `bigint` limit, — not an integer, 422). No `max:`/`gt:`/`min:` next to `integer`: a non-integer gets a second error ("(and 1 more error)" in the 422 text). The lower bound (`> 0`) — by a rule that checks only an integer value and leaves a non-integer alone: a rule object with `positive()`/`nonNegative()` (reference example — `examples/tariff/app/Core/Http/Rules/IdRule.php`, test — `tests/Unit/Core/Http/Rules/IdRuleTest.php`). Where `0` means "all" (list filter) — `nonNegative()`; the legacy code decides, not the field name. In a project with a legacy contract on error texts — a test of the 422 text on a non-integer value too.
8b. <a id="filters-conflict"></a>**A contradictory pair of filters on one column — 422 in the list `IndexRequest`** (tag `list-filters-conflict`; rule — `../backend/architecture/rest-api.md`, «Input validation»): conditional rules on the pair, e.g. `'archived' => ['sometimes', 'boolean', 'accepted_if:status,archived', 'declined_if:status,active,scheduled']` — `archived=0` with `status=archived` and `archived=1` with any non-archived status (`declined_if` lists them all) — 422 (`sometimes`: `accepted_if`/`declined_if` also fail on a missing field); not a check in the service or the repository.
9. <a id="request-no-db"></a>**No SQL queries in a Request** (decision P-17, tag `request-queries-db`; rule and reasons — `../backend/architecture/layers.md`, «Input validation does not hit storage»). Forbidden: rules that hit the DB — `exists:`, `unique:`, `Rule::exists()`, `Rule::unique()`, own `Rule`/closures with `Model::`/`DB::`/repository/service. Same in `prepareForValidation()`, `withValidator()`, `after()`. Where to move:
   - **existence** of a related record — service/workflow via a repository: a "not found" exception or a field validation error;
   - **uniqueness** — a unique DB index (protects against races, `../backend/patterns/concurrency.md`) plus a check in the service via a repository for a clear error;
   - **ownership** of a record by the user — a scope in the repository query (`../backend/architecture/layers.md`, «Record ownership by scope — two cases»).
10. <a id="put-full"></a>**PUT — full valid data** (O-10, tag `update-request-optional-fields`; rule — backend, `../backend/checklist.md`, «PUT — full data»). In `UpdateRequest` every field is `required`, a clearable one — `present|nullable`: an optional field (`nullable`/`sometimes` without `present`) overwrites an unsent value with `null`. "Not sent" and "sent `null`" are distinguished: `present|nullable` in rules, `array_key_exists`/`$request->has()` in code, not `sometimes`+`nullable` and not `?? null`/`isset` (tag `request-missing-vs-null-not-distinguished`).

    ```php
    // bad: a request without grace_minutes will null grace_minutes
    'grace_minutes' => ['nullable', 'integer', 'min:0', 'max:' . TimeUnitEnum::DAY->minutes()],

    // good: clearable — present|nullable, the rest — required
    'grace_minutes' => ['present', 'nullable', 'integer', 'min:0', 'max:' . TimeUnitEnum::DAY->minutes()],
    'currency' => ['required', 'string', Rule::enum(CurrencyEnum::class)],
    ```
11. <a id="auth"></a>**Permission and current user — at the entry** (tags `access-check-outside-middleware`, `controller-auth-via-facade`). Role/permission for an operation — route middleware (`can:<permission>` with `Gate::define` in a provider, or SDK middleware); no `$this->authorize()`/`Gate::`/`hasRole`/`hasPermission` in controller, service, Command, workflow (`grep:access-check-in-code`; `../backend/architecture/layers.md`, «Roles and permissions for an operation»). Current user (`../backend/architecture/layers.md`, «The current user») — `$request->user()` in the controller (a guard without a user provider, `Auth::viaRequest`, — `$request->user('<guard>')`: without the name larastan infers the default provider's model type), further — as a parameter (id or model); `Auth::`/`auth()` in domain and workflow — `controller-auth-via-facade`.

## Errors and response

12. <a id="error-reported"></a>**An error deliberately not propagated — into `ExceptionHandler::report($e)`**; when not to propagate — core: `core/style.md`, «Errors». `Illuminate\Contracts\Debug\ExceptionHandler` — a constructor dependency, `$this->exceptionHandler->report($e)` in the `catch` of a specific exception (sends to the configured tracker). Only `Log::warning`/`Log::error` there — `error-not-reported`; an empty `catch` — `error-swallowed-silently`.
13. <a id="response"></a>**Response — `response()->json(...)`, code — second argument when not 200** (`201` — create, `204` — delete; `Symfony\Component\HttpFoundation\Response::HTTP_*`). **No facade macros and mixins** (`Response::ok()`, `Response::created()`, `Response::deleted()` — `Response::mixin(...)`/`macro(...)` in a project provider) (`controller-response-macro`): a hidden global dependency, response format outside the entrypoint.
14. <a id="route-middleware"></a>**Middleware in routes — by string alias** (tag `route-middleware-not-aliased`), not `::class`: the alias is registered in `bootstrap/app.php` → `$middleware->alias([...])` next to the others; the name — in the style of existing ones (`resolve.building`, `auth.admin.permission`).

## Process and performance

15. <a id="octane"></a>**Under Octane no request state in process memory** (tag `octane-state-leak`): a static property, container singleton or field cache depending on the request or user survives the request and leaks to the next — `../backend/patterns/concurrency.md`, «Data race — PHP». The general rule — slot `architecture` (`modularity`), `#no-global-state`. A Guzzle client kept across requests or jobs (a singleton under Octane, a queue worker) keeps its keep-alive connections — `../software/patterns/external-calls.md#connection-reuse`.
16. <a id="big-queries"></a>**Large selections — `chunk()`/`chunkById()`/`cursor()`/`lazy()`**, not `get()` (or `->get()->toArray()`) of the whole set (`../backend/patterns/performance.md`). DB query timeout (tag `query-without-timeout`; the language rule — `../php/conventions.md` item 2a) — `statement_timeout` in the Postgres connection settings (`config/database.php` → `pgsql.server_options`, value from env), not in query code. Laravel reads the `server_options` key from `laravel/framework` 12.70.0 (12.x branch) and 13.33.0 (13.x branch); on a lower version it silently has no effect — the timeout is set by an `Illuminate\Database\Events\ConnectionEstablished` listener (`$event->connection->statement('SET statement_timeout = …')`, value from env) or `ALTER ROLE <role> SET statement_timeout = …` in an infrastructure migration. Behind pgbouncer in transaction mode — only `ALTER ROLE` (startup parameters do not reach the server, `SET` stays on a shared pool connection). N+1 and heavy queries locally — Debugbar or Telescope.
