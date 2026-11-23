# Finding tags (PHP): supplement to the shared catalog

Tags whose mechanism is in the PHP language itself, in any project. Levels, chain catalog order, security — `approaches/process/review-tags.md`, introduction.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `strict-types-missing` | [ERROR] | A PHP file without `declare(strict_types=1);` | `checklist.md`, `#strict-types` |
| `array-key-unchecked` | [ERROR] | Array key or index from external data without a check | `conventions.md` item 1 |
| `constant-not-enum` | [WARNING] / [ERROR] | A key or domain value as a constant instead of an enum, a list of cases as a constant instead of an enum method — [WARNING]; repeating an existing enum value, a constant in a repository/service interface, a copy of an existing subset — [ERROR] | `core/style.md`, "Domain values"; `conventions.md` item 2 |
| `phpstan-errors` | [ERROR] / [WARNING] | phpstan errors in diff files: at the project level — [ERROR]; level 5 above the project level — [WARNING]; `@phpstan-ignore` instead of `ignoreErrors` for `vendor/` noise — [ERROR] | `conventions.md` item 4 |
| `error-suppressed` | [ERROR] | The `@` operator hides a warning or error instead of handling it | `checklist.md`, `#error-suppress` |
| `dynamic-code` | [ERROR] | `eval()`, `extract()` or `assert()` on a string: code or variable names from data | `checklist.md`, `#dynamic-code` |
| `json-error-silent` | [WARNING] | `json_decode`/`json_encode` without `JSON_THROW_ON_ERROR` and without an error check — invalid JSON becomes `null` | `checklist.md`, `#json-throw` |
| `loose-comparison` | [WARNING] | `==`/`!=` or `in_array`/`array_search` without strict `true` where types can differ | `checklist.md`, `#strict-compare` |
| `mutable-datetime` | [WARNING] | A mutable `DateTime` or a date without an explicit timezone | `checklist.md`, `#immutable-dates` |
| `php-types-imprecise` | [WARNING] | `mixed` or a bare `array` where the shape is known (`list<T>`, `array{…}`); a class open for extension or mutable without a reason | `checklist.md`, `#modern-php` |
