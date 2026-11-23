# Finding tags (Go language): supplement to the shared catalog

Tags whose mechanism exists only in Go. Levels, chain catalog order, security — `approaches/process/review-tags.md`, introduction.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `context-not-propagated` | [ERROR] | `ctx` not first in a method with I/O, `context.Background()`/`TODO()` in business code, ctx in a constructor or struct field | `conventions.md` items 1, 2; `checklist.md` items 1, 2 |
| `nil-dependency-injected` | [ERROR] | `nil` passed to a constructor instead of a dependency, not explicit optionality (nil-check with degradation) or a split service | `conventions.md` item 8 |
| `mapper-missing-nil-check` | [ERROR] | A mapper with pointer input accesses fields without a `nil` check | `conventions.md` item 9 |
| `state-field-exported` | [ERROR] | State field of a new entity (not read-only — `../backend/architecture/entity.md`, "When to apply") is exported — written bypassing transition methods | `../backend/architecture/entity.md`, "State transition" (O-28); `checklist.md` item 9 |
| `state-pointer-returned` | [ERROR] | An entity method returns a pointer to an unexported field — state changes bypassing transition methods | `../backend/architecture/entity.md`, "State transition"; `checklist.md` item 9 |
| `body-limit-wraps-nobody` | [ERROR] | `http.MaxBytesReader` attached to a request without a body (`http.NoBody`) | `checklist.md` item 14 |
| `data-race` | [ERROR] | Shared mutable memory between goroutines without `sync.Mutex`/`atomic`/single-goroutine ownership; a race found by `-race` | `../backend/patterns/concurrency.md`, "Data race — Go" |
| `goroutine-loop-capture` | [ERROR] | A goroutine captures a mutable loop variable instead of a parameter | `../backend/patterns/concurrency.md`, "Data race — Go" |
| `shared-mutable-state` | [ERROR] | State mutated after the constructor in structs shared between requests | `../backend/patterns/concurrency.md`, "Data race — Go" |
| `unbounded-goroutines` | [ERROR] | A goroutine without waiting, `ctx` stop, error and panic handling; `go` in a loop over input without bounded parallelism (exception — `conventions.md` item 10) | `../backend/patterns/concurrency.md`, "Data race — Go"; `conventions.md` item 10, `#performance` |
| `channel-misuse` | [ERROR] | A channel closed by a non-sender or twice, send to a closed channel, eternal block without `ctx.Done()` | `../backend/patterns/concurrency.md`, "Data race — Go" |
| `integration-test-without-build-tag` | [WARNING] | Integration test without a build tag — `go test ./...` fails without running infrastructure | `structure.md`, "Tests" |
| `imports-not-grouped` | [ERROR] | File not per `gofmt` or imports not in three groups (std / external / own module) | `checklist.md` item 15, `style.md` |
| `initialism-case` | [WARNING] | Initialism not in caps in a name (`Id`, `Url`, `Dto` instead of `ID`, `URL`, `DTO`) | `checklist.md` item 16, `style.md` |
| `exported-internal-type` | [WARNING] | An exported type needed only inside the package (storage model, payload, request and response DTO) | `checklist.md` item 25; `conventions.md` item 11 |
| `error-not-wrapped` | [ERROR] | A technical error propagated without a `%w` wrap with context and ID | `checklist.md` item 4; `conventions.md` item 4 |
| `sentinel-compare-by-value` | [ERROR] | A distinguishable error compared with `==` or by text, not a package sentinel via `errors.Is` — a `%w`-wrapped error is not recognized | `checklist.md` item 26; `conventions.md` item 12 |
| `ctx-key-builtin-type` | [ERROR] | A `context.Context` value key of a built-in or exported type | `checklist.md` item 27; `conventions.md` item 13 |
| `deprecated-api` | [WARNING] | A deprecated standard library or dependency API in new code (`io/ioutil`, a function marked `Deprecated:`) | core `checklist.md`, `#reuse-sdk` |
| `enum-untyped` | [WARNING] | Enum values — bare `int`/`string`, not an own type with a `const` block | `checklist.md` item 28; `conventions.md` item 14; `core/style.md`, "Domain values" |
| `package-name-vague` | [WARNING] | Package name not by content or a nested package lost context (`services/dto`); name conflict without alias | `checklist.md` item 29; `conventions.md` item 15 |
| `free-function-over-type` | [WARNING] | A free function of a domain or workflow package over one type of the package instead of that type's method in its file (`typeName(t)` → `Type.String()`); a free function shared by several functions in a file that declares methods instead of a method or its own file | `checklist.md` item 30; `conventions.md` item 17 |
| `literal-repeated` | [WARNING] | The same string literal twice or more in an entry point package (a 422 field key, an error or status text) instead of a constant in its `enum.go` | `checklist.md` item 31; `conventions.md` item 19 |
