---
name: jdi-security
description: "JDI security engineer: threat model before code for tasks with authorization, owned data, money, webhooks, personal data, files, secrets (mode design → threats.md); deep multi-agent security audit of a service (mode audit)"
trigger: /jdi-security
---

# /jdi-security

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

```
/jdi-security design [<task key>]   # threat model from design.md → {TASKS}/<key>/threats.md
/jdi-security audit [path]          # deep audit of the repository/path → {TASKS}/audit-<YYYY-MM-DD>[-N]/security-audit.md
/jdi-security audit <key>           # resume an unfinished audit (its folder {TASKS}/<key>/ exists)
```

Mode not given: `{TASKS}/<key>/design.md` exists without `threats.md` → `design`; a request to "check the service for holes/vulnerabilities", an audit for security people → `audit`; otherwise ask one question.

## Step 1 — Procedure and rules

**Start check:** run directly (also `audit`) — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Read `{DF}/approaches/process/security.md` — sensitive areas, threat model question table, `threats.md` format. Then `{DF}/core/principles.md`, slot `security`, slot `architecture` (`integrations`) and slot `patterns` (`idempotency`, `outbox`) — in `audit` and for areas "integrations", "webhooks", "money" (only permissions or personal data — not needed), `payments` — for area "money"; ready mechanisms — slot `sdk.capabilities`. In mode `audit` — also slot `review.checks`; audit finding tags — the security catalogs of slot `security` ("Security tag catalog"), slot `review.tags` is not read in full; in mode `design`, `review.checks` is not needed. The stack and "slot X" — the stack slot table (`{DF}/core/contract.md`): from the `/jdi` brief, run directly — `python3 {DF}/tools/modules/slots.py --project <project root>`; no stack module — by core rules (`security.md` procedures) and the direction's (slot `security`), say so.

## Step 2a — `design`

1. Read `requirements.md` (actors, permissions, constraints), `design.md` (and `plan.md` if present). No areas from the list — say the threat model is not needed and stop.
2. The company infrastructure — `python3 {DF}/tools/systems/systems.py infra-show <project root>` (none — skip): network zones, secret stores, what is reachable from outside — threats and measures take them as given. «System context» of the brief — by `{DF}/approaches/process/systems.md#context`, «Who uses it». Find how project neighbors solve the same (auth middleware, tenant scope, another gateway's signature check, masking in logs) — measures repeat their form.
3. Form — full or short (`security.md#threats-short`). Go through each endpoint/consumer/scenario against the question table (short form — its questions) → `{TASKS}/<key>/threats.md` in the format of the `security.md` procedures: threat (`Th1…`, not `S*`), tag, concrete measure, layer (no file, function or package — the architect chooses them), test (an existing test named — only one found by `grep`, with its path; not found — a new test). Each measure's layer — per "Measures by layer" of slot `security` (same place — what the stack refines for the format-check layer); a legacy or neighbor measure is not a sample (`{DF}/approaches/process/legacy-refactor.md`, "What carries over from legacy"). A measure against a legacy defect, or one that changes data or responses vs legacy — `legacy-refactor.md#legacy-defects`.
4. A measure that is neither in the rules, nor in the SDK/core, nor in the project is a gap: a plain-text question to the user (options + recommendation); in the `/jdi` chain — do not ask yourself, return the question to the list (see item 6). Product decisions — to section "Decisions needed".
5. Update `plan.md` (`{DF}/approaches/process/security.md`, "`design` mode — threat model": measures are part of tasks): each measure — into the developer task whose layer and module it touches: in column "context" — `threats: Th…` (the developer fulfills it as a readiness criterion); a shared mechanism (middleware, signature check) — a new wave-0 task with context, without files: the architect assigns files per layer contents (`/jdi` returns the plan to him — the task has no files). You do not change the contents, files, dependencies or statuses of other tasks.
6. Show the user briefly: areas, main threats, measures, open questions; mechanism tasks without files (Step 2a, item 5) outside the `/jdi` chain — tell the user: run `/jdi-architect`, it will assign their files. You write no code. In the `/jdi` chain (auto mode) — do not ask yourself: return `threats.md` and open questions (options + recommendation) to the orchestrator.

## Step 2b — `audit`

1. **Task** — the argument is a key whose folder `{TASKS}/<key>/` exists — resume: the «Now» line of `{TASKS}/<key>/state.md`, the path from there. Otherwise a new key `audit-<YYYY-MM-DD>[-N]` (`security-audit.md`, E); `state.md` with the path and «Now: Phase A, next step — …».
2. **Resume mark** — `python3 {DF}/tools/resume/resume.py set jdi-security <key> --flags audit` once the key is known.
3. **Session restart** — After steps B, D and D1 run `python3 {DF}/tools/usage/session.py context <project root> --task <key>`; «restart: yes» — steps 1–4 of «Session restart» (`role-chain.md`, «Session restart»).
4. Follow `{DF}/approaches/process/security-audit.md`, in order. Perimeter (`python3 {DF}/tools/map/map.py index <project root>`; the file is the truth). Context. 2–8 parallel read-only `Explore` agents (count — same file, C), one message, targeted briefs. Merge (dedup, tags, priority). Confirm [SECURITY] findings by a test (D1: `jdi-qa` agents write only tests). Report `{TASKS}/<key>/security-audit.md` (format — `{DF}/approaches/process/review.md`; table/Excel — on request). No fixes "in bulk": some findings are product decisions.
5. **End** — usage `python3 {DF}/tools/usage/session.py spend <project root> --task <key> --task-kind audit --size <S|M|L>`; rows in `{TASKS}/<key>/rules-log.md` (Step 3) — the log review per `{DF}/core/rules-evolution.md`, «Review at the end of the task»; then the mark cleared — `resume.py done jdi-security <key>`.

## Step 3 — Result

Threats and measures that are not in the catalog and "Measures by topic" of `{DF}/approaches/process/security.md` or in slot `security`, and decisions not by the rules — rows in `{TASKS}/<key>/rules-log.md` (type `gap`/`review`, proposal — "framework: `security.md`"; row format — `{DF}/core/rules-evolution.md`, "Task deviation log").

Path to `threats.md` or the report, the main points by priority, open questions. New vulnerability classes — to `rules-log.md` (see above), do not edit `security.md` yourself. You change no code in modes `design` and `audit` (audit confirmation tests — not a fix, D1); commit/push — only on explicit confirmation.
