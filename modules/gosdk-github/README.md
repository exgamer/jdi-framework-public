# gosdk-github

Go SDK module (`gosdk-*`, public GitHub version, `github.com/exgamer`). The same SDK from another source may come as a separate module with its own paths, versions and reference. Built on the language module `go` (`requires: ["go"]`, language rules); here — the SDK, its libraries (gin, GORM, RabbitMQ, Kafka, Redis, websocket, cobra, swag) and organization rules. Manifest — `module.json`, slots — `core/modules.md`.

- `checklist.md` — SDK checklist, the basis for developer and review; `structure.md` — layers, paths, new module, tests; `conventions.md`, `style.md` — conventions and formatting. An item moved to the language — pointer line `→ language` with its old number.
- `security.md`, `review-tags.md`, `review-checks.md` — security and review.
- `developer.md` — how to search the SDK, helpers, extracting shared code, which topic to read when.
- `sdk/` — SDK rules by layer and topic, `sdk/capabilities.md` — map "task → package", `sdk/reference/` — API reference.
- `examples/tariff/` — reference example, `examples/tariff/README.md` — map "file → rule".
- `map.py` — part of the project map (slot `map.build`, after the `go` part): assembling a `bootstrap/` module as layer `registration`, consumer queues.
- `lint/` — analyzer profile for `tools/lint/lint.py go` (picked by the project's modules) (slot `lint.engine`; engine — of module `go`): `lint/profile.py`, gocheck rules `lint/gocheck/gosdk.go`, rules table `lint/RULES.md`.
