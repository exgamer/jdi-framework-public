# Developer: what depends on the Go SDK

Developer role steps (`skills/jdi-code/SKILL.md`) done differently on the Go SDK. The role takes sections through slots (`core/contract.md`).

<a id="sdk-lookup"></a>
## What the SDK already has

First the SDK source and version (they decide which `reference/` to read), then search it.

1. **Source and version** — from the «SDK» section of `design.md`. No «SDK» section — take the package versions from `go.mod` and write them into `design.md` (`conventions.md` item 23). In the cases of item 23 ask the user. Do not start SDK code until «SDK» is written. A `/jdi` subagent writes source and versions into the summary to the orchestrator, not `design.md` (parallel developers work with it), and continues by `go.mod` without waiting for the entry; an item 23 question it returns to the orchestrator without choosing and does not start SDK code. Versions differ from those `reference/` was built from (file headers) — rebuild the reference for the project: `{DF}/tools/sdk-ref/go.sh <project root>/.jdi/sdk-ref/go --gomod <project go.mod>` — and work by it (already there — use it; it takes precedence over `reference/`).
2. **What already exists.** Read `sdk/capabilities.md` — the map "task → SDK package". Check a call with `python3 {DF}/tools/sdk/sdk.py <project root> find <Name>` (`Type.Method`, `pkg.Func`; `--package github.com/exgamer/gosdk-`) or `search "<words>"` — the SDK of the project's `go.mod` from the module cache; not run (no module in the cache) — look up the call in `sdk/reference/github/<module>.md`: the full list of functions and types from the sources. Search **with `grep` by package or function name, do not read the whole file**. Own solution to what the SDK has — an error. Not in the reference — not in the SDK, do not invent it.

<a id="topics"></a>
## Which SDK topic to read

Keys of slot `sdk.topics`:
- `module`, `domain`, `workflow`, `entrypoint/*`, `exceptions`, `di` — the task's layer or topic;
- `infrastructure` and `infrastructure/*` — Infrastructure layer (`infra.md` — layout and nil-check in the mapper);
- `app` — new module or service;
- `main` — new service.

<a id="helpers"></a>
## Format conversion helper

Search order: SDK (`validation.NormalizePhoneNumber`…) → project `pkg/` (grep) → new package in `pkg/`.

<a id="upstream"></a>
## Extracting shared code

Domain-free code needed in several places — `pkg/`. Moving it into the Go SDK — a proposal to the user: what, from where, who calls it. Do not edit the SDK yourself.
