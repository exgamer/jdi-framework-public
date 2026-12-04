---
name: jdi-review
description: "JDI reviewer: independent review of stack code by the developer's rules — security, architecture, SDK, checks beyond the diff; a branch or an MR (--mr, findings posted to the MR after «yes»), report with tags. Deep security audit — /jdi-security audit"
trigger: /jdi-review
---

# /jdi-review

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Procedure and stack

**Start check:** run directly (also `--mr`) — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Read `{DF}/approaches/process/review.md` — review arguments and targets (incl. `--mr`), check order, levels, tags, report format, persistence, repeat round; follow it step by step. A codeless direction result (step files in the brief) — `review.md`, "Document review": of Step 2 only slots `checklist`, `review.tags` and `{DF}/approaches/process/review-tags.md`. `--security-audit [path]` — role `/jdi-security`, mode `audit`: follow `{DF}/skills/jdi-security/SKILL.md`.

The stack and its files — the slot table: from the `/jdi` brief, run directly — `python3 {DF}/tools/modules/slots.py --project <project root>`; "slot X" below — files from row X (`{DF}/core/contract.md`, "How a role takes a slot"). No stack module — review only by core rules, say so in the report. Mixed diff — each stack by its own files and its own table.

## Step 2 — Stack rules

Rules load by touched layers, as for the developer — not all at once.

**Always**: `{DF}/core/checklist.md` and slot `checklist` (first — the core and stack checklists, the main check follows them), `{DF}/approaches/process/security.md` ("Security tag catalog", "How to apply in review", "What stands in front of the service", "Measures by topic") and slot `security`, slot `review.checks`, `{DF}/core/principles.md`, `{DF}/core/style.md`, `{DF}/core/decisions.md` (open disputes and key decisions), slot `sdk.capabilities`; tag catalogs with levels — in full: the shared `{DF}/approaches/process/review-tags.md` and the stack one — slot `review.tags`; the project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»). `--mr` — also the file of slot `org.review` (thread prefixes, mapping to framework levels). Mode `fix` (brief from `/jdi-fix`, `{TASKS}/<key>/bug.md` exists) — also `{DF}/approaches/process/bugfix.md`, "Bug fix review", every item.

**By what the diff touches** — the needed sections (by headings, not the whole file; several layers touched — for each):
- placement/new files → slot `structure`, sections for touched layers;
- a checklist item the code touches → section of slot `conventions` / `style` via the item's link;
- an SDK or core layer/package → topic of slot `sdk.topics`; diff in the library package itself (the project matches the marker of slot `sdk.self` or the project is a shared library other projects include) → `{DF}/approaches/process/git.md`, "Task in a library package", and slot `sdk.self-rules`;
- payment paths → slot `patterns` (`payments`), every item explicitly; known stack disputes — slot `review.checks`, "Known disputes" (if the section exists);
- API/contract, migrations, git hygiene → slot `architecture` (`rest-api`, `entity`, `contracts`), `{DF}/approaches/process/git.md` and slots `org.api`, `org.git`; migrations — also slot `patterns` (`migrations`), "DB schema", and the "yes" to the schema in `{TASKS}/<key>/answers.md` (check `schema-not-approved`, `review.md`, "Beyond the diff", item 4a);
- domain boundary, workflow, integration → slot `architecture`;
- the brief has «System context» → `{DF}/approaches/process/systems.md#context`, «Who uses it»;
- entry point, config, build, middleware, logging, metrics, healthcheck, Dockerfile, new service → slot `architecture` (`service`) and slot `org.service`: what is mandatory in a service exists and is not lost (`service-baseline-missing`);
- touched code that writes to storage or queries the DB/external systems → slot `patterns` (`transactions`, `concurrency`, `performance`) always (`review.md`, "Order", items 6a–6b), with or without `design.md`; cache, outbox and other patterns → topics of slot `patterns` referenced by `design.md` or touched in the diff; payment path → slot `patterns` (`payments`) always; tests in the diff → `{DF}/approaches/process/testing.md`;
- errors, config, logs, external calls, tests, refactor, dependencies, cache, hot paths, shared state in the diff → the common topics of slot `patterns` (`code-errors`, `code-config`, `code-logging`, `code-external-calls`, `code-testing`, `code-refactoring`, `code-dependencies`, `code-caching`, `code-performance`, `code-concurrency`) it touches; a new interface, abstraction or pattern in the diff → `code-design-patterns`; client app code (screens, API client, session, offline, locales, accessibility) → `code-client`;
- screens in the diff and slot `ui.look` filled → its «When» and «Findings»: the last run (`--last`), its screenshots; no run on the current tree — run it;
- CI, images, manifests, deploy config in the diff → the `ops-*` topics it touches; mobile app code → the `mobile-*` topics it touches;
- suspected form mismatch with the reference example → slot `example`: do not read its README in full, only the rows for touched layers and files — `grep`; and the reference file named in them, not the whole module.

Check a library call first with `python3 {DF}/tools/sdk/sdk.py <project root> find <Name>` (`Type.Method`, `Class::method`) or `search "<words>"` — the library of the project's version; then APIs against the reference of the project's version (slots `sdk.reference` and `sdk.lookup` — where the version comes from) — **by searching the class/function name (`grep`), do not read the whole file**; no reference for the needed version — rebuild with the command of slot `sdk.ref-build`.

Code navigation (signatures, declarations, checks beyond the diff) — `{DF}/approaches/process/code-navigation.md` (IDE via slot `nav.code` if available, else grep; run directly — also the IDE check, same file). In IDE mode, `lint_files` on changed files is material for findings, not a replacement for the rules.

**Repeat round** (`review.md`, "Repeat round"): always — the checklists, security and tag catalogs from "Always"; the rest — only for the layers and topics of changed files.

## Step 3 — Review, report, persistence

Per `review.md`: "Order", "Beyond the diff", "Tags", "Report", "Persistence" (a direct run — key `review-<YYYY-MM-DD>[-N]`, report and log in its task folder). `--mr` without `--no-post` — then "Publishing to the MR": the plan, the user's «yes», only then the write.

## Step 4 — Result

Per `review.md`, "Report" and "Fixes" (edits — only on the reviewed branch). A direct run with rows in `{TASKS}/<key>/rules-log.md` (the block «Not covered by rules», new comments) — the log review at the end, per `{DF}/core/rules-evolution.md`, «Review at the end of the task»; in the `/jdi` chain — the orchestrator's. Commit/push — only on explicit confirmation.
