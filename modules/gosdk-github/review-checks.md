# Go SDK review: checks beyond the rules

From `go-reviewer` (sections 5.0, 5.2, 5.3). General review procedure — `approaches/process/review.md`; security — `security.md`; finding levels by tag — tag catalog (`approaches/process/review-tags.md`, `review-tags.md`; O-24). Go language checks — `../go/review-checks.md` (module `go`, read earlier).

## 5.0 — File location

Path by file name, middleware and workflow assembly place — `lint.py` (`gocheck:file-wrong-location`, `lint/RULES.md`); by eye — only its remainder from the run output: type by content (repository by imports — `infrastructure/{postgres|redis|http}/…`, model by `gorm:` tags), own kernel — `internal/app/kernel/{name}/`, infra adapter named after the provider, not our domain (G-2: `http/{provider}/{product}`, as `http/cityparking/pricelimits`); on conflict `structure.md` wins. Old code with these paths — a dispute, inherited (`approaches/process/review.md`, "Order", item 3a), no mass rewrite without a task.

## Payment paths

Apply all rules from the loaded files (core and stack checklists, `../backend/architecture/*.md`, `structure.md`, `conventions.md`, `style.md` and SDK docs).

For payment paths (`workflows/**/payment`, `entrypoints/**/http/{provider}` — payment provider handlers) check every item of `../backend/patterns/payments.md` explicitly; result in the report even with no violations; callback signature — per provider handler separately, result (present/absent) — in the report (`security.md`, `unverified-webhook`).

## 5.3 — Checks beyond the diff

Run on diff/MR review. Mechanical parts — `lint.py` (depguard: storage, domain and Common imports; line rules `grep:*`: format copies, enum copies, state fields — `lint/RULES.md`); a «candidate — verify» line is decided by its rule:
0a. <a id="format-dup"></a>`grep:format-dup` — case and level of `duplicated-format-logic` in the catalog; a single copy — suggest `pkg/`.
0b. `grep:enum-dup` — the same concept — `duplicated-enum` (move to `internal/common/`), a coincidence — not a finding. A `lint.py` domain-import finding for an enum or value object — also `duplicated-enum`; for a service or repository — a workflow (O-7).
0c. `grep:state-field`, `grep:status-in-request` — on a new entity `state-field-exported` (an existing anemic or read-only one — not a finding); a PUT/PATCH request — `status-in-update-request`, a list filter — not a finding.
1. **Diverging lists, new status without a consumer, data under a migration, MR hygiene** — shared rules, `approaches/process/review.md`, "Beyond the diff"; what to look for in Go — language [#beyond-diff](../go/review-checks.md#beyond-diff); in the SDK also — `enums:` in DTO swagger annotations; no local DB — explicitly assign the column check to the author.
2. **Tools.** Go run — language [#tools](../go/review-checks.md#tools); CI without gates — `approaches/process/self-check.md`. An e2e failure from the environment (no `APP_URL`) — not a code signal; the result lists what was not run (`approaches/process/testing.md`). Swagger: `swag init -g main.go -o docs --parseDependency --parseInternal --parseDepth 1`.
3. **Payment paths** — section "Payment paths" above.
4. **SDK version** — a `gosdk-*` row `sdk` of `tools/deps/outdated.py` (the project's version below `sdk/reference/`): read `CHANGELOG.md` of the newer version from the project's version up (`go mod download <module>@<version>`, then the module cache). Security or bug fixes — [WARNING] `dependency-outdated` listing them; none — by `review.md#deps-fresh` (behind by major — [INFO], patch/minor — not a finding) (`approaches/process/review.md#deps-fresh`).
