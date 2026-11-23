# PHP checklist

Hard PHP language rules, one line each, for any PHP project with or without a framework. How to read and marks **E**/**W**/**I** — `core/checklist.md`, introduction.

## Declarations and dependencies

1. **E** <a id="strict-types"></a>`declare(strict_types=1);` in every file (`strict-types-missing`). — `style.md`, "File header"
1a. **W** <a id="class-header"></a>Every class, interface, trait and enum — a docblock: one line on its purpose (more than the name) + `@author` with the author's name and email; an anonymous migration class — without `@author` (`comment-restates-name`). — core [#comments-text](../../core/checklist.md#comments-text); `style.md`, "Class header"
2. **E** <a id="ext-required"></a>Used PHP extensions (`ext-zip`, `ext-intl`…) are declared in `composer.json` `require`. — `structure.md`, "Composer"
3. **W** <a id="ctor-promotion"></a>Dependencies — constructor promotion: `private readonly Type $name`, one per line, trailing comma. — `style.md`, "Classes"

## Data and errors

4. **E** <a id="array-key"></a>An array element from external data (API response, payload, config, `explode`/`preg_match`, map by id) — only after a key check: `??`/`array_key_exists` with explicit handling or an exception; a silent `?? ''` — no (`array-key-unchecked`). — `conventions.md` item 1
5. **W** <a id="enum-not-const"></a>Keys (attributes, headers, cache tags) and domain values (types, statuses, providers) — enum, not constants; repeating an existing enum value as a constant and constants in interfaces — **E**; a subset of enum values — an enum method, not a `const array` of cases in another class. — software [#data-between-layers](../software/checklist.md#data-between-layers); `conventions.md` item 2
5a. **E** <a id="query-timeout"></a>A DB query has a timeout, set once per connection, plus a connection timeout (`query-without-timeout`). — `conventions.md` item 2a
6. **E** <a id="throws"></a>`@throws` on every method that throws. — `conventions.md` item 3

## Data and errors (language traps)

- **E** <a id="empty-catch"></a>No empty `catch`: the error is rethrown with context or reported; a comment is not handling (`error-swallowed-silently`, by program). — core [#errors-not-ignored](../../core/checklist.md#errors-not-ignored)
- **E** <a id="error-suppress"></a>No `@` before a call: the error is handled or thrown (`error-suppressed`, by program).
- **E** <a id="dynamic-code"></a>No `eval()`, `extract()`, `assert()` with a string (`dynamic-code`, by program).
- **W** <a id="json-throw"></a>`json_decode`/`json_encode` — with `JSON_THROW_ON_ERROR` (`json-error-silent`, candidates by program).
- **W** <a id="strict-compare"></a>`===`/`!==`; `in_array`/`array_search` with `true` (`loose-comparison`, candidates by program).
- **W** <a id="immutable-dates"></a>Dates — `DateTimeImmutable` (`CarbonImmutable`) with an explicit timezone (`mutable-datetime`, candidates by program).

## Code form

7. **I** <a id="match"></a>Early return instead of `else`; choice by value — `match`. — core [#early-return](../../core/checklist.md#early-return); `style.md`, "Code form"
8. **W** <a id="call-chain"></a>A call in an argument and an index on the result (`f([g($x)])[0]`) — split into lines; `array_*` chains → `foreach`/named variables (`nested-call-chain`). — core [#readable](../../core/checklist.md#readable); `style.md`, "Code form"
9. **E** <a id="debug-output"></a>`var_dump()`, `print_r()` for debugging, `ray()` — remove before commit (`debug-output-left`). — core [#no-debug-output](../../core/checklist.md#no-debug-output)

- **W** <a id="modern-php"></a>Modern PHP (the project's version from `composer.json`): classes `final` unless built for extension, DTOs and value objects `readonly`; 8.3+ — `#[\Override]` and typed class constants; precise phpdoc types — `list<T>`, `array{key: T}`, generics — instead of `mixed` and a bare `array` (`php-types-imprecise`). Style — PER Coding Style 2.0 (the successor of PSR-12) unless the project sets its own.

## Checks

10. **E** <a id="phpstan"></a>phpstan — level not below 5 (if the project's is higher — its level); typing noise of `vendor/` packages — `ignoreErrors` in `phpstan.neon` with a reason, not `@phpstan-ignore` in code (`phpstan-errors`). — `conventions.md` item 4
11. **W** <a id="check-silenced"></a>PHP stub forms — `@phpstan-ignore*`, `markTestSkipped`/`markTestIncomplete`, exclusion from coverage, loosening `phpstan*.neon`. — core [#check-silenced](../../core/checklist.md#check-silenced)
12. **E** <a id="class-shape"></a>A class stopped exposing a public property (moved into a data object, e.g. an SDK DataObject; renamed; relocated) — before the report grep all its usages, including `tests/Feature/**`, fakes and anonymous test classes (phpstan usually skips tests; `impact-unhandled-usage`). — core [#impact](../../core/checklist.md#impact)
