# Security (Python language): signs in code

Python and standard library calls that violate a measure and that close it. Catalog, measures, levels, how to read — `approaches/process/security.md`, "Security tag catalog"; server measures — `../backend/security.md`. «By program» — a ruff rule of `lint/RULES.md`.

<a id="signs"></a>
## Signs in code

| Tag | Violates | Closes | Measure |
|---|---|---|---|
| <a id="insecure-deserialization"></a>`insecure-deserialization` | `pickle`, `marshal`, `shelve` on any data that crossed a process boundary; `yaml.load` without `SafeLoader` (by program; an import of `pickle` — a candidate: a local cache of own objects in one process is allowed) | `json`, a typed parser; `yaml.safe_load` | `#injection` |
| <a id="dynamic-code"></a>`python-dynamic-code` | `eval()`, `exec()`, `compile()` on a string from data (by program) | a lookup table of allowed operations; `ast.literal_eval` for a literal | `#injection` |
| <a id="command-injection"></a>`command-injection` | `subprocess.*(…, shell=True)`, `os.system`, `os.popen`, `subprocess.getoutput` with input (by program) | `subprocess.run([...])` with a list of arguments, no shell; values from an allowlist; `--` before a value that can start with `-` | `#injection` |
| <a id="sql-injection"></a>`sql-injection` | SQL built by an f-string, `%`, `.format()` or `+` with a value (by program) | bound parameters of the driver; an identifier (column, sort) — from an allowlist map | `#injection` |
| <a id="insecure-temp-file"></a>`insecure-temp-file` | `tempfile.mktemp()` (a race between the name and the file; by program); a fixed path in `/tmp` | `tempfile.NamedTemporaryFile`, `tempfile.mkstemp`, `tempfile.TemporaryDirectory` | `#files` |
| <a id="weak-crypto"></a>`weak-crypto` | `random` for a token, code or password (a candidate by program); `md5`/`sha1` of `hashlib` for a password or a signature (by program); a secret compared with `==` | `secrets.token_urlsafe`, `secrets.randbelow`; argon2 or bcrypt for passwords, HMAC-SHA256 for a signature; `hmac.compare_digest` | `#secrets` |
| <a id="ssrf"></a>`ssrf` | an HTTP call to a URL or host from input; redirects followed without a check | a scheme and host allowlist; the resolved address checked against private, loopback and link-local ranges; redirects off or checked per hop | `#outbound-url` |
| <a id="path-traversal"></a>`path-traversal` | `open()`, `Path(base, name)`, `shutil` with a name from input; `tarfile.extractall`/`zipfile.extractall` without a member check (by program for `tarfile`) | `(base / name).resolve()` then `is_relative_to(base.resolve())` before the call; `tarfile.extractall(filter="data")`; member names checked for `zipfile` | `#files` |
| <a id="assert-as-check"></a>`assert-as-check` | `assert` checks input, a permission or a state in application code — `python -O` removes it (by program) | an explicit `if … : raise …` | `#access` |
| <a id="sensitive-data-in-logs"></a>`sensitive-data-in-logs` | a token, password, `Authorization` header, full request body in `logging`/`print`/an exception message; a secret field in `repr` of a dataclass | a secret type with a masked `repr` and `str`; `field(repr=False)`; a log filter that drops known keys | `#logs` |
| <a id="tls-client-insecure"></a>`tls-client-insecure` | `verify=False` in an HTTP client; `ssl._create_unverified_context()`, `CERT_NONE` (by program) | the default verification; a custom CA bundle by path | `#outbound-url` |
| <a id="hardcoded-secret"></a>`hardcoded-secret` | a password, key or token as a literal in code or a default value of a setting (a candidate by program) | the setting from env or a secret store, no default | `#secrets` |
| <a id="xss"></a>`xss` | a template engine with autoescape off (by program); HTML built by an f-string from input | autoescape on; escape at output | `#html-output` |

## Audit perimeter

Core `audit` mode (`approaches/process/security-audit.md`), step A. No path given — the package roots of `pyproject.toml` (`src/<package>/`; without `src/` — top-level packages with `__init__.py`), without `.venv/`, `tests/`, generated code. Units of distribution between agents — top-level subpackages. A framework module (slot `security`, «Audit perimeter») narrows it. A second opinion on the whole repository — bandit (slot `scanners`, `scanners.json`).
