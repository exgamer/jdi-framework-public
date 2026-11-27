# Finding tags (Laravel): supplement to the shared catalog

Tags whose mechanism is in Laravel, in any Laravel project. Levels, chain catalog order, security — `approaches/process/review-tags.md`, introduction.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `request-missing-vs-null-not-distinguished` | [ERROR] | Does not distinguish "field not sent" from "sent null" (`sometimes`+`nullable`, `?? null`/`isset` instead of `array_key_exists`) | `conventions.md` item 10 |
| `update-request-optional-fields` | [ERROR] | PUT: a field in `UpdateRequest` is optional (`nullable`/`sometimes` without `present`) — an unsent field is overwritten with `null` | `conventions.md` item 10 (O-10) |
| `validation-bound-duplicates-type-error` | [WARNING] / [ERROR] | An id in a Request has a `max:`/`gt:`/`min:` bound next to `integer` (second error on a non-integer); a project with a legacy contract on error texts — [ERROR] | `conventions.md` item 8a |
| `model-has-eloquent-relations` | [ERROR] | `BelongsTo`/`HasMany` in a model instead of assembly via repositories | `conventions.md` item 5 |
| `status-set-directly` | [ERROR] | Status written bypassing a transition (`->status =`, `status` in `fill()`/`update()`/`create()`) or initial status from the Request | `../backend/architecture/entity.md`, «State transition» (O-28); `conventions.md` item 6 |
| `octane-state-leak` | [ERROR] | Under Octane/Swoole — static or singleton state depending on the request | `../backend/patterns/concurrency.md`, «Data race — PHP»; `conventions.md` item 15 |
| `controller-response-macro` | [ERROR] | Response via a facade macro/mixin (`Response::ok()`, `Response::deleted()`) instead of `response()->json(...)` | `conventions.md` item 13 |
| `route-middleware-not-aliased` | [WARNING] | Own middleware in a route attached by `::class`, not by an alias from `bootstrap/app.php` | `conventions.md` item 14 |
| `controller-auth-via-facade` | [ERROR] | `Auth::id()`/`auth()` deep in a service instead of `$request->user()` in the controller | `conventions.md` item 11 |
| `env-outside-config` | [ERROR] | `env()` outside `config/*.php` and the module's `config.php`: returns `null` after `config:cache` — in code `config()` | `conventions.md` item 2 |
| `foreign-key-implicit` | [ERROR] | A foreign key without explicit `onUpdate()`/`onDelete()` (RESTRICT by default) | `sdk/migrations.md`, «Foreign key constraints»; backend `checklist.md#migration-safe` |
| `drop-index-without-schema` | [ERROR] | `$table->dropIndex()` on a table in its own schema — the schema is omitted, the migration fails outside `search_path` | `sdk/migrations.md`, «Required rules» |
