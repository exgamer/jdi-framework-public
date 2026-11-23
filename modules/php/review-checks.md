# PHP review: checks beyond the rules

Review procedure — `approaches/process/review.md`; security — `security.md`; finding levels — tag catalog (`approaches/process/review-tags.md`, `review-tags.md`; O-24). The project's framework and SDK modules (slot `review.checks`) are read after this file and add their checks.

## Mechanical checks over diff files

`lint.py php` line rules (`grep:*`, the stack engine's `RULES.md` table) print candidates; each is decided here:
1. <a id="array-key"></a>`grep:array-key`, `grep:array-destructure` (`array-key-unchecked`, `conventions.md` item 1) — where the array comes from and whether the key is checked above: external/dynamic without `isset`/`array_key_exists`/`??`/`count`/`=== 1` — a finding; built in the same function, a key checked by input parsing, an index on `array_map`/`array_column` over checked data — not. phpstan `offsetAccess.notFound` does not replace it.
2. <a id="constant-not-enum"></a>`grep:constant-enum-value` (a constant equal to an enum value), `grep:constant-enum-list` (enum cases as a constant) (`constant-not-enum`, `conventions.md` item 2) — the same meaning — the finding names the enum (a list — an enum method); a domain value without an enum — the same tag (create one); field and filter names, settings, technical constants — not; levels — catalog.
3. <a id="strict-types"></a>`grep:strict-types` (`strict-types-missing`).

## Beyond the diff

4. <a id="beyond-diff"></a>**Diverging lists, a new status without a consumer, MR hygiene** — rules are shared, `approaches/process/review.md`, "Beyond the diff"; what to look for in PHP: `match` and mappers by enum (map constants `…Mapper::MAP`); `composer.lock` changes together with `composer.json`; tool caches in the MR — `grep:tool-cache` (`mr-hygiene`).
5. <a id="tools"></a>**Tools.** phpstan (level — `conventions.md` item 4) and the project formatter (`php-cs-fixer`) — via `composer.json` → `scripts`. Run the formatter only on diff files, never on the whole repository; only output on diff files matters. Coverage — `phpstan.neon` → `paths`, `.php-cs-fixer.php` → `in()`: a diff outside coverage — state it explicitly and run at least `php -l` on each file. Tests did not run — say so in the report with the reason; "did not run" is not passed off as "passed".
