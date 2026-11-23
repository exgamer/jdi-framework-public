# Go checklist

Hard Go language rules, one line each, for any Go project without SDK or libraries. How to read and marks **E**/**W**/**I** — `core/checklist.md`, introduction.

## Context and errors

1. <a id="ctx-first"></a>**E** `ctx` — first parameter in functions with I/O and their callers, down the chain; a pure function without I/O — no `ctx`; no `context.Background()`/`TODO()` in business code (`context-not-propagated`). — `conventions.md` item 1
2. <a id="ctx-not-stored"></a>**E** `ctx` is not accepted in a constructor or stored in a struct field, except a long-lived connection session (`context-not-propagated`). — `conventions.md` item 2
3. <a id="error-not-dropped"></a>**E** `_ =` and `v, _ :=` for an error — no; `defer x.Close()` after reading — unchecked, `Close`/`Flush` after writing — checked (`error-swallowed-silently`). — core [#errors-not-ignored](../../core/checklist.md#errors-not-ignored); `conventions.md` item 3
4. <a id="error-wrap"></a>**E** A technical error is wrapped with context and ID via `%w` (`fmt.Errorf("…(id=%d): %w", id, err)`); in an adapter (`internal/infrastructure/**`) an external package error — driver, GORM `.Error` — is not returned as is (`error-not-wrapped`). — core [#errors-not-ignored](../../core/checklist.md#errors-not-ignored); `conventions.md` item 4
5. <a id="panic-startup"></a>**E** `panic` — only at application startup. — backend [#config-required](../backend/checklist.md#config-required); `conventions.md` item 5
6. <a id="nil-deps"></a>**E** `nil` is not passed to a constructor instead of a required dependency (`nil-dependency-injected`). — core [#no-nil-deps](../../core/checklist.md#no-nil-deps); `conventions.md` item 8
7. <a id="mapper-nil"></a>**E** Mapper on `nil`: pointer output — `nil`, collection output — empty collection, value output — zero value; Request — by value, no check (`mapper-missing-nil-check`). — backend [#business-logic](../backend/checklist.md#business-logic); `conventions.md` item 9

## Types and interfaces

8. <a id="consumer-interface"></a>**E** The consumer declares the interface, the provider implements it implicitly; the constructor returns a concrete type. — `conventions.md` items 6, 7
9. <a id="state-field"></a>**E** New entity: state field unexported, read — getter, change — only by transitions (which model methods a transition needs — `../backend/architecture/entity.md`, «State transition»), loading from storage — a separate restore function (`state-field-exported`); a getter returns a value or a copy, not a pointer to the field (`state-pointer-returned`). — backend [#state-transitions](../backend/checklist.md#state-transitions)
10. <a id="patch-pointers"></a>**E** PATCH: a partial update DTO field is a pointer, `nil` — field not sent and not changed. — backend [#put-full](../backend/checklist.md#put-full)

## Concurrency

11. <a id="goroutine-lifecycle"></a>**E** A goroutine is awaited on shutdown, work after the response — on `context.WithoutCancel(ctx)`, error and panic are not lost; `go` in a loop over input — with bounded parallelism (`unbounded-goroutines`). — backend [#async-lifecycle](../backend/checklist.md#async-lifecycle); `conventions.md` item 10, the rest of Go performance — `conventions.md#performance`
12. <a id="data-race"></a>**E** Shared mutable memory between goroutines — under `sync.Mutex`/`atomic` or owned by one goroutine; tests with goroutines — `go test -race` (`data-race`). — backend [#concurrency](../backend/checklist.md#concurrency); `../backend/patterns/concurrency.md`, "Data race — Go"
13. <a id="channels"></a>**E** Only the sender closes a channel, once; waiting on a channel — together with `ctx.Done()` (`channel-misuse`). — `../backend/patterns/concurrency.md`, "Data race — Go"

## HTTP (standard library)

14. <a id="body-limit"></a>**E** Body limit (`http.MaxBytesReader`) — only on a request with a body (`Body != nil && Body != http.NoBody`); wrapping `NoBody` breaks retries and read deadlines (`body-limit-wraps-nobody`).

## Formatting

15. <a id="gofmt-imports"></a>**E** `gofmt`; imports in three groups (std / external / own module; `imports-not-grouped`). — `style.md`, "Format and imports"
16. <a id="naming"></a>**W** Receivers — one letter; initialisms in caps (`ID`, `URL`, `DTO`; `initialism-case`). — `style.md`, "Naming"
17. <a id="doc-comment"></a>**W** A doc comment starts with the identifier name (`godoc`). — core [#comments-text](../../core/checklist.md#comments-text); `style.md`, "Comments"
17a. <a id="class-header"></a>**W** The file's main type — a doc comment: purpose line (more than the name) + `// Author: Name <email>` (`comment-restates-name`). — core [#comments-text](../../core/checklist.md#comments-text); `style.md`, "Comments"
18. <a id="if-err-idiom"></a>**W** The idiom `if err := …; err != nil` is not shadowing. — core [#readable](../../core/checklist.md#readable); `style.md`, "Code"
19. <a id="no-else"></a>**I** No `else` after a branch with `return` (`indent-error-flow`); choice by value — `switch`. — core [#early-return](../../core/checklist.md#early-return); `style.md`, "Code"
20. <a id="no-print"></a>**E** `fmt.Print*`, `print`/`println` — no: output via the logger, in a test — `t.Log` (`debug-output-left`). — core [#no-debug-output](../../core/checklist.md#no-debug-output)

## Tests and checks

21. <a id="unit-tests"></a>**E** Unit test — next to the code (`{file}_test.go`), fixtures — `testdata/`. — core [#unit-tests](../../core/checklist.md#unit-tests); `structure.md`, "Tests"
22. <a id="integration-tag"></a>**W** Integration test — with `//go:build integration` (`integration-test-without-build-tag`). — `structure.md`, "Tests"
23. <a id="verify"></a>**E** Gates green: `go build`, `go vet`, tests, `gofmt` among them (with goroutines — also `go test -race`). — core [#verify-run](../../core/checklist.md#verify-run); `approaches/process/self-check.md`
24. <a id="check-silenced"></a>**W** A new `//nolint` — only `//nolint:<linter> // reason`; `t.Skip` — with a reason in the message (`t.Skip("…")`) or a comment alongside; new `exclusions`/`disable` in `.golangci.yml` — with a reason as a comment alongside. — core [#check-silenced](../../core/checklist.md#check-silenced)

## Packages and types

25. <a id="unexported-by-default"></a>**W** A type needed only inside the package (storage model, payload, request and response DTO) is unexported (`exported-internal-type`). — `conventions.md` item 11
26. <a id="sentinel-errors"></a>**E** A distinguishable error — a package sentinel, check — `errors.Is`, not `==` and not text (`sentinel-compare-by-value`). — `conventions.md` item 12
27. <a id="ctx-value-key"></a>**E** A value key in `context.Context` — of an unexported type, access — `With{X}`/`{X}FromContext` (`ctx-key-builtin-type`). — `conventions.md` item 13
28. <a id="typed-enum"></a>**W** Enum values — own type with a `const` block, not a bare `int`/`string` (`enum-untyped`). — `core/style.md`, "Domain values"; `conventions.md` item 14
29. <a id="package-names"></a>**W** Package name — by content, no nested packages that lost context (`services/dto`); name conflict — alias (`package-name-vague`). — `conventions.md` item 15
30. <a id="method-over-function"></a>**W** Behavior of one domain type — its method in the type's file (`enum.go`, `errors.go`, `dto.go`, `entity.go`), not a free function (`free-function-over-type`); in a file that declares methods a free function called by two or more functions — a method (uses the receiver) or its own file by meaning. — `conventions.md` item 17
31. <a id="literal-repeated"></a>**W** A string literal repeated in an entry point package (422 key, error text) — a constant in its `enum.go` (`literal-repeated`). — `conventions.md` item 19
