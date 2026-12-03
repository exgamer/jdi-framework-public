# php-check — running PHP reference examples (laravel module stand)

Runs PHP reference examples: phpunit (unit, feature; for laravel — also integration on Postgres), phpstan (larastan with the framework rules of the reference example's profile) and routes (`modules/laravel/lint/php_routes.py`, on the host). Run after every edit of a PHP reference example or analyzer rules (Step 3a of framework maintenance).

| Reference example | What it is | Stand set | Working dir in the container | Packages |
|---|---|---|---|---|
| `laravel` | `modules/laravel/examples/tariff` — a whole Laravel application without SDK, profile without a flag | the reference example's own files: `composer.json`, `phpstan.neon`, `phpunit.xml`, `tests/TestCase.php` (the stand adds nothing) | `/jdi/cache/php-check-laravel` (volume `jdi_php`) | Packagist only, no token needed |

## Run

```bash
modules/laravel/php-check/run.sh                 # laravel reference example; + pint --test (the example's formatter)
modules/laravel/php-check/run.sh --install       # reinstall vendor
DF_CPUS=4 modules/laravel/php-check/run.sh       # phpstan processes (default a quarter of the cores); phpunit and phpstan — with nice
TEST_DATABASE_URL=postgres://user:pass@<host as seen from the container>:5432/<empty DB> modules/laravel/php-check/run.sh
modules/laravel/php-check/run.sh --stand <stand dir> [--install]   # reference example of a module standing on laravel (its stand.sh)
```

A project not mounted into the PHP container: `run.sh [--stand <dir>] --project <dir>` copies its sources (no `vendor`, `.git`, `node_modules`, `storage`, task folders of both layouts — `workdir.task_prefixes()`, `.jdi`) to the work folder `/jdi/work/<task>-<run>` of the container (a space of `modules/software/run_env.py`: a `created` record with cleanup `run-end`, owner — the process that called the script; removed when it ends, at once by `run_env.py drop --id <record>`, and by the script itself when the run fails; a project of `untrusted_code` — exit 2, nothing is created), gives it a copy of the stand's installed `vendor` and its own autoload, runs nothing and prints `stand dir: <dir>`; exit 3 — the stand's `vendor` does not fit the project's `composer.json` (`compat.py`: a package missing or its version outside the constraint). `tools/selfcheck/selfcheck.py --container` calls it itself (slot `verify.stand`).

An SDK module's reference example runs with the same script: its `php-check/run.sh` calls this one with `--stand <its dir>`; its `stand.sh` sets the reference example, working dir, subproject, routes profile, copying (`stand_copy`) and composer authorization (`stand_auth`); two runs of one stand wait for each other (`timeout <s> flock -x /jdi/locks/<stand>.lock` in the container — busybox `flock` has no `-w` —, `DF_STAND_WAIT` seconds, default 1800; then exit 2), stands of different examples do not.

`--install` runs only after the user's confirmation: stop `php-check-install` in `modules/php/guard.json` (hooks of a project or of the framework repository — `install.sh --maintainer`).

- `PHP_CONTAINER` — a running container with PHP >= 8.3, composer and the folder `/jdi` (volume `jdi_php`). Not set — the service `php` of the shared compose project `jdi/` (`modules/php/lint/php_container.py stand`; no foreign container is chosen). No Docker folder chosen — exit 2 with the command `python3 modules/software/run_env.py docker-dir <folder>`.
- Package repository token (if an SDK module's reference example needs it) — variables of its `stand.sh`; not written to stand files, passed into the container via the `docker exec` environment, not as an argument.
- `TEST_DATABASE_URL` — `laravel` only: a separate empty Postgres DB for integration tests (`tests/Integration`; migrations and table cleanup — the tests themselves), the address as the container sees it. Not set — integration tests are skipped with a reason. Do not point it at the shared development DB.
- `TESTS_ONLY=1` / `PHPSTAN_ONLY=1` — only phpunit / only phpstan, formatter (pint; php-cs-fixer — a stand with `CSFIX_PATHS`) and routes.
- Exit code: `0` — all passed, `1` — tests, phpstan, the formatter or the routes check failed, `2` — environment not ready (container not running, no token to install an SDK module example's vendor, no network).
- The reference example has no lock file: dependencies are installed fresh within `^` on each vendor install.

The reference example is copied to the stand's cache folder on every run, `vendor` stays there between runs; php-cs-fixer — `/jdi/cache/csfix`. Nothing goes to the container's `/tmp`; the caches are removed by command: `python3 modules/software/run_env.py prune php`. Nothing is returned to the repository.

Reference example `laravel` — a whole application (`bootstrap/app.php`, `config/`, own `phpstan.neon` with the profile without a flag); commands — as in section «Checks» of its README.

Each profile rule is proven by a deliberate violation on its reference example (maintenance proof `lint-proof/php.py laravel` (an SDK module's reference example — `lint-proof/php.py <its name>`), after the run).

Not checked: without `TEST_DATABASE_URL` — repository queries and migrations on Postgres; the `Dockerfile` image (built separately, `docker build`).
