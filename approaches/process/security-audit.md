# Security audit: `audit` mode of the `/jdi-security` role

Run — `/jdi-security audit [path]`; tag catalog, measures and "New vulnerability classes" — `security.md`.

Not a diff review of one PR/MR: accumulated security problems across the whole repository (or the given path) in a
parallel multi-agent pass — split the perimeter among parallel subagents with targeted briefs and merge their findings.
Not on every MR: periodically (once a quarter/release) or before a compliance check/security audit of the service.

**When to offer:** the user asks to "check the service for holes/vulnerabilities", an audit for compliance/security
staff.

### A — Perimeter

- No path → all service code — the stack's `security` slot, "Audit perimeter".
- With a path → limited to it.
- Units distributed among agents — top-level domains/modules (how — same place). Several payment gateways
  — each gateway is a separate unit: copied gateways diverge in implementation (slot `security`, "Incoming callbacks").
- The checked state first — the commit, a fresh ref for what runs in an environment (`core/principles.md#checked-state`).
- Scanners before the agents (their findings go into the briefs — agents judge reach and false alarms, not search again):
  `python3 {DF}/tools/guard/leaks.py scan <project> --history --json` (secrets in the whole git history),
  `python3 {DF}/tools/deps/audit.py <project> --json` (known vulnerabilities of dependencies, slot `deps.audit`); one
  schema and the project's exceptions — `tools/findings/findings.py apply`; a tool missing, a scanner «not run» or old commits past the history limit (both on stderr) — «Not checked: <what>».

### B — Load context before handing out assignments

Read `security.md`, "Measures by topic", the stack's `security` slot ("Signs in code") and the stack's `review.checks` slot
(checks beyond the rules, incl. the payment paths section if present). Each brief lists the needed patterns explicitly in text — the agent
starts without these files.

### C — Distribute domains/vulnerability classes among parallel agents

Do not read the whole repository yourself. Split the perimeter into parallel assignments: one module — 2–3, more — 4–8 (`Agent`,
`subagent_type: "Explore"`, no `isolation` — read only), launched **in one message**. Group along the axis
that gives a more even load per agent:
- **by domain/module** (2–4 per agent), if there are many and they are heterogeneous;
- **by vulnerability class** — broken-access-control/IDOR for each resource handler separately, webhook
  signature check for each payment gateway separately, secrets/config/deploy, JWT/auth-middleware,
  fail-open in authorization; where the project has them — LLM and agent features (prompt injection, tool rights, RAG
  access — `security.md#llm`), GraphQL and realtime channels, BaaS access rules, OAuth/OIDC flows — if the perimeter is
  smaller and a focused pass across all modules is needed.

Each brief must:
- list specific patterns from "Measures by topic", stack signs and `review.checks` in text (not "find
  vulnerabilities" but "check each handler of resource X separately: list/get scope correctly by
  owner/tenant, and update/cancel/delete too, not just a valid ID");
- explicitly require **tracing through adjacent files**, not reading an isolated file: handler → auth
  middleware → permission generator/seeder (does the real route name/path match its convention); payment
  gateway → compare with a neighboring gateway of the project (heuristic — slot `security`, "Incoming callbacks"); config → where the
  secret comes from and how it is used in Dockerfile/CI;
- ask for findings as: problem, `file:line`, exploitation scenario, priority, proposed fix —
  at the same level of detail as a regular review finding (`approaches/process/review.md`, "Report");
- list what other agents of this run cover (domains/files).

### D — Merging findings

Do not read the agents' `output_file` — only their handback report. After all agents return:
- remove duplicates;
- classify by catalog tags (`security.md#catalog` and slot `security`); no tag there — per `security.md`, "New vulnerability
  classes";
- assign priority by the catalog level, the only mapping:

  | Catalog level | Priority |
  |---|---|
  | [SECURITY]: money (double charge, payment bypass), someone else's data or account, code execution | Critical |
  | [SECURITY], other | High |
  | [ERROR]; [WARNING] not confirmed (`security.md#unconfirmed`) | Medium |
  | [WARNING], [INFO] | Low |

### D1 — Confirmation by a test
<a id="confirm-by-test"></a>

The one place of this rule; review, fixes and QA link here. A [SECURITY] finding — its trace from input to the spot is clear — gets a status (a finding with an unclear trace is [WARNING] per `security.md#unconfirmed`, not test-confirmed by default); an [ERROR] finding of an audit report gets one in the same column:
- **confirmed by a test** — `<test file>::<test name>`;
- **not confirmed — <reason>** (over the cap, a product decision, the test does not reach the spot);
- **confirmed by a run on the stand** — the command and its date (`core/principles.md#env-runs`: a test stand the user named, each run — «yes»);
- **by reading — rechecked by a second agent** — the code path to the consequence, traced again by another agent;
- **by reading — not testable locally (<why>)** (no local stand, an external partner, production-only config).

These statuses are a case of the dictionary of slot `report.base`, «Status dictionary» (words — `tools/lang/terms.py`, `report.conf.*`); a new status goes there.

The first, third and fourth statuses make a finding checked (`core/principles.md#checked-only`). In an audit report any other finding goes to the section «Unverified and inexact»: no priority, out of the counts and tables.

The test reproduces the attack in the project's test style (`testing.md`, "Levels": integration or e2e, in-process or against the local stand). It asserts the safe behavior, so it fails on the current code:
- IDOR — a request with another owner's id expects 404/403, the data comes back;
- injection — a payload in the input reaches the query, command or template;
- race — parallel requests on a real DB (`testing.md`, "Rules", concurrent spots);
- missing auth — a call without a token or with a foreign role gets 200;
- SSRF or open redirect — a disallowed URL is fetched or followed.

Safety:
- Tests — only the local stand, your own test container or the test DB (`testing.md`, "Infrastructure for the run"). A run on a shared test stand — only as `core/principles.md#env-runs` (a stand the user named, each run — «yes»); production — forbidden.
- Payloads touch only test data: a marker value, not `DROP` or a mass delete.
- Secrets and personal data are never printed (`core/principles.md`, "Secrets stay out of context", `#live-data`).

Who and cost:
- In the audit — a `jdi-qa` agent per area (mode `tests`, brief: the audit's task key (E), its artifacts and tests list in `{TASKS}/<key>/`, the same key for `selfcheck.py --task`; the findings with `file:line` and scenario), up to 3 in parallel. It writes only tests, no fix.
- Only [SECURITY] findings, by priority. Cap — 10 per audit; the rest — «not confirmed — over the cap». Say the cap in the report.
- A [WARNING] security finding (`security.md#unconfirmed`) — tested only within the cap. A failing test makes it [SECURITY].

Positive control: the same test also runs the allowed request on the same path and checks it succeeds (the owner's own id — 200 with data, a valid token — success). It shows the test reaches the vulnerable code path.

Outcome:
- Fails by the assertion — confirmed. The test stays uncommitted in the working tree (`/jdi-fix` allows it in its clean-tree check). It is the bug test of the fix (`bugfix.md`, item 2).
- Passes with the positive control passing — no hole: close the finding as a false positive (a line under the table with the test). Delete the test unless it pins a needed scenario (`testing.md#only-needed`).
- Passes without a positive control, or the control fails — «not confirmed — the test does not reach the spot»; the finding stays.
- Fails not by the assertion (build, fixture, environment) — not a confirmation: fix the test or set «not confirmed».
- An unconfirmed finding is not dropped: it stays with its reason and its catalog tag — in an audit report, in the section «Unverified and inexact».

In a fix (`/jdi-fix`, review fixes): a «not confirmed» [SECURITY] finding — the developer writes the reproducing test first, as `bugfix.md`, "Steps", item 2. The test passes before the fix with its positive control passing — a false positive: no code change, say so in the result; no control or it fails — the finding stays, the test is fixed. The hole is in the base commit (audit, inherited code, `/jdi-fix`) — the orchestrator runs `selfcheck.py prefix` (`bugfix.md`, "Check before the fix"). The hole is in the task's own uncommitted code — the developer's run before the fix, its output in the result.

### E — Report

Format — as "Report" / "Persistence" in `review.md` (table "🔴 Security" with column "Confirmation" — status from D1, "Summary by category"), with `Type: security-audit`. Before the `Not checked:` line — the section «Unverified and inexact» (`core/principles.md#checked-only`; no items — «—»): the unconfirmed findings (D1) with the mark `[unverified]`, what, why and how to check.
The audit is a task: key `audit-<YYYY-MM-DD>[-N]` (that folder exists — the first free `-2`, `-3`…), folder — `workdir.task_dir`;
report — `{TASKS}/<key>/security-audit.md`, deviation log — `{TASKS}/<key>/rules-log.md`; in a system audit — `<id>/security.md` of the run with the last column «Fix» (the audit direction, «Findings»). If the user asks for a table/Excel —
use the `xlsx` skill, columns # / Area / Problem / Description / Code location / Priority / Fix,
rows sorted by priority, plus column Confirmation.

After the report — as "Fixes" in `review.md`, but selectively, not "fix everything at once": some findings (e.g.
missing payment idempotency) need a product decision. A finding confirmed by a test — fixed via `/jdi-fix` with that test as the bug test (beyond `bugfix.md`, "Boundaries" — `/jdi`, the test joins the plan).

---

> Audit agents are read only (`Explore`, no `isolation`), hence up to 8 of them, not "no more than 3 (5 in refactor)" as for developers (`planning.md`).
