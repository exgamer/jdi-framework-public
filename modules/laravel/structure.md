# Laravel application structure

Framework files of any Laravel application and what is registered where. Layers and dependencies — core (`../backend/architecture/layers.md`). Below — the layout without SDK (reference example `examples/tariff/`). In a project with an SDK the layout slots (`structure.*`) come from the SDK module (assembly `replace`, `core/contract.md`). «Application files», «Module config» and «Service without worker mode» hold with an SDK too. Composer and language-level tests — `../php/structure.md#composer`.

---

<a id="app-files"></a>
## Application files

| File | Contents |
|---|---|
| `bootstrap/app.php` | application assembly: routes, middleware aliases (`$middleware->alias([...])`, `conventions.md` item 14), exception handling |
| `config/*.php` | application config: the only place `env()` is read (`conventions.md` item 2) |
| `config/database.php` | DB connections; `statement_timeout` of the `pgsql` connection — `server_options`, value from env (`../backend/patterns/performance.md`; Laravel version and pgbouncer — `conventions.md` item 16) |
| `app/Http/Controllers/Controller.php` | the application's base controller: controllers extend it until the project SDK has its own |

<a id="module-config"></a>
## Module config

Module settings — a `config.php` file in the module directory (an array with `env()`), included by the module provider via `mergeConfigFrom()` (goes into `config:cache`), read via `config('…')`.

<a id="layers"></a>
## Layers and dependencies (no SDK)

A layer is a directory under `app/`, a class `use` is a dependency. Directions — `../backend/architecture/layers.md`; in Laravel without SDK:

| Namespace | Knows | Does not know |
|---|---|---|
| `App\Domains\{Domain}\{Module}` | language, `App\Common`, `App\Core` (exceptions, mechanics ports) | other domains and sibling modules of its domain, `App\Workflows`, `App\Infrastructure` (incl. Eloquent models), `App\Entrypoints`, facades `DB`, `Auth` |
| `App\Workflows\{Domain}\{Module}` | domains, `App\Common`, `App\Core` | other workflows, `App\Entrypoints`, facades `DB`, `Auth` |
| `App\Infrastructure\{Tech}\…` | domains (entities, interfaces), `App\Core`, Eloquent, `Http` — only via `App\Core\Http\Client` | `App\Entrypoints`, workflow (except a port interface — P-21) |
| `App\Entrypoints\{Context}\…` | domains, workflow, `App\Core` | `App\Infrastructure` — the response gets a domain entity, not a model |
| `App\Common` | language | everything else |
| `App\Core` | Laravel, external packages | domains, workflow, entrypoints, infrastructure |
| composition: `bootstrap/app.php`, `bootstrap/providers.php`, `App\Providers`, `config/` | everything | — |

Checked by phpstan (phpat, framework rules — `tools/lint/lint.py php` with profile `laravel`, in the reference example `phpstan-rules.neon`).

<a id="layer-contents"></a>
## What each layer holds

- **Domain** `app/Domains/{Domain}/{Module}/` — `Entities/` (an entity is a plain class: stateless fields `public readonly`, state private with getters, transitions — methods, initial state — `create()`, loading from storage — a constructor for mappers), `DTO/` (`readonly` classes; owner scope — `?list<int>`, null — unrestricted, only as an explicit argument), `Repositories/` (interfaces of repositories and external system ports: not found — `null`, transition — `bool` of a conditional UPDATE), `Services/` (`{E}Service` + `{E}ServiceInterface`), `Commands/`, `Queries/`, `Validators/` (static value checks: errors by field, the caller throws), `Exceptions/` (subclasses of `App\Core\Exceptions` of the needed kind), `Enums/`. Transaction — `App\Core\Database\TransactionManagerInterface::run()`.
- **Workflow** `app/Workflows/{Domain}/{Module}/{Action}Workflow.php` — `execute(DTO)`, only for two or more domains.
- **Infrastructure** — `app/Infrastructure/Postgres/{Domain}/{Module}/{Models,Repositories,Mappers}/` (model — only table mapping: `$table` with schema, `$fillable` without state fields, `$casts`, no relations, scopes or state methods; repository — one query per method, returns entities via the mapper); `app/Infrastructure/Postgres/Database/` (transaction manager, readiness probe); `app/Infrastructure/Http/{Provider}/{Product}/` (external service adapter over `App\Core\Http\Client\HttpClient` — endpoint and response parsing); `app/Infrastructure/{Tech}/{Domain}/{Module}/` (another technology: JWT, broker).
- **Entrypoint** `app/Entrypoints/{Context}/{Domain}/{Module}/` — `routes.php` (group: `api.response`, `auth:<guard>`, scope middleware; permission — `can:<permission>` on each route; `{id}` without `whereNumber`), `Http/Controllers/` (thin: FormRequest → mapper → one call → `response()->json()`; OpenAPI attributes with all codes), `Http/Requests/` (format in `rules()`, path id — in the rules via the base `RouteIdRequest`), `Http/Mappers/`, `Http/Responses/` (JsonResource over the entity). Shared per context — `app/Entrypoints/{Context}/Http/{Middleware,Auth}/`, `Enums/` (permissions, request attributes). Service endpoints — context `System` (`Health`, `ApiDocs`).
- **Registration** — `bootstrap/app.php` (context routes — `Route::group([], …/routes.php)`, middleware aliases, global `Core` middleware, exception handler → `ApiExceptionRenderer`), `App\Providers\*` (interface bindings, settings — into the constructor via `App\Core\Config\RequiredConfig`; guard — `Auth::viaRequest`, permissions — `Gate::define` for each value of the permissions enum).
- **`app/Core/`** — technical mechanics without a domain (`core/style.md`, «Technical mechanics — as a component»): API response and errors, middleware (request id, headers, request log, JSON body), external service HTTP client, reading required config, pagination, transaction and readiness ports, logging.

<a id="paths"></a>
## Path layout

<a id="paths-table"></a>

| What | Path |
|---|---|
| Domain | `app/Domains/{Domain}/{Module}/` |
| Shared among modules of one domain | `app/Domains/{Domain}/Common/` |
| Shared business glossary | `app/Common/` |
| Workflow | `app/Workflows/{Domain}/{Module}/` |
| DB model, repository, mapper | `app/Infrastructure/Postgres/{Domain}/{Module}/{Models,Repositories,Mappers}/` |
| External service client | `app/Infrastructure/Http/{Provider}/{Product}/` |
| Another technology adapter | `app/Infrastructure/{Tech}/{Domain}/{Module}/` |
| Module routes and HTTP | `app/Entrypoints/{Context}/{Domain}/{Module}/routes.php`, `…/Http/` |
| Context middleware and guard | `app/Entrypoints/{Context}/Http/{Middleware,Auth}/` |
| Health, ready, API schema | `app/Entrypoints/System/{Health,ApiDocs}/` |
| Mechanics without a domain | `app/Core/{Topic}/` |
| Providers | `app/Providers/` |
| Migrations | `database/migrations/` |
| API documentation | `api/openapi.json` (`composer api-docs`) |
| Tests | `tests/{Unit,Feature,Integration}/`, shared — `tests/{Fakes,Support}/`, data — `tests/testdata/` |

`{Context}` — audience (`Admin`, `Client`, `Integration`; service — `System`).

<a id="new-module"></a>
## New module

**Skeleton first** — `python3 {DF}/tools/gen/gen.py module <project root> --to <Domain>/<Module> --name <TypeName>` (`<Module>` — the TypeName, as the etalon's `Billing/VatRate`; `--plural` if not `+s`; `--dry` — the list): the etalon's sample module (slot `structure.sample`) copied into every layer below with the names replaced; the bindings, `use` lines (sorted), the routes file in `bootstrap/app.php` and the permissions — after the project's last lines of that form (none — `NOT REGISTERED`, by hand); `MISSING` — a class of the etalon the project lacks. Then `composer api-docs`, the meaning (fields, rules, the migration's columns, tests' cases, comments). Plan row — `planning.md#skeleton`.

**Required:**
- [ ] `app/Domains/{Domain}/{Module}/Entities/`, `Repositories/{E}RepositoryInterface.php`, `Services/{E}Service.php` + `{E}ServiceInterface.php`, `Exceptions/`
- [ ] `app/Infrastructure/Postgres/{Domain}/{Module}/Models/{E}Model.php`, `Repositories/{E}Repository.php`, `Mappers/{E}Mapper.php`
- [ ] `app/Entrypoints/{Context}/{Domain}/{Module}/routes.php` and `Http/{Controllers,Requests,Mappers,Responses}/`; the routes file — in `bootstrap/app.php`
- [ ] bindings in the domain provider (`app/Providers/{Domain}ServiceProvider.php`, in `bootstrap/providers.php`); a new permission — a value of the context permissions enum (the Gate is defined from it)
- [ ] OpenAPI attributes, `composer api-docs`; a new setting — `config/*.php` and `.env.example`
- [ ] migration `database/migrations/{YYYY_MM_DD_HHMMSS}_{what_it_does}.php` if the schema changes

**As needed:**
- [ ] `DTO/`, `Validators/`, `Commands/`, `Queries/`, `Enums/` in the domain; `TransactionManagerInterface` — more than one modifying query
- [ ] `app/Infrastructure/Http/{Provider}/{Product}/` — external service over `App\Core\Http\Client\HttpClient`
- [ ] `app/Workflows/{Domain}/{Module}/{Action}Workflow.php` — a scenario of two or more domains
- [ ] a component `app/Core/{Topic}/` — only for mechanics not yet in `Core` or Laravel

<a id="tests"></a>
## Tests

- `tests/Unit` — domain, workflow, adapters, `Core` mechanics; dependencies — fakes by interface (`tests/Fakes`: in-memory repositories with the same semantics as Postgres: scope, conditional transitions, unique index); `Http::fake`, `Sleep::fake` — for an external service client.
- `tests/Feature` — HTTP through the whole application (`Tests\TestCase` on `bootstrap/app.php`): routes, guard, Gate, scope, error codes and format, headers, API schema ↔ routes; storages — fakes via `$this->app->instance()`, JWT — real, signed with a test key from `tests/testdata/`.
- `tests/Integration` — repositories and migrations on a separate empty DB (`TEST_DATABASE_URL`): migrations once per run, tables cleared before each test; without the variable — `markTestSkipped('…')` with a reason. `RefreshDatabase`/`migrate:fresh` on a shared DB — only on "yes" (`checklist.md` item 20).

<a id="service"></a>
## Service without worker mode

Service requirements — `../backend/architecture/service.md`; PHP without worker mode (FPM, FrankenPHP classic) has no process start:
- a required setting is checked when building the component that reads it (reference example — `App\Core\Config\RequiredConfig`): missing — 500 and all problems logged at once, not just the first;
- build version and commit — in the `/health/*` response (`APP_VERSION`, `APP_COMMIT` from the image); "log on start" does not apply;
- DB connection — per request: no pool, limits — `statement_timeout` and the connection timeout in `config/database.php`;
- graceful shutdown and server timeouts — web server settings (`grace_period`, `timeouts`), not code;
- `config:cache` and `route:cache` — at container start, not at image build (it bakes in build env values, incl. conditional routes `config('api-docs.enabled')`);
- metrics — only with a shared counter store.
- An API without pages: session and cache the service does not need — `array` (`SESSION_DRIVER`, `CACHE_STORE`; Laravel 12+ default `database` fails without `sessions`/`cache` tables); a guest without a token — 401, not a redirect to `route('login')` (`redirectGuestsTo(fn () => null)` in `bootstrap/app.php`).
