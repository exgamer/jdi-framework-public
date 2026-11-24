# Go coding rules

Go language rules for any Go project, without SDK or libraries. A violation is a review finding with the item's tag; module chain order — `core/contract.md`, "How a role takes a slot".

---

## General rules

1. <a id="ctx-first"></a>**Context** (tag `context-not-propagated`) — `ctx context.Context` is the first parameter of every function and method with I/O (DB, cache, HTTP, queue, files, tracker) and of every function calling them down the chain; a pure function without I/O (validation, calculation, `Allows`, in-memory signature/token `Verify`) — no `ctx`; the context is passed down the call chain from the entry point; `context.Background()` and `context.TODO()` inside business logic, handlers, services, repositories and workflow are forbidden — a new root context loses trace ID, request ID, deadline, values. A new root context — only at application startup
2. <a id="ctx-not-stored"></a>**Context is not stored in a struct** (tag `context-not-propagated`; a struct field — analyzer, `lint/RULES.md`) — `context.Context` is not accepted in a constructor or kept in a field; it is the first parameter of every method performing an operation — a stored ctx freezes deadline and trace ID at construction. Exception — a long-lived connection object whose lifecycle is that context (connection session: ctx created on open, cancelled on close), when library callbacks arrive without ctx
3. <a id="error-not-dropped"></a>**Errors are not ignored** (tag `error-swallowed-silently`) — `_ = ...` and `v, _ :=` for a returned error are forbidden; every error is handled or propagated. The `Close` error of a deferred close after reading (`defer rows.Close()`, `defer resp.Body.Close()`, read-only file) may go unchecked. Form — only `defer x.Close()`; `_ = x.Close()` is a violation. Close after writing (file, buffered writer — `Flush`/`Close`) is checked: its error means lost writes; the linter does not distinguish `Close`/`Flush`, the reviewer checks it
4. <a id="error-wrap"></a>**A technical error is propagated wrapped** (tag `error-not-wrapped`; in an adapter the analyzer checks it, `lint/RULES.md`) — `fmt.Errorf("get product failed (product_id=%d): %w", id, err)`: what was being done and with which ID, the original error — via `%w`, not `%v` and not as text
5. <a id="panic-startup"></a>**`panic()` is forbidden** in production code; allowed only during application initialization (invalid config) — never inside handlers, services, repositories
6. <a id="constructor-concrete"></a>**Constructors return a concrete type, not an interface** — `func NewService(...) *Service`, not `ServiceInterface`
7. <a id="consumer-interface"></a>**The interface is declared by the consumer** — defined in the package that uses it, not in the provider package; the provider implements it implicitly and does not know it exists. An interface is introduced when needed (test substitution, decoupling), not "just in case" with one implementation; business services are not substituted — concrete type, tests over repository fakes (`../software/architecture/contracts.md`, «Mocks in tests»). This is about where it is declared, not allowed dependencies: which interfaces a domain may declare — `../backend/architecture/cross-domain.md`, "Rules" (O-6, O-7)
8. <a id="nil-deps"></a>**`nil` is not passed as a required constructor dependency** (tag `nil-dependency-injected`; core [#no-nil-deps](../../core/checklist.md#no-nil-deps)) — if a constructor takes a collaborator used somewhere in the implementation, the caller must not pass `nil` because "not used on this path": any other/future call panics. If the dependency is really not needed on some paths — make it explicitly optional (nil-check in the method before use, meaningful degradation) or split the constructor/service, not inject `nil`
    ```go
    // bad — panics on the first call of a method that needs publisher
    tariffdomain.NewService(repos.TariffRepository, nil)

    // good — the dependency is optional and this is visible from the signature/behavior,
    // or do not create this service at all on paths where Publisher is not needed
    ```
9. <a id="mapper-nil"></a>**Mapper on `nil`** (tag `mapper-missing-nil-check`) — for mappers of all layers (infrastructure, entry point): pointer input, pointer output: on `nil` immediately `return nil`, before accessing fields; value output: on `nil` — the type's zero value (`return tariffData{}`), collection output — an empty collection (`map[string]any{}`, empty slice); value input (Request is passed to an entry-point mapper by value) — no check. A repository's "not found" is `nil, nil`, so `nil` is a normal input.
    ```go
    // bad: panics on nil
    func tariffToData(tariff *tariffdomain.Tariff) *tariffData {
    	return &tariffData{ID: tariff.ID}
    }

    // good
    func tariffToData(tariff *tariffdomain.Tariff) *tariffData {
    	if tariff == nil {
    		return nil
    	}

    	return &tariffData{ID: tariff.ID}
    }
    ```
10. <a id="goroutine-lifecycle"></a>**A goroutine has a lifecycle** (tag `unbounded-goroutines`; where to start it — core `../backend/patterns/async.md`, rules — `../backend/patterns/concurrency.md`, "Data race — Go") — every `go` has: who waits for it on shutdown (`sync.WaitGroup`/`errgroup` or runner), how it stops (`ctx`), where its error and panic go (error tracker, not only the log); work outliving the request — on `context.WithoutCancel(ctx)`: the request ctx is cancelled after the response; `go` in a loop over input data — with bounded parallelism. Exception — a goroutine around a blocking call that does not accept `ctx` (SDK, driver), for a timeout: the caller waits for it in `select` with `ctx.Done()`, the result and panic (via `recover`) go to a channel buffered for one result and are returned to the caller as an error; after the timeout the goroutine ends when the call returns — it needs no shutdown wait, no `ctx` stop and no own tracker (the caller handles the error); such goroutines accumulate only while the call hangs — not a leak

11. <a id="unexported-by-default"></a>**A type needed only inside the package is unexported** (lowercase): storage model, message payload model, entry-point request and response DTO — so neighbor packages cannot bypass the mapper
12. <a id="sentinel-errors"></a>**An error the caller distinguishes is a package sentinel** — `var ErrTariffNotActive = errors.New("tariff is not active")` at package level, in the module's `errors.go` (not `system.go`, `repository.go` or a command file); check — `errors.Is(err, ErrTariffNotActive)`, not `==` and not `err.Error()` text (analyzer, `lint/RULES.md`)
13. <a id="ctx-value-key"></a>**A value in `context.Context` — by a key of an unexported type** — `type actorKey struct{}`; write and read — a pair of package functions `With{X}(ctx, v) context.Context` and `{X}FromContext(ctx) ({type}, bool)` (an SDK module may fix `({type}, error)` for a value its middleware must have put — e.g. an SDK's `AdminFromContext`, `ParkingScopeFromContext`; either way a missing value is a refusal, not "unrestricted"); a string or built-in key type — no (collides with another package's key)
14. <a id="typed-enum"></a>**Enum values — own type** (rule — `core/style.md`, "Domain values"): `type Status uint` and a `const` block of values of that type, not a bare `int`/`string`
    ```go
    // Status is the product status
    type Status uint

    const (
    	StatusActive Status = iota + 1
    	StatusInactive
    )
    ```
15. <a id="package-names"></a>**Package name — by content, reads in the call** (`tariff.Service`), short, lower case, without `_` (`outboxtariffevent`, not `outbox_tariff_event`; the directory — the same; an external test package `…_test` is the exception) — no nested package that lost context (`services/dto` → `dto.Create`: whose DTO?); package name conflict on import — alias (`tariffdomain "…/domains/billing/tariff"`)

16. <a id="infra-once"></a>**Technical mechanics — as a component** (tag `infra-logic-duplicated`) — rule, sign and levels — `core/style.md`, "Technical mechanics — as a component" (O-27). In Go without SDK the component is a package in `pkg/` (does not know `internal/**`): HTTP client over `net/http` (base URL, timeout, request with `ctx`, JSON body and response, status → error, response size limit; `Transport.IdleConnTimeout` below the partner's idle timeout — `http.DefaultTransport` 90 s outlives many, an own `Transport{}` — 0, no limit; `../software/patterns/external-calls.md#connection-reuse`), starting `http.Server` with timeouts and shutdown on signal, reading config from the environment into a struct with validation at startup, opening a `database/sql` pool, writing JSON response and error. An external service client in `internal/infrastructure/http/…` is built on such a client and describes only its endpoints and DTOs; `main` in `cmd/` — wiring only. A project on an SDK takes the SDK component — no own one on top of it (slot `conventions` of the SDK module).
    ```go
    // bad: request mechanics in every method of the service client
    func (c *Client) PriceLimits(ctx context.Context, parkingID int64) (Limits, error) {
        req, err := http.NewRequestWithContext(ctx, http.MethodGet, c.baseURL+"/v1/parkings/"+strconv.FormatInt(parkingID, 10)+"/price-limits", nil)
        if err != nil {
            return Limits{}, fmt.Errorf("build price limits request: %w", err)
        }
        resp, err := c.http.Do(req)
        if err != nil {
            return Limits{}, fmt.Errorf("price limits request: %w", err)
        }
        defer resp.Body.Close()
        if resp.StatusCode != http.StatusOK {
            return Limits{}, fmt.Errorf("price limits: status %d", resp.StatusCode)
        }
        var out limitsResponse
        if err := json.NewDecoder(resp.Body).Decode(&out); err != nil {
            return Limits{}, fmt.Errorf("decode price limits: %w", err)
        }

        return out.toLimits(), nil
    }

    // good: mechanics in pkg/httpclient once, the service client has only the endpoint and DTO
    func (c *Client) PriceLimits(ctx context.Context, parkingID int64) (Limits, error) {
        var out limitsResponse
        if err := c.http.GetJSON(ctx, fmt.Sprintf("/v1/parkings/%d/price-limits", parkingID), &out); err != nil {
            return Limits{}, fmt.Errorf("get price limits failed (parking_id=%d): %w", parkingID, err)
        }

        return out.toLimits(), nil
    }
    ```

---
17. <a id="method-over-function"></a>**Behavior of one domain type — its method** (tag `free-function-over-type`) — a free function of a domain or workflow package whose subject is one type of that package (`typeName(t Type)`, `isKnownSource(s Source)`, `matchesFilter(st Station, f ListFilter)`, `failureTags(e *Event)`, `requestedPause(err)` over `*ErrRateLimited`) is a method of that type in the type's file: enum logic — `enum.go` (`String()`, `IsValid()`), error data — `errors.go`, a filter — `dto.go`, an entity — `entity.go`. Not covered: constructors (`New…`, `Restore…`), validators (`*_validator.go`), a function over two types of equal weight, a function over `error` or `ctx`. A function over a primitive that is in fact a domain value (`matchesType(types []string, t string)`, a `string` status) is a missing type (`core/style.md`, «Domain values»): the type first, then its method. A file that declares methods (adapter, handler, writer, client): a free function there is a method of that type, if it uses the receiver, or goes to its own file named by meaning (`key.go`, `code.go`; not `helpers.go` — `file-named-by-abstraction`); allowed — constructors (`New…`, `Restore…`), option functions (`With…`), a private step of one method (one caller), an exported function of a `pkg/` package (the component's API, `apperror.NotFound`); in `internal/` an exported helper is not an exception. gocheck catches a function called by two or more functions of the package.
18. <a id="impl-file"></a>**An implementation file holds its implementation** (tag `file-wrong-location`): `repository.go`, `notifier.go`, `publisher.go` of an adapter — the struct named as the file (`Repository`, `Notifier`, `Publisher`) and its methods, `mapper.go` — mapping functions; data types (storage and API models, templates, settings, stub records) — `model.go` (storage or API shape) or `dto.go` (types callers fill); a domain `service.go` — `Service` only.
19. <a id="literal-repeated"></a>**A string literal repeated in an entry point package — a constant** (tag `literal-repeated`): a 422 field key, an error or status text met twice — one constant in the package's `enum.go`; a typo in one copy then fails the build, not the client
20. <a id="one-query"></a>**A repository method — one query** (tag `repository-multi-query`; rule and "why" — `../backend/architecture/layers.md`, «Layer rules»; here — Go): a public repository method makes one storage call — one `SELECT`, `UPDATE`, `DELETE`, `INSERT` or upsert; update — one `UPDATE … WHERE` (GORM — `Model(…).Where(…).Updates(…)`, not `First` → change → `Save`), "row found" — `RowsAffected`, the written result — `RETURNING` in the same query; the order of several calls and the transaction — in the service, Command or workflow (`../backend/patterns/transactions.md`). A query — under `context.WithTimeout`, the connection — with a connect timeout (tag `query-without-timeout`); an SDK module may give helpers with it built in.

## Recommendations

- <a id="no-globals"></a>No mutable package state: no global variable written after initialization (counter, cache, client, config); pass the dependency via the constructor. Exceptions — values set once and not changed after: sentinel errors (`var Err… = errors.New(…)`, item 12), compiled regexps (`var re = regexp.MustCompile(…)`), `//go:embed` files (`var files embed.FS`), immutable lookup tables, metrics registered once at startup (package-level Prometheus collectors), a value initialised lazily once and immutable after (`sync.Once`). State written after startup stays forbidden. The general rule — slot `architecture` (`modularity`), `#no-global-state`.
- <a id="performance"></a>Performance (general rules — slot `patterns` (`performance`)): slices of known size — `make([]T, 0, n)`, strings in a loop — `strings.Builder`; large structs — by pointer, no copying of a heavy value in `range`; goroutines — item 10 (`unbounded-goroutines`); pagination and slow queries — the SDK's helpers (slot `sdk.capabilities`); a hot path in doubt (`code-performance`, `#measure`) — `go test -bench` or `pprof`.

## Test speed

- <a id="test-cache"></a>A unit run — without `-count=1`: `go test` takes an unchanged package from its result cache. `-count=1` — only where an input is outside the cache key (DB, network, files outside the module) — integration tests (slot `verify.integration`).
- <a id="test-narrow"></a>While editing — one package or `-run '^TestName$'`; all packages — the gate (`selfcheck.py`).
- <a id="test-short"></a>A slow unit test (sleep, retries, big data — over 1 s) — `if testing.Short() { t.Skip("slow: …") }`; a point run by hand — with `-short`, the gate — without it.
- Package parallelism `-p` — set by the gate (`DF_CPUS`); by hand — not above it.
