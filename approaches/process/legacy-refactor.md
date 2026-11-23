# Legacy refactoring

Goal — bring existing code to the framework rules without breaking behavior.

## What carries over from legacy (O-17)

**Only contracts and business rules carry over from legacy; the implementation is not a sample** (in review — tag `legacy-pattern-copied`, level — `review-tags.md`).

- **Contracts** — URLs, response format, DB tables and values, morph types, cache tags and keys, events, queues — are kept or redone by the rules (as a new version) — per the user's answer, the question is mandatory (section "Contract: keep or follow the rules").
- **Business rules** — as requirements: *what* must happen ("the user's organization must exist"), without the legacy mechanism (`exists:users,id` in a Request).
- **Implementation** — check layer, class form, filters, validation, techniques — only by the stack's rules (stack module slots; the layer of a measure — slot `security`, "Measures by layer"). Neighboring project code is a sample only if it matches the rules; otherwise — write by the rules and name the divergence in the result and in `rules-log.md`.
- The inventory (analyst — in `requirements.md`, architect — in `design.md`) splits findings into "contract" and "implementation (does not carry over)"; each measure and check in `design.md`/`threats.md` has its layer.
- A difference of new code from legacy outside the contract — **a question to the user only if visible behavior changes** (search results, who sees and can do what); otherwise — a line in `design.md` ("was / now / why") without a question.

```
bad (threats.md): "user_id — exists:users,id in Request, as in legacy"
good:             "user_id — format (positive integer) in Request; existence — workflow via the User domain repository → ValidationAppException on the field"
```

## Contract: keep or follow the rules — always a question (O-19)

**Before a refactor/migration design — always a question to the user** for each contract found (section "Contracts"): keep it or redo it by the rules. Not decided by default or inferred from code. Refactor/migration form of the general compatibility question (`impact-analysis.md`, "Backward compatibility", O-29).

- **(a) keep the contract** — same URLs, fields, formats, error codes, events; only the implementation changes — in steps in place or with new code alongside (strangler, "Order" item 4), to which the route/handler is switched entirely in one deploy. Characterization tests prove nothing changed. No version needed.
- **(b) follow the rules** — the contract is brought to the framework rules (slot `architecture` (`rest-api`), the stack's response and error format) and released as a **new version**: HTTP — `/v2` (slot `architecture` (`rest-api`), "Versioning"), event — a new version. The old version stays unchanged, consumers migrate themselves, it is removed by a separate task when no calls remain; the user is not asked for a deadline.
- Contracts may differ (e.g. HTTP — (a), events — (b)). Recommendation — (a) if consumers include mobile apps, partners or hardware; otherwise — by situation, with reasoning.

**No switches in either (a) or (b)** (in review — tag `refactor-toggle`): no feature flag in config/env/DB (`if (config('…use_new'))` / `if cfg.UseNew`), no implementation choice in DI by a setting, no traffic percentage, no switching by header or parameter, no shadow traffic/dual-write. A new contract under the old URL/event without a version — also no: that is (b), so `/v2`.

```
bad:  if (config('archive.use_new_engine')) { $this->newEngine->run(); } else { $this->legacy->run(); }
bad:  POST /api/admin/v1/archive now responds in the new format
good (a): POST /api/admin/v1/archive — same contract, implementation rewritten, characterization tests green
good (b): v1 — legacy unchanged; POST /api/admin/v2/archive — new code by the rules; v1 removed by a separate task
```

- Tables read by other services are not split by version — the schema changes backward-compatibly (expand/contract, slot `patterns` (`migrations`)).
- A contract without external consumers (technical component below) — the question is still asked, but (b) there has no version.

## Order

1. **Inventory and impact map** (`/jdi-architect`, refactor mode; `impact-analysis.md` — mandatory, including implicit links and other repositories): what exists — modules, layers, where rules are violated (per the core checklist `core/checklist.md`, the stack checklist and conventions — slots `checklist`, `conventions`), who calls (HTTP, queues, cron, other services), which external contracts exist (URL, response format, events, DB schema) and their consumers — for the "keep or follow the rules" question (O-19).
2. **Pin behavior before changes** (exception — a technical component without an external contract, paragraph after the list): tests exist — run them; none — write characterization tests on the public contract (HTTP responses, events, DB writes) at least for the affected scenarios. Unchanged expectations must be provable: tests are pinned before code edits — as a separate commit **only on the user's "yes" to that commit** (`core/principles.md`, "Git": permission does not carry over; the agent asks, does not commit itself) or, without such a "yes" (default in `/jdi`), by a hash of the test files in `plan.md`; at the end — hash check / `git diff` on tests, or running the same tests on the base branch tree.
3. **Plan — small steps**, each working and mergeable on its own: moving a layer, extracting an interface, moving logic from a controller to a service, a workflow instead of a direct domain link. Not "rewrite the whole module in one MR".
4. **Strangler:** new code goes in the target structure next to the old; contract — kept or a new version per the user's answer, no flags (section "Contract: keep or follow the rules"); the old is removed when nothing references it. E.g. in a PHP monolith: `app/` (legacy) → subprojects `{subproject}/` (target structure).
5. **Contracts — per the user's answer** (section "Contracts" below). Without an answer the contract is not touched.
6. After each step — build, linter, tests, comparison with the pinned behavior.

A technical component without an external contract (a library over FS/an extension, consumers only inside the project and not switched in this task) — per the user's answer may be **rewritten** by the stack rules: equivalence — by functionality (same capabilities, legacy scenarios — as tests of the new code), not by API; legacy defects are fixed; no characterization tests on legacy, new code's tests do not import legacy.

## Contracts

**Keep the contract or follow the rules — always a question to the user (O-19)** (not decided by default). Before the question — inventory of contracts from code (not from docs):

| Contract | What to list |
|---|---|
| HTTP API | method, URL, context, parameters, request body, response format (wrapper `success/data`, pagination), error codes and format, headers (signatures, tokens) |
| Events | exchange/queue, routing key, payload, who publishes and who consumes |
| Data for others | tables/columns read or written by other services; shared cache keys |
| Console/cron | commands and schedules that deploy or operations depend on |
| Consumers | who calls: frontend, mobile apps (old versions!), other services, partners, hardware |

The question — with the list found, options and the recommendation from section "Contract: keep or follow the rules". The answer is recorded in `design.md` (section "Contracts"); characterization tests cover what is kept, and the old version in case (b). A contract change for other services — also an approval before code (`approaches/process/planning.md`, "Approval before code").

## Rules

- Refactoring and new functionality — separate tasks/MRs.
- Do not rewrite old code en masse without a task: new code — by the rules, old code — when a task touches it (boy scout rule — only the task's changed code within the task's files, slot `patterns` (`code-refactoring`), «Boy-scout rule»).
- Found in legacy, "done this way, but the rules don't cover it" — not a sample (section "What carries over from legacy"); a topic the rules do not cover — for discussion (`core/principles.md`).
- **A difference from legacy in data or responses is the user's decision, not a role's.** A threat model measure, a review fix or a "legacy bug fix" that changes DB writes, an endpoint's response or its code relative to legacy with a kept contract — a question to the user before code (options: as legacy / the measure; recommendation), not a decision by the security engineer, reviewer or developer per recommendation. No answer — do it 1:1 with legacy, keep the difference in one place in the code. Exception — a rule the user already gave for a class of cases (e.g. "we do not repeat legacy 500 errors").
- Dead code is removed only after checking nothing references it (grep across the project, routes, queue and cron configs).
