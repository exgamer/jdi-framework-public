# Migration between stacks

E.g. a Laravel subproject module to a Go service on Go SDK, or back.

## Order

<a id="target-table"></a>0. **Slot table of the target stack** (Phase 0, before the spec). `python3 {DF}/tools/modules/slots.py --project <project root> --add <target stack>` — the table without writing the project list; it goes into `brief.md` next to the source table. The target stack module is not in the project copy — `install.sh --update <project> --stack <source>,<target>` on the user's «yes».
1. **Behavior spec and impact map of the source** (`impact-analysis.md`: who calls, who listens, who reads the data — all moves or is kept) (`/jdi-architect`, migrate mode): endpoints (URL, methods, request/response, error codes), events and queues, DB schema, cron/console, business rules and validations (from services, validators, FormRequest), integrations. This is `design.md`. Read the code, not the docs.
2. **Mapping to the target stack** by the stack mapping table (slot `structure.migration-map`). Anything not in the table (Laravel magic, a trait, middleware with side logic) — an open question to the user.
3. **Structure — by the target stack's rules**, not a copy of the source; violations are not carried over: `design.md` has a separate list "violates the rules in the source, done by the rules in the new one".
4. **Contracts — per the user's answer** (`legacy-refactor.md`, "Contracts": inventory + mandatory question "keep the contract / follow the rules", O-19). (a) — same URLs, response format and events on the new service; (b) — contract by the target stack's rules as a new version (`/v2`), the old one runs in the source until switched off. DB schema for external readers — compatible. Differences between the cores' formats (response wrapper `ApiResponseMiddleware` vs Go SDK `response.*`, error format, pagination) — listed and decided with the user before code.
5. **Reference tests:** characterization tests on the source contract; with (a) — the same scenarios against the new service, with (b) — tests of the new version by acceptance criteria, the source stays under its own tests.
6. **No switches** (`legacy-refactor.md`, "Contract: keep or follow the rules", O-19): no flags, no shadow/dual-write, no traffic percentage. (a) — the route moves to the new service entirely in one deploy; (b) — consumers move to the new version themselves. Old code is removed by a separate task when no calls to it remain.

## Rules

- Do not port line by line. Behavior is migrated; the form follows the target stack's rules.
- Business rules are migrated in full; each with its origin (source file:method) in `design.md`.
- Planning and parallelism — as usual (`planning.md`): modules with ready contracts are migrated in parallel.
