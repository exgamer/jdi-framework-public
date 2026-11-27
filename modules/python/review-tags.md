# Finding tags (Python language): supplement to the shared catalog

Tags whose mechanism is in the Python language itself, in any project. Levels, chain catalog order, security — `approaches/process/review-tags.md`, introduction. Report names — `tag-names.json`.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `mypy-errors` | [ERROR] | mypy strict errors in diff files; `# type: ignore` without a code (`ignore-without-code`) | `conventions.md#typing` |
| `any-type-leak` | [WARNING] | `Any` in a public signature, a field or a return; `dict[str, Any]` passed between functions instead of a typed object | `conventions.md#no-any` |
| `python-exception-generic` | [WARNING] | `raise Exception(...)` or `RuntimeError` for a business or external error instead of the context's own exception | `conventions.md#exceptions` |
| `exception-chain-lost` | [WARNING] | `raise X` inside `except` without `from err` — the cause is lost from the trace | `conventions.md#exceptions` |
| `blocking-call-in-async` | [ERROR] | A blocking call in `async def`: a sync HTTP or DB client, `time.sleep`, `subprocess.run`, file reads, CPU-heavy work without `asyncio.to_thread` | `conventions.md#async-blocking` |
| `async-task-unmanaged` | [ERROR] | `asyncio.gather` over input without a bound; a `create_task` result not kept, never awaited or cancelled | `conventions.md#async` |
| `python-enum-form` | [WARNING] | Domain values as module string constants or `class X(str, Enum)` instead of `StrEnum`/`IntEnum`; comparison with a string instead of a member | `conventions.md#domain-values` |
| `mutable-default-argument` | [ERROR] | A mutable value or a call as an argument default — one object shared by every call | `conventions.md#mutable-defaults` |
| `assert-as-check` | [ERROR] | `assert` checks input, a permission or a state in application code (removed by `python -O`) | `conventions.md#no-assert`; `security.md`, `#assert-as-check` |
| `naive-datetime` | [WARNING] | A datetime without a timezone: `datetime.now()`, `utcnow()`, `fromtimestamp()` without `tz` | `conventions.md#aware-datetime` |
| `python-dynamic-code` | [ERROR] | `eval()`, `exec()`, `compile()` on a string from data | `security.md`, `#dynamic-code` |
| `insecure-temp-file` | [ERROR] | `tempfile.mktemp()` or a fixed temp path — another process can take the name first | `security.md`, `#insecure-temp-file` |
| `python-format` | [WARNING] | A file not in `ruff format` form or imports not sorted | `style.md`, «Format and imports» |
| `python-naming` | [WARNING] | A name not per PEP 8 | `style.md`, «Names» |
| `python-legacy-syntax` | [INFO] | Old syntax for the project's Python version: `typing.List`, `Optional[X]`, `%`-formatting, `super(Class, self)` | `style.md`, «Modern syntax» |
| `integration-test-unmarked` | [WARNING] | A test with a real DB, network or container without the `integration` marker, or without a skip with a reason when its environment is missing | `structure.md#tests` |
