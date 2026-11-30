# Legacy refactoring

Goal — bring existing code to the framework rules without breaking behavior.

## What carries over from legacy (O-17)

**Only contracts and business rules carry over from legacy; the implementation is not a sample** (in review — tag `legacy-pattern-copied`, level — `review-tags.md`).

- **Contracts** — URLs, response format, DB tables and values, morph types, cache tags and keys, events, queues — are kept or redone by the rules (as a new version) — per the user's answer, the question is mandatory (section "Contract: keep or follow the rules").
- **Business rules** — as requirements: *what* must happen ("the user's organization must exist"), without the legacy mechanism (`exists:users,id` in a Request). A legacy outcome against what must happen is a defect, not a business rule (section "Legacy defects").
- **Implementation** — check layer, class form, filters, validation, techniques — only by the stack's rules (stack module slots; the layer of a measure — slot `security`, "Measures by layer"). Neighboring project code is a sample only if it matches the rules; otherwise — write by the rules and name the divergence in the result and in `rules-log.md`.
- The inventory (analyst — in `requirements.md`, architect — in `design.md`) splits findings into "contract" and "implementation (does not carry over)"; each measure and check in `design.md`/`threats.md` has its layer.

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

## Legacy defects — one policy per task <a id="legacy-defects"></a>

Only for refactor and migration tasks. Ask the policy once per task, together with the contract question (O-19): row 12b of `before-start.md`.

- **A legacy defect** — a legacy outcome against the business intent. Classes: lost data or payment, a crash or 500, an inconsistent state, a security hole. Any other difference is not a defect.
- **(a) fix — the recommendation.** Any role (developer, security engineer, review fix) fixes the defect without a question:
  - write a test of the fixed behaviour;
  - add a row with it: `python3 {DF}/tools/legacy/legacy_diff.py add <project> --task <key> --where … --was … --now … --why "<class>: <reason>" --policy fix --test <test>`;
  - a characterization test pinned the defect — replace it with this test. Point the row to it: `legacy_diff.py set <project> --task <key> <LDn> --test <test>`.
- **(b) as legacy.** Carry the defect over 1:1. Add a row with `--policy legacy`. Put the defect into `result.md` as a separate task.
- **Autonomy** "questions: recommended" takes (a). Choose (b) only by the user's direct answer.
- **Not a defect** — a difference in the contract or business logic. The contract — per the answer to O-19; business logic — as in legacy, without a question.
- **The question stays** only in two cases:
  - unclear: is it a defect, or do consumers rely on it (formats, codes, empty values)? Ask the user. Before Phase 2 — into the list. Along the way — by the new-questions policy (`role-chain.md`, "New questions along the way");
  - the fix changes the contract — the contract question (O-19; `impact-analysis.md`, "Backward compatibility").
- **The register** `docs/tasks/<key>/legacy-diff.md` — one row per difference from legacy in data, responses or visible behaviour. A difference only in implementation — no row.
  - The role that changes the behaviour writes the row: the developer; QA — when it replaces a characterization test. Edit the file only by `legacy_diff.py`.
  - The reviewer only reads it: `legacy_diff.py show <project> --task <key>`.
  - `design.md` "Contracts" links `legacy-diff.md`.
- **Review:** a difference from legacy in the diff without a row — `legacy-diff-unrecorded`.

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
- Dead code is removed only after checking nothing references it (grep across the project, routes, queue and cron configs).
