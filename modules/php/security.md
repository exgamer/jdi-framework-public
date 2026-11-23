# Security (PHP language): signs in code

PHP and standard library calls that violate a measure and that close it. Catalog, measures, levels, how to read — `approaches/process/security.md`, "Security tag catalog".

<a id="signs"></a>
## Signs in code

| Tag | Violates | Closes | Measure |
|---|---|---|---|
| <a id="command-injection"></a>`command-injection` | `exec()`, `shell_exec()`, `system()`, `passthru()`, `proc_open()`, backticks with unescaped user input | `escapeshellarg()` on every argument, values — from an allowlist | `#injection` |
| <a id="path-traversal"></a>`path-traversal` | a path from input in `file_get_contents()`/`fopen()`/`unlink()`/`include` without a check against leaving the base; `realpath`/`mkdir` with `\0` throw `\ValueError` — a check after the FS call is too late; `fopen($p, 'x')` dereferences a dangling symlink | the resulting path — inside the `realpath` of the base (nearest existing ancestor); checks before FS calls; before writing — `is_link()` and `file_exists()` on the target | `#files` |
| <a id="insecure-deserialization"></a>`insecure-deserialization` | `unserialize(...)` on user input (body, cookie, data the client can tamper with) | `json_decode`; data the client can tamper with is never passed to `unserialize`, whatever `allowed_classes` (it does not close attacks on the parser itself); `allowed_classes` — only for trusted data | `#injection` |
| <a id="secret-in-build-artifact"></a>`secret-in-build-artifact` | CI puts `auth.json` from `$COMPOSER_AUTH` into the build context, `COPY . .` in the Dockerfile bakes it into a layer | `.dockerignore`/`rm` before `COPY` | `#secrets` |
| <a id="weak-crypto"></a>`weak-crypto` | `md5()`/`sha1()` for password hashing; `rand()`/`mt_rand()`/`uniqid()` for a token, confirmation code, password; comparing a secret with `==`/`===` | `password_hash()`/`password_verify()` (bcrypt/argon2); `random_bytes()`/`random_int()`; `hash_equals()` — constant-time comparison | `#secrets` |
| <a id="sensitive-data-in-logs"></a>`sensitive-data-in-logs` | a password/token parameter without marking — the value gets into the exception trace → log/tracker | `#[\SensitiveParameter]` on password/token parameters | `#logs` |
| <a id="decompression-bomb"></a>`decompression-bomb` | the limit is compared with `statIndex()['size']` or the archive size — a forged `size` bypasses it; `ZipArchive::extractTo`/`getFromName` do not limit output or check CRC; `getFromName($n, 0)` — no limit | stream reading via `getStreamIndex` in chunks with an own length counter, `crc32b`; read until an empty chunk, not until `feof()` (libzip checks CRC/HMAC on the read after the end) | `#files` |
| <a id="symlink-following"></a>`symlink-following` | traversal for archiving follows symlinks (`RecursiveDirectoryIterator` with `FOLLOW_SYMLINKS`, `is_file()` on a symlink); on extraction a symlink entry (unix mode in `external attributes`, regardless of `opsys`) is not rejected | — | `#files` |

## Audit perimeter

Core `audit` mode (`approaches/process/security-audit.md`), step A. No path given — the code roots of `composer.json` (`autoload.psr-4`; usually `src/` or `app/`), without `vendor/`. Units of distribution between agents — top-level namespaces. A framework or SDK module (slot `security`, «Audit perimeter») narrows it.
