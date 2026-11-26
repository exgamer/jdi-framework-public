# Impact map: what a change affects

Before any change to existing code — refactor, enhancement, a new feature plugging into what exists — know **everything that depends on what changes, and everything it depends on**.

The architect makes the map in Phase 1 (section "Impact" in `design.md`); the developer checks against it on every symbol change; review and QA use it to check nothing is broken.

---

## What to look for

### Incoming — who depends on what changes

| Link | How to find |
|---|---|
| Function/method/service calls | search by symbol name (Go: `grep -rn 'Name(' internal`; PHP: by method name and by FQCN/interface, in IDE mode — also `search_structural`); declarations and signatures — via the IDE if available (`code-navigation.md`) |
| Interface implementations and consumers | search by interface name; DI — `*_factory.go`, `app.go` / `definitions.php`, providers |
| HTTP clients of an endpoint | frontend, mobile apps (incl. old versions), other services, partners, hardware — by URL and route name in available repositories; else — a question |
| Route name | permission generator/seeder (fail-open if the name stops matching the convention), `route()` calls, links in the frontend; a removed path or name still used, a response code no longer returned or new vs Swagger and tests — `tools/impact/impact.py` |
| Event consumers | who listens to the exchange/routing key; payload as a contract |
| Data readers/writers | who else reads and writes the table/column (other modules, services, reports, BI, views, triggers); cache keys others read |
| Console, cron, queues | commands and schedules, queue handlers (`config/queue.php`, consumers_factory), feature flags |
| Tests, Swagger, config | tests of what changes, annotations; env variables — in code, `.env.example`, deploy manifests and as a line in the docs (`README`, `docs/`, `documentation/`; `.env.example` and docs — `tools/impact/impact.py`): grep the variable name across the whole repository, not only `*.go`/`*.php` |

### Outgoing — what the changed code depends on

Repositories and services of other modules/domains, external integrations, consumed events, config and secrets, cache, transactions.

### Implicit — what is not found by symbol name

- **String values**: statuses, types, enums — `switch`/`match`/`map`, `Rule::in`/`in:`, swagger `enum:`, frontend dictionaries, SQL literals, `const` blocks.
- **A new enum case** — search by the enum name (not only by old values): mappers, allowlists, `match`/`switch` on it — the set's "sources of truth" (`MediaCollectionMapper::MAP[model type]`). Each — a "changes together" link; missed — `enum-list-drift`.
- **A new status/value without a consumer** — each new status value has someone who handles it next (cron, consumer, a workflow transition, a list filter; for a terminal error status — manual handling, if how it surfaces is described: a query or an alert, slot `patterns` (`outbox`), "Form", item 3); show it in `design.md`/MR. No consumer — `status-without-consumer` (level — `review-tags.md`).
- **Changing a response code or text** (HTTP code, error code, message) — search for the old code and text across all project tests: unit, integration, e2e (Go — `*_test.go` of all build tags, PHP — `tests/`); each test found — a "changes together" link.
- **Names by string**: DI by alias, reflection, queue/exchange names in config, route names, permission names, cache keys, column names in raw SQL.
- **Data**: what is in the columns on stage/prod (new NOT NULL, new enum value, type change). A new `NOT NULL` column, a new required field or a new union value of a shared type — search by the table and type name for raw `INSERT`s, test fixtures and factories, exhaustive maps (`Record<Union, …>`, `switch` without default): each file found goes into the task (it stops compiling or inserting otherwise).
- **Other repositories**: consumer services not in the current project.

## How to collect

1. List of what changes: symbols (types, functions, methods, interfaces), URLs/routes, events, tables/columns, cache keys, config, enum values.
2. Each item — incoming, outgoing and implicit links per the table above, by name **and** by string literal.
3. Other repositories: the project's systems map (`systems.md`) names known consumers and providers — a lead, searched like the rest; available locally — search them (read only); unavailable or consumers unknown — **a question to the user** in the shared list ("who else calls `POST /…` / listens to `promocode.redeemed` / reads table `…`?").
4. Classify each link found:
   - **changes together** — the edit is in the plan (own task or within the change task);
   - **is kept** — contract untouched, a test that it is not broken is needed;
   - **checked, not affected** — stating how it was checked. Checked once at review (`git diff` by paths), not by a permanent autotest.

## Format — the "Impact" section in `design.md`

```markdown
## Impact

Changes: `TariffService.Update`, `PUT /admin/tariffs/{id}`, column `tariffs.grace_minutes`, enum `TariffStatus` (+`archived`).

| # | Link | Type | Where | What we do | Test/check |
|---|---|---|---|---|---|
| C1 | `TariffService.Update` ← `UpdateTariffWorkflow` | call | internal/workflows/billing/tariff/… | changes together (new signature) | unit workflow |
| C2 | `TariffStatus` → `switch` in `CalculateSessionDebt` | implicit (enum) | internal/workflows/… | changes together: handle `archived` | unit on `archived` |
| C3 | `PUT /admin/tariffs/{id}` ← admin panel (frontend) | HTTP | another repository | is kept: same fields and response | API regression |
| C4 | `tariffs.grace_minutes` ← BI report | data | unknown | **question to the user** | — |

Not affected (checked): tariff events — not published; cache `tariff:*` — format unchanged.
```

## Backward compatibility — a question to the user (O-29)

Changing something existing (enhancement, feature touching what exists, refactor, migration) — ask the user before code whether backward compatibility is needed; the architect does not decide it alone.

- **Contract** — what outside code relies on: HTTP API (URL, input, response fields and codes, error format), broker events and messages (queue, routing key, payload), tables, columns and cache format read or written by others. What to list for each — the table in `legacy-refactor.md`, "Contracts". A contract change — **always a question**, even if the map found no consumers (old mobile app version, partner, BI report). A change is what breaks an existing consumer: a field removed or renamed, a changed type, input required-ness, response code, URL, payload, format. A breaking addition is a change too: a new required input field, a new enum value or a new error code in a response or event, a `NOT NULL` column without a default in a table others write to. A non-breaking addition (new response field, optional parameter, new endpoint or event) — no question, an "is kept" line in "Impact".
- The question — affected contracts (what changes, known consumers or "none found") with options: (a) keep compatibility — new alongside, old not removed: new fields without removing old ones, tables — expand/contract (slot `patterns` (`migrations`)), API and events — as a new version (slot `architecture` (`rest-api`), "Versioning"); (b) break — with approval before code (`approaches/process/planning.md`, "Approval before code") and a rollout order for consumers. Recommendation — (a) if consumers are unknown or include mobile apps, partners, hardware.
- **Everything else existing** (signatures, methods, types, env and config) — a question only with a consumer found outside the service: another service, a shared package (a public method of an SDK package or library), a deploy manifest setting a renamed or removed variable. None — calls are updated with the change ("changes together"), no question.
- Refactor and migration ask this question in their own form — "keep the contract / follow the rules as a new version" (`legacy-refactor.md`, "Contract: keep or follow the rules", O-19); not asked twice. A bug fix does not change a contract — the `/jdi-fix` boundary (`bugfix.md`, "Boundaries").
- The answer — in `design.md`, section "Contracts" (contract → decision); the link in "Impact" — "is kept" or "changes together" per the answer.

```
bad:  field `amount` of `GET /v1/orders/{id}` response renamed to `total`, search found no consumers — no question asked
good: "Contracts: `GET /v1/orders/{id}` — `amount` → `total`; no consumers found. (a) return both fields, remove `amount` in a separate task — recommended; (b) rename with approval"
```

## Who uses it and how

| Role | What it does with the map |
|---|---|
| Architect | builds it in Phase 1; "changes together" links — tasks in `plan.md`; unknown consumers and contract changes — questions ("Backward compatibility") |
| Security engineer | checks links to auth, permissions, money, external systems |
| Developer | before changing a symbol — re-search usages (the map may be stale); a link not in the map — add to `design.md` "Impact", mention in the result; after changes — re-search by changed symbols and literals |
| Review | each "changes together" link — changed, "is kept" — not broken; a changed symbol with a usage not accounted for in the map — `impact-unhandled-usage`; a contract changed without the user's answer in `design.md` "Contracts" — `contract-change-unasked` |
| QA | "is kept" links — regression cases/tests; "changes together" — cases for the new behavior |

No map only for a change with no external usages (a new file nobody calls yet) — one line: "no links to existing code, checked by searching for …".
