# go

Go language module without SDK. Manifest — `module.json`, slots — `core/modules.md`. Enabled by `go.mod`; with an SDK it comes first in the chain, the SDK module (`requires: ["go"]`) is read after it and adds its code forms.

- `checklist.md` — language checklist (context, errors, interfaces, goroutines and channels, formatting, tests and checks); read with `core/checklist.md`.
- `conventions.md` — language conventions in full with examples (context, errors and sentinel, interfaces, unexported types, enums, package names); `style.md` — formatting (`gofmt`, imports, names, early return, doc comments).
- `structure.md` — layout of a pure Go project by core layers (layers and import directions, what goes in `pkg/` and `cmd/`, tree and path table, new module checklist) and what the language itself dictates: `internal/` visibility, test layout (`_test.go`, `testdata/`, integration build tag). An SDK module replaces the layout with its own (`replace` slots `structure.*`).
- `review-tags.md` — language review tags with levels; `review-checks.md` — what to look for beyond the diff and the run; `security.md` — vulnerability signs in Go and the standard library (`exec.Command`, `filepath.Join`, `math/rand`…).

- `map.py` — part of the project map (slot `map.build`, schema — `tools/map/README.md`): packages, types, exported methods, interface implementations (with project embeddings; an interface with an external embedding is not matched), imports, entries (main; net/http, gin, chi, echo, gorilla/mux routes — in any file importing a router; router present but no routes — "routes: not recognized"; cobra; migrations), layer layout from the root of each `go.mod` (monorepo — map module `service/domain/module`); a file with a syntax error — "not parsed"; parsing — `map/` (go/ast, standard library only).

- `examples/tariff/` — pure Go reference example (standard library, `pgx`, `golang-jwt`, `client_golang`): slice `tariff` by core layers, mechanics components in `pkg/`, service skeleton per `../backend/architecture/service.md`; "file → rule" map — `examples/tariff/README.md`. Code form for a project without SDK; on an SDK — its SDK module's reference example.

Module level — "full": reference example, analyzers (`tools/lint/lint.py go` without an SDK profile — language and core layer rules, rule table — `lint/RULES.md`; Go engine — `lint/engine.py`, slot `lint.engine`, gocheck analyzer — `lint/gocheck/`), self-check (`module.selfcheck`) and A/B task (slot `ab.task`).
