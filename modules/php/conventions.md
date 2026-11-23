# Coding rules (PHP)

PHP language rules for writing and review, any PHP project with or without a framework. A violation is a review finding with the item's tag; module chain order — `core/contract.md`, "How a role takes a slot".

---

## Data

1. <a id="array-key"></a>**An array element — only after a key check** (tag `array-key-unchecked`). `$arr['key']`/`$arr[0]` on an array not built in this function → Warning and `null` → `TypeError` and 500. Untrusted arrays: `json_decode` of an external API response, queue payload, config and environment variables, request input, CSV/Excel rows, `explode()`/`preg_match()` results, `->toArray()` of a foreign object, a map built from a query result (`$byId[$id]` — the id may be missing).

    By decreasing preference:
    - **A typed object instead of an array**: keys parsed once in one place (DTO of the project's SDK or framework), typed getters further on.
    - Required key: check and **throw a meaningful exception** (type — per the project's SDK conventions) with the field name. Not a silent `?? ''`/`?? 0`.
    - Optional key: `$arr['key'] ?? null` and explicit `null` handling on the next line. `null` is a valid value → `array_key_exists`, not `isset`.
    - Parsing strings: `explode()` — first `count()`/`str_contains`, or `explode(':', $s, 2) + [1 => null]`; `preg_match` — check the result (`=== 1`) before accessing `$m[1]`; first/last element — `$arr[0] ?? null`, `array_key_first()`/`array_key_last()`, not `$arr[count($arr) - 1]`.
    - Map by id: `$byId[$id] ?? throw new …NotFoundException(...)` or `isset($byId[$id])` with branching.

    No check needed for an array built right here (`$row = ['id' => …]; $row['id']`), for `match`/`array_map` over already checked data, and for data whose keys the input parsing already checked. PHPStan catches part (`offsetAccess.notFound` on a known array shape) — review covers the rest.

    ```php
    // bad
    $phone = $payload['user']['phone'];                // Undefined array key → null → TypeError later
    [$prefix, $number] = explode(':', $raw);           // no ':' → Warning, $number = null
    $tariff = $tariffsById[$session->tariff_id];       // tariff deleted — Warning

    // good
    $phone = $payload['user']['phone'] ?? null;
    if ($phone === null) {
        throw new InvalidPayloadException('message has no user.phone');
    }

    if (! str_contains($raw, ':')) {
        throw new InvalidFormatException('expected format prefix:number');
    }

    [$prefix, $number] = explode(':', $raw, 2);
    $tariff = $tariffsById[$session->tariff_id] ?? throw new TariffNotFoundException('session tariff not found');
    ```
2. <a id="domain-values"></a>**Key values — enum, not constants** (tag `constant-not-enum`; case levels — in the catalog; the rule for domain values — `core/style.md`, "Domain values"). Request attribute and header names, cache tags, parameter keys — enum cases (`RequestHeaderEnum::BUILDING_ID`). No constants in interfaces (repository, service). **Domain values** — types, statuses, kinds, providers, actions (`'COWORKING'`, `'PAID'`, `'SUCCESS'`, `'dss'`), including lists of such values — enum cases (`OrderServiceTypeEnum::COWORKING->value`, a list — an enum method: `quantityBased()`), in any layer, including repository and mapper. A value already in an enum is not repeated as a class constant; a domain value without an enum — enum first, then use. **A subset of enum values** ("time-based services", "payable states") — a method of the enum itself (`ServiceTypeEnum::timeBased()`, `OrderStateEnum::payable()`), not a constant listing cases in another class (`private const array PAYABLE_STATES = [OrderStateEnum::PENDING, …]`); the same subset already existing as an enum method or a constant elsewhere — a copy. A subset is a set of values; checking whether an action on a record is allowed (`isDeliverable()`: can it be sent) — not an enum method but a method of the entity, which itself uses the subset (`canArchive()` → `notArchived()`). A plain field/filter name (`'building_id'`, `'name'`) — a string, like other fields. A private class constant is allowed only for a setting an enum cannot express (number, array, default value: `DEFAULT_SORT = ['-id']`, `SLOT_SEARCH_EXTRA_DAYS = 2`), and for a **technical constant** — a DB index or constraint name, SQLSTATE code, buffer size (`DEFAULT_TARIFF_UNIQUE_INDEX`, `UNIQUE_VIOLATION_CODE = '23505'`): not a domain value and not a key, no enum needed.

2a. <a id="query-timeout"></a>**A DB query has a timeout** (tag `query-without-timeout`): set once per connection — the driver's or the database's setting (e.g. Postgres `statement_timeout`), value from the environment — plus a connection timeout; a framework module names its place for the setting.

## Errors

3. <a id="throws"></a>`@throws` on every method that throws.

## Static analysis

4. <a id="phpstan"></a>**phpstan — level not below 5**. Level — from the project's `phpstan.neon` if higher; an error in diff files at the project level and a level 5 error above the project level (project below 5) — tag `phpstan-errors` (levels of both cases — in the catalog). Typing noise of `vendor/` packages (contract instead of class, no `@throws`) — `ignoreErrors` in `phpstan.neon` with a reason comment, not `@phpstan-ignore` in code and not changing code for the analyzer.

## Test speed

- <a id="test-narrow"></a>While editing — one file (`phpunit tests/Unit/…/XTest.php`), `--filter Name` or `--testsuite Unit`; the whole suite — the gate (`selfcheck.py`).
- <a id="test-defects-first"></a>A rerun after a red run — `--order-by=defects --stop-on-failure`: the result cache puts the tests failed last time first.
- <a id="paratest"></a>paratest (`vendor/bin/paratest -p <DF_CPUS>`) — only when the full suite runs over a minute and tests share no state (a DB per process: `TEST_TOKEN` in the database name); otherwise — phpunit.
