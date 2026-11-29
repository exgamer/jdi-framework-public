# Module laravel: the Laravel framework

Framework rules for any Laravel project, with or without an SDK: Eloquent, Query Builder, FormRequest, container, config, routes and middleware, Octane. Stands on `php` (`requires`; `../php/README.md`). An SDK on top of Laravel — its own module. A role reads `layers` slots (checklist, conventions, style, tags, structure) down the chain `php` → `laravel` → SDK; on conflict the more specific module wins. `sdk.topics` topics are merged by key: the SDK's topic with the same key wins.

| File | Contents |
|---|---|
| `checklist.md` | framework **checklist**: hard rules one line each with anchors — developer and review use it with the core, PHP and SDK checklists |
| `structure.md` | Laravel application files (`bootstrap/app.php`, `config/`), module config via `mergeConfigFrom()`; without SDK — layers, paths, new module, tests, service without worker mode |
| `conventions.md` | framework rules: container, `env()`, queries and models, FormRequest, PUT, permissions and user, errors and response, routes, Octane, large selections |
| `style.md` | formatting of Laravel models and queries |
| `review-tags.md` | review finding tags whose mechanism is in Laravel, with level; shared catalog — `approaches/process/review-tags.md` |
| `sdk/model.md` | topic `model`: Eloquent model — what is allowed in it and what is not |
| `sdk/migrations.md` | topic `migrations`: migration file structure, foreign keys, ALTER with data, data migration |
| `security.md` | vulnerability signs in Laravel code (measure — core) |
| `map.py` | part of the project map (slot `map.build`, after part `php`): `Domains/` layout, routes → controllers (`[X::class, 'm']`, `X::class`, `'X@m'`, any quotes; `resource`/`apiResource` — the standard action set with `only`/`except`; group prefixes and file includes, `routes/api.php` — `apiPrefix` or `api`), commands, queue jobs, migrations → model module; tables with columns from Schema builder migrations (`up()` only, files by name: `create`, `table`, `drop`, `rename`, `dropColumns`, column helpers; a table name — literal, `$this->prop`, `self::`/`static::` constant, a local variable of `up()`). Does not recognize (grep): raw SQL in `DB::statement`, a table name from config, `Route::controller()->group`, `Route::match`, `Route::view`/`redirect`, routes from variables and loops |
| `review-checks.md` | review checks beyond the rules: what to look for beyond the diff |
| `examples/tariff/` | Laravel **reference example** without SDK: the "tariff" slice with core layers in `app/` (`examples/tariff/README.md`); run — `php-check/run.sh` |
| `php-check/` | the stand of the reference example: phpunit and phpstan in docker, `php-check/run.sh` (slot `module.selfcheck`); the stand — `php-check/README.md` |
| `lint/` | analyzer profile `laravel` for `tools/lint/lint.py php` (slot `lint.engine`; engine and shared PHP rules — module `php`): Laravel phpstan rules and neon entries `lint/profile.py`, routes `lint/php_routes.py`, line rules `lint/greps.json`, rule table `lint/RULES.md`; the audit's Larastan in Docker `lint/larastan_scan.py` (slot `scanners`, `scanners.json`) |

In a project with an SDK, the layer, path and new-module layout is set by the SDK module (slots `structure.*` — `replace`); the reference example is its own.
