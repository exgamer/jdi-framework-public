# Writing tests

How a test is built, any development. What to test, levels, who writes, fakes at the boundary, determinism, flaky runs, test data in a shared DB — `approaches/process/testing.md` (not repeated here). A web client's levels and queries — slot `patterns` (`web-testing`).

---

## <a id="pyramid"></a>Proportions

- Most tests are unit tests: fast, many, one rule each. Integration tests — one or a few per boundary (storage, queue, external adapter, platform API). End-to-end — only the few scenarios whose break stops the user or the money.
- A rule checked by a unit test is not checked again at a higher level; a higher level checks the wiring, not every branch. Why: slow tests repeating fast ones make the suite slow and add no safety.
- Only unit and end-to-end tests, a boundary without an integration test, or more end-to-end than unit tests — `test-pyramid-inverted`. Why: a boundary break shows only in a slow, flaky end-to-end run.
- One test runner per level — `dependencies.md#need`.

## <a id="what"></a>What a unit test covers

- Rules and branches — `approaches/process/testing.md#only-needed`. Not getters, constructors, pass-through and the framework's own behaviour.

## <a id="shape"></a>Shape of one test

- Name — the behaviour and its condition: `closes_session_when_paid`, `TestCreateTariff_ParkingNotFound` (`approaches/process/testing.md`, «Test the rule, not the implementation»).
- Arrange — act — assert: setup, one action, checks; one behaviour per test. Several unrelated checks — several tests.
- Assert on the result and visible effects (return value, saved record, sent event, rendered text), not on which internal methods were called (`approaches/process/testing.md`, «Mocks and fakes — only at the boundary»).

```
// arrange
clock := FixedClock("2026-01-10T10:00Z"); repo := NewFakeSessionRepo(Session{ID: 7, Status: Active})
// act
err := NewCloseSession(repo, clock).Run(7)
// assert
assert(err == nil); assert(repo.Get(7).Status == Closed); assert(repo.Get(7).ClosedAt == clock.Now())
```

## <a id="independent"></a>Independent and repeatable

- Each test sets up its own data and passes alone, in any order and in parallel with others. No test reads what another test wrote.
- Time, random values, ids and the environment come through dependencies (`approaches/process/testing.md`, «A unit test is deterministic and isolated»); a random seed is fixed or printed on failure.
- No fixed sleeps: wait for a condition with a limit.

## <a id="flaky"></a>Flaky tests

- A flaky test is a bug in the test or the code: find the cause (`approaches/process/testing.md`, «A flaky test»).
- Cause not found in the task — the test is excluded from the gate with a reason, a task to fix it and a date; the result names it (`approaches/process/testing.md`, «A flaky test»). A permanent skip without a task is not accepted (`check-silenced`).

## <a id="coverage"></a>Coverage — a signal, not a goal

- A coverage number shows untested places to look at. It is not a target: a test written only to raise it checks nothing (`test-redundant`).
- A drop of coverage in changed code is a question to the author, not an automatic failure.

## <a id="contract-tests"></a>Contract tests between services

- When two services or a client and a server change separately, the consumer's expectations of the contract are a test the provider runs (consumer-driven contract, or a schema check against the published API description). Why: an end-to-end test of every pair is slow and finds the break late.

## <a id="test-data"></a>Test data

- Build test data with factories or builders that set valid defaults; the test sets only the fields it is about: `aTariff().withPrice(0).build()`.
- No large shared fixture file that many tests depend on: one test's edit breaks others, and the reader does not see which values matter.
