# PHP project structure

What the language and Composer dictate in any PHP project. Layers and their dependencies — core (`../backend/architecture/layers.md`); the directory tree, layer paths and new module checklist — from the most specific module of the chain (slots `structure.layers`, `structure.paths`, `structure.new-module` and neighbors — `replace` assembly, `core/contract.md`): without SDK — the framework module, with SDK — the SDK module.

---

<a id="composer"></a>
## Composer

- Autoload — PSR-4 in `composer.json` (`autoload.psr-4`): the namespace mirrors the directory path, one class — one file named after the class.
- Used PHP extensions (`ext-zip`, `ext-intl`, `ext-pcntl`…) are declared in `composer.json` `require` (else runtime `Class "ZipArchive" not found`).
- An application's (service's) `composer.lock` — in the repository (`composer install` from the lock file); a library's (package's) lock file is not committed.

<a id="tests"></a>
## Tests

- Tests — only in the `tests/` tree with a separate namespace in `autoload-dev` (`Tests\`): not in production autoload. A test next to the code (`src/…/Tests/`) falls out of `phpunit.xml` suites and may silently not run.
- Large test data (a bomb, a file of tens of MB) — a sparse file (`ftruncate`) or a stream, not a string in memory (`str_repeat` of 50 MB exceeds `memory_limit` 128M and crashes the suite).
