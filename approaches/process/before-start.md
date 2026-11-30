# What to find out before starting

Discovery checklist of `/jdi` (Phase 1; short path — the items the task touches) and of the analyst (items 1–3, user spec).

Each item — close it from code/rules (record in `design.md` where from) or turn it into a question. Do not ask what you can find out yourself.

**User spec** <a id="user-spec"></a> — a document named in the task or lying in `docs/tasks/<key>/` (not a framework artifact; a file outside the project or a long chat text — `/jdi` copies it verbatim to `docs/tasks/<key>/spec.md`, roles read it there); the project README — context, not decisions. A decision from the spec goes into `answers.md` ("Decisions") verbatim with its source ("spec, section …") and is not re-asked. Ask only what the spec lacks, where it contradicts itself or the code, and what needs approval before code (item 9). The spec is a task description: check it against the readiness form (slot `task.ready`; no slot — goal, acceptance criteria, boundaries, dependencies); what is missing — into "Ambiguities" marked "not ready".

| # | What | Where to look before asking |
|---|---|---|
| 1 | What counts as "done": acceptance criteria, edge cases (the analyst does it → `requirements.md`) | task, tracker, neighboring functionality |
| 2 | Slice: what we do now, what we defer | task; default — minimal working slice (`core/principles.md`) |
| 3 | API contract: URL, context, fields, error codes, compatibility with old clients (item 12a) | slot `architecture` (`rest-api`), slot `org.api`, neighboring endpoints, swagger |
| 4 | Data: new tables/fields, NOT NULL, enum values, what is in the columns on stage/prod | project migrations, models; prod data — only a question |
| 5 | Go SDK source and version — from `go.mod`, for a new project — a question (O-4); PHP SDK version — from `composer.lock` | `go.mod`, `composer.lock` |
| 6 | Open disputes in `core/decisions.md` that the task touches | `core/decisions.md`, section "Open" |
| 7 | Gaps: a component type/layer/integration is needed with no rule and no sample | stack modules (slots), slot `architecture`, reference example (slot `example`) |
| 8 | "Done in the project but not in the regulation" in the affected area | neighboring code vs rules |
| 9 | What needs approval before code (DB schema — a separate item in the "DB schema" format) | `approaches/process/planning.md`, "Approval before code"; slot `patterns` (`migrations`), "DB schema" |
| 10 | Product decisions from the threat model (repeat payment, access policy) | `threats.md` → "Decisions needed" |
| 11 | Environment: how to build and run tests, shared DB/Redis containers | `docker ps`, `composer.json`/`Makefile`, CI |
| 11a | Whether the DB must be touched along the way: running migrations, tests that recreate the schema, seeds, bulk data edits — which DB and whether allowed (`core/principles.md`, "Database actions") | always a question to the user |
| 11b | The plan adds or extends external infrastructure (CI, a service hook, a webhook, an external service): check that it is used — who runs it, who reads its result, which rights it needs. Not confirmed — recommendation "do not add"; without a "yes" it is not added. Removal needs no item | `design.md` "Impact", "Rollout and operations"; the service's settings and run history; the rights of the token or account |
| 12 | Refactor/migration: **keep the contract or follow the rules** (HTTP API, events, data for others, console) — always a question (O-19), with the list of found contracts and the options "keep / follow the rules as a new version" | inventory per `legacy-refactor.md`, "Contracts" |
| 12a | Changing something existing: **is backward compatibility needed** — a contract change (API, events, tables and cache for others) is always a question, even with no consumers found; the rest — when there is a consumer outside the service (O-29) | impact map, `impact-analysis.md`, "Backward compatibility" |
| 12b | Refactor/migration: **legacy defects policy** — (a) fix (recommendation) / (b) as legacy, one per task | `legacy-refactor.md#legacy-defects` |
| 13 | Branch and task number for commits | slot `org.git`, `approaches/process/git.md`, request |
| 14 | New service from scratch: base (template or from scratch), module/package name, which kernels are needed (HTTP, Postgres, Redis, Rabbit, console) | slot `architecture` (`service`), slots `org.service`, `structure`, task |
| 15 | Who else, not visible in the project, depends on what changes: other services, frontend, mobile apps, reports/BI, partners (impact map) | `impact-analysis.md`; repositories available locally |
| 15a | Action log (who, when, what changed — with old and new value): needed for the task — by default yes for admin, money, permissions and personal data, a question otherwise; inbound rate limit beyond the mandatory one for sensitive endpoints (`missing-rate-limiting`) — is there one in front (row 15b) | task, neighboring project modules, `approaches/process/security.md`, "Brute force, rate limit" |
| 15b | A task with an external input: what stands in front of the service — ingress, gateway, WAF, mesh, NetworkPolicy (`security.md#front`) | deploy files of the project (Helm, manifests, gateway config); not in the repository — a question |
| 16 | Code navigation: is the IDE available (slot `nav.code`) and the project open in it — unavailable → offer to enable it, work goes via grep | slot `nav.code#startup` (`code-navigation.md`) |

Questions — in one list in `/jdi` Phase 2 (a subagent returns them to the orchestrator, `subagent.md`); those that come up along the way — `role-chain.md`, "New questions along the way".
