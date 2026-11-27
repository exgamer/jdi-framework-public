# Python coding rules

Python language rules for writing and review, any Python project with or without a framework. A violation is a review finding with the item's tag; module chain order — `core/contract.md`, "How a role takes a slot". The framework module over `python` adds its forms.

---

## Types and data

1. <a id="typing"></a>**Type hints everywhere** (tag `mypy-errors`). Every function, method and module attribute has hints. mypy strict passes on the diff files: `tools/lint/lint.py python` runs it in the project environment with the framework's config. A project config that is stricter — its own. Tests, scripts, migrations — typed where useful, not strict: annotations are not demanded there, the other checks stay. `# type: ignore[<code>]` with a reason only for a gap in a library without types; a gap in own code — fix the type.

2. <a id="no-any"></a>**No `Any` leaks** (tag `any-type-leak`; software [#api-dto](../software/checklist.md#api-dto)). `Any` is not in a public signature, a field or a return. External data (a response, a message, a file) is parsed into a typed object at the edge; inside — only typed objects. An unknown value — `object` and narrowing with `isinstance`. `dict[str, Any]` between functions — a typed class instead.

3. <a id="data-between-layers"></a>**Data between layers — typed objects** (tag `write-array-instead-of-dto`; software [#data-between-layers](../software/checklist.md#data-between-layers)). A command, a result, a domain value — `@dataclass(frozen=True, slots=True)` or a typed class, not a `dict` of fields. A partial update tells «not sent» from `None`: a sentinel or a set of sent fields, not `None` for both (backend [#put-full](../backend/checklist.md#put-full)).

    ```python
    # bad
    def create(data: dict) -> dict: ...

    # good
    @dataclass(frozen=True, slots=True)
    class CreateTariff:
        name: str
        price: Decimal

    def create(cmd: CreateTariff) -> TariffView: ...
    ```

## Errors

4. <a id="exceptions"></a>**Own exception hierarchy** (tags `python-exception-generic`, `error-swallowed-silently`, `exception-chain-lost`; core [#errors-not-ignored](../../core/checklist.md#errors-not-ignored), software [#error-kinds](../software/checklist.md#error-kinds)).
    - Each context has a base error (`class BillingError(Exception)`) and specific errors under it. The domain error knows no transport.
    - Raise a specific error, not `Exception` or `RuntimeError`.
    - Inside `except` — `raise X from err`: the cause stays in the trace. `from None` — only when the cause is noise for the reader.
    - Catch only the error the code acts on. No bare `except:`. No `except Exception: pass`, `continue` or `return None`.
    - A broad catch (`except Exception`) — only at an entry boundary: a request handler table, a worker loop.
    - There — `logging.exception` with context, then a re-raise or a mapped answer.

    ```python
    # bad
    try:
        rate = client.fetch(code)
    except Exception:
        rate = None

    # good
    try:
        rate = client.fetch(code)
    except RateNotFound:
        return None
    except UpstreamError as err:
        raise PricingUnavailable(code) from err
    ```

5. <a id="error-reported"></a>**A deliberately not propagated error** (`core/style.md#error-reported`) — `logging.exception` and the project's error tracker call in the same `except`; a log alone is not enough.

## Async

6. <a id="async-blocking"></a>**No blocking call in `async def`** (tag `blocking-call-in-async`; backend [#async-lifecycle](../backend/checklist.md#async-lifecycle)). Blocking: a sync HTTP or DB client, `time.sleep`, `subprocess.run`, `open()` of a large file, password hashing and other CPU-heavy work. Use the async client, `asyncio.sleep`, `asyncio.create_subprocess_exec`. A sync library without an async form — `await asyncio.to_thread(...)`. The analyzer catches the known calls; a blocking call of a project or library function — by eye.

7. <a id="async"></a>**Tasks are bounded and owned** (tag `async-task-unmanaged`; `../backend/patterns/async.md`). `asyncio.gather` over input data — under an `asyncio.Semaphore` or in chunks of a fixed size. Prefer `asyncio.TaskGroup`: it cancels the other tasks on an error. A `create_task` result is kept; the owner awaits or cancels it on shutdown (a dropped task can be collected mid-run). Work after the response — the owner decides (the entry point, the runner), not a service.

8. <a id="timeouts"></a>**Timeouts on every I/O** (tags `external-call-without-timeout`, `query-without-timeout`; software [#external-call](../software/checklist.md#external-call)). An HTTP client — a timeout set once on the shared client. A DB — a statement timeout per connection and a pool timeout. A composite wait (several calls, a retry loop) — `async with asyncio.timeout(...)`. A retry — only for an idempotent call, with a cap and jitter.

## Values and state

9. <a id="domain-values"></a>**Domain values — enums** (tag `python-enum-form`; `core/style.md`, «Domain values»). Types, statuses, kinds — `enum.StrEnum` (strings) or `enum.IntEnum` members, not module string constants and not `class X(str, Enum)`. A subset of values — a method of the enum. Compare by member (`status is TariffStatus.ACTIVE`), not by a string. A setting or a technical name (an index name, an error code) — a plain constant.

10. <a id="global-state"></a>**No mutable module-level state** (tag `global-mutable-state`; software [#global-state](../software/checklist.md#global-state)). Forbidden: a module `dict`/`list`/`set` written after import (a cache, a registry, a counter), a `global` statement, a mutable class attribute shared by instances. `functools.cache` — only on a pure function or on reading settings once. State belongs to an object the composition root creates and passes.

11. <a id="mutable-defaults"></a>**No mutable default arguments** (tag `mutable-default-argument`). `def f(items=[])`, `def f(at=datetime.now())` — the value is created once and shared by every call. Use `None` and create the value in the body; a dataclass field — `field(default_factory=list)`.

12. <a id="config"></a>**Config — fail fast** (tag `config-missing-validation`; software [#config-fail-fast](../software/checklist.md#config-fail-fast), backend [#config-required](../backend/checklist.md#config-required)). Read settings once at startup into a typed object. A missing or broken required value — an error at start, not a default. Code gets values from that object, not from `os.environ`/`os.getenv`. A secret is a typed value that does not print in `repr` and logs.

13. <a id="no-assert"></a>**No `assert` for checks** (tag `assert-as-check`). `python -O` removes `assert`: an input, permission or state check by `assert` disappears in production. Raise an error. `assert` — in tests and for a type narrowing the checker needs. `lint.py` shows `assert` outside tests as a candidate; the reviewer decides by this rule.

14. <a id="aware-datetime"></a>**Aware datetimes** (tag `naive-datetime`). `datetime.now(UTC)`, `datetime.fromtimestamp(ts, UTC)`; no `datetime.utcnow()` and no naive `datetime.now()`. Store and compare aware values; convert to a local zone only for output.

## Test speed

- <a id="test-narrow"></a>While editing — one file or test: `uv run --frozen pytest tests/unit/test_tariff.py -k name`. The whole suite — the gate (`selfcheck.py`).
- <a id="test-defects-first"></a>A rerun after a red run — `pytest --lf` (last failed) or `--ff` (failed first).
