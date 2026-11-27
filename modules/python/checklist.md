# Python checklist

Hard Python language rules, one line each, for any Python project with or without a framework. How to read and marks **E**/**W**/**I** — `core/checklist.md`, introduction. «By program» — `tools/lint/lint.py python` catches it (`lint/RULES.md`).

## Types and data

1. <a id="typing"></a>**E** Every function, method and module attribute has type hints; mypy strict passes on the diff files (`mypy-errors`, by program). — `conventions.md#typing`
2. <a id="no-any"></a>**W** No `Any` in a public signature, a field or a return; external data is parsed into a typed object at the edge (`any-type-leak`). — software [#api-dto](../software/checklist.md#api-dto); `conventions.md#no-any`
3. <a id="data-between-layers"></a>**E** Between layers — a dataclass or a typed class, not a `dict` of fields (`write-array-instead-of-dto`). — software [#data-between-layers](../software/checklist.md#data-between-layers); `conventions.md#data-between-layers`
4. <a id="domain-values"></a>**W** Domain values — `StrEnum`/`IntEnum` members, not string constants or `(str, Enum)` (`python-enum-form`). — `conventions.md#domain-values`
5. <a id="aware-datetime"></a>**W** Dates — timezone-aware: `datetime.now(UTC)`, no `utcnow()` (`naive-datetime`, by program). — `conventions.md#aware-datetime`

## Errors

6. <a id="exceptions"></a>**W** Own exception hierarchy per context; no `raise Exception(...)` for a business or external error (`python-exception-generic`, by program). — software [#error-kinds](../software/checklist.md#error-kinds); `conventions.md#exceptions`
7. <a id="no-swallow"></a>**E** No bare `except:`, no `except Exception: pass`; a broad catch only at an entry boundary, with `logging.exception` or a re-raise (`error-swallowed-silently`, by program). — core [#errors-not-ignored](../../core/checklist.md#errors-not-ignored); `conventions.md#exceptions`
8. <a id="exception-chain"></a>**W** `raise X from err` inside `except` (`exception-chain-lost`, by program). — `conventions.md#exceptions`
9. <a id="no-assert"></a>**E** No `assert` for input or state checks in application code (`assert-as-check`, by program). — `conventions.md#no-assert`

## Async and I/O

10. <a id="async-blocking"></a>**E** No blocking call in `async def`: sync clients, `time.sleep`, `subprocess.run`, file reads, CPU-heavy work — `asyncio.to_thread` or a sync path (`blocking-call-in-async`, by program in part). — backend [#async-lifecycle](../backend/checklist.md#async-lifecycle); `conventions.md#async-blocking`
11. <a id="async-tasks"></a>**E** `asyncio.gather` over input — bounded (a semaphore, chunks, `TaskGroup`); a `create_task` result is kept and awaited or cancelled (`async-task-unmanaged`). — backend [#async-lifecycle](../backend/checklist.md#async-lifecycle); `conventions.md#async`
12. <a id="timeouts"></a>**E** Every I/O has a timeout: an HTTP client, a DB statement, `asyncio.timeout()` around a composite wait (`external-call-without-timeout`). — software [#external-call](../software/checklist.md#external-call); `conventions.md#timeouts`

## State and config

13. <a id="global-state"></a>**E** No mutable module-level state: no module `dict`/`list` cache, no `global`, no mutable class attribute (`global-mutable-state`, by program in part). — software [#global-state](../software/checklist.md#global-state); `conventions.md#global-state`
14. <a id="mutable-defaults"></a>**E** No mutable value or call as an argument default (`mutable-default-argument`, by program). — `conventions.md#mutable-defaults`
15. <a id="config"></a>**E** Settings — read once at startup into a typed object; a missing required value stops the start (`config-missing-validation`). — software [#config-fail-fast](../software/checklist.md#config-fail-fast); `conventions.md#config`

## Code form

16. <a id="debug-output"></a>**E** No `print()`, `pprint()`, `breakpoint()`, `pdb` left in code; `print` in `scripts/` — CLI output, allowed (`debug-output-left`, by program). — core [#no-debug-output](../../core/checklist.md#no-debug-output)
17. <a id="form"></a>**W** The file is in `ruff format` form; imports are sorted (`python-format`, by program). — `style.md`, «Format and imports»
18. <a id="naming"></a>**W** Names per PEP 8 (`python-naming`, by program). — `style.md`, «Names»
19. <a id="modern"></a>**I** Syntax of the project's Python version: `list[int]`, `X | None`, f-strings (`python-legacy-syntax`, by program). — `style.md`, «Modern syntax»

## Checks and tests

20. <a id="check-silenced"></a>**W** Python silencer forms: `# noqa` without a code and reason, `# type: ignore` without a code and reason, `# pragma: no cover`, a skip without a reason, a weakened `[tool.ruff]`/`[tool.mypy]` (`check-silenced`, by program). — core [#check-silenced](../../core/checklist.md#check-silenced)
21. <a id="integration-marked"></a>**W** A test with a real DB, network or container — marked `integration` and skipped with a reason when its environment is missing (`integration-test-unmarked`). — `structure.md#tests`
22. <a id="test-wait"></a>**W** A test waits for a condition, not with `time.sleep`/`asyncio.sleep` (`test-fixed-sleep`, by program). — `structure.md#tests`
