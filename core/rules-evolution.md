# Rules evolution

Every gap or dispute found in work must end with an addition to the instructions, otherwise the model guesses again next time.

---

## Task deviation log

Everything disputable is first **recorded in the task log** and gets into the rules only after a review with the user at task end — no deviation is lost or silently becomes a rule.

**File:** `docs/tasks/<key>/rules-log.md` (in the project). A role started without a task — key `<YYYY-MM-DD>-<slug>`, the file is created anyway.

At task completion the shared JDI feedback journal indexes framework proposals by project,
task and row. The task log holds the original text and review status. The maintainer can
find the journal with `./install.sh --logs paths` and triage it with `./install.sh --logs report`.

**Who writes:** any role — architect, security engineer, developer, reviewer, QA. Subagents do not write to the file (parallel edits; stop `subagent-rules-log`) — they return entries to the orchestrator, who adds them.

**What is written — every case:**

| Type | When |
|---|---|
| `dispute` | the task touched an open dispute from `core/decisions.md` |
| `gap` | a needed rule is missing: new component type, layer, integration without a model |
| `contradiction` | two rules, or a regulation and a rule, say different things |
| `project-outside-rules` | the project does something the rules do not cover (a topic, not a model) |
| `deviation` | had to deviate from a rule — why |
| `decision-on-the-way` | a question arose in work and was resolved by the recommendation (auto mode policy (a)) or the user's answer |
| `style` | the user corrected code: "I don't write like that" |
| `review` | the reviewer found a kind of violation absent from the checklists and tag catalogs (core and stack) |
| `sdk` | what is needed exists in the SDK/core but is not described in slot `sdk.capabilities`, or described wrongly |
| `model` | a role failed on its model where a stronger one passed: the model's weakness — into its card (`approaches/process/models.md`, «Escalation») |
| `framework` | a framework shortcoming: a fix for everyone (an escalation not caused by the model, a `broken` health signal — `tools/health/health.py`) |

**Entry format:**

```markdown
| # | Type | Where | What happened | Rule / decision (link) | What was done | Who decided | Proposal |
|---|------|-------|---------------|------------------------|---------------|-------------|----------|
| L1 | gap | internal/infrastructure/s3/… | an S3 client is needed, no rules for file storage | — | done like an http adapter: `infrastructure/s3/{provider}` | by recommendation | framework: slot `structure` (Go) |
```

"Proposal" — where the role thinks it should go: **framework** (which file), **project** («Project rules» of `AGENTS.md`), **leave** (one-off) — with one "why" sentence. A proposal is not a decision: the role (and the coordinator) writes no status mark — `**F**`, `**P**`, `**L**`, `**F proposed**` are set only by the review below; a mark in a log without the review line is a format finding (`tools/guard/result.py`).

### Review at the end of the task

After the task result (or on request with the path to `rules-log.md`):

1. Show the user the log as one table grouped by proposal (framework / project / leave), with a recommendation per row; an (F) recommendation has a sentence on why the rule is general (section «Shared or specific»).
2. The user decides per row ("all per recommendation" is allowed):
   - **(F) to the framework** — maintenance installed (`.jdi/framework` is a symlink to the framework clone, `install.sh --link`) — status `F`, the edit is a `/jdi` task in the framework's repository, the (F) rows are its specification (below, «Changing the framework itself»); not installed — status `F proposed`: the team passes the row (section "Proposed to the framework" in the task result: for `/jdi` — `result.md`, for other commands — their result) to the framework maintainer; the rule does not apply in the project until their decision;
   - **(P) to the project** — a line in «Project rules» of the project's `AGENTS.md` (`approaches/process/project-doc.md`);
   - **(L) leave** — one-off, does not go into the rules.
3. Each log row gets a status (`F`, `F proposed`, `P`, `L`) and a date — at the end of its «Proposal» cell: `— **F proposed** (2026-11-13)` — only by the user's answer (autonomy `questions: recommended` does not decide the review, `role-chain.md#autonomy`); after the table — the line `Review: <YYYY-MM-DD>`; the log stays in the task as history. A review postponed — no statuses, the rows stay open. A later review (new rows) — one more `Review:` line, the latest counts; a status written after it, or a bare letter `L`/`P`/`F` instead of the proposal word, is not a review — the row stays open (`tools/journal/journal.py`, `log_rows`).
4. A row repeated in the logs of 2+ tasks as (P) or (L) is a reason to propose it to the framework again.

Until the review is done, decisions from the log apply **only within this task**.

## When to add

- A gap or contradiction is found (see `core/principles.md`, «Gaps and disputes»), and the user made a decision.
- A repeated review comment absent from the rules came up — incl. from live reviewer threads in an MR (`/jdi-mr` writes such rows to `rules-log.md`: `review`, `contradiction`, `gap`).
- A prod incident or bug whose class a rule can catch (→ a tag in the catalog and a checklist item — core or stack, by the rule's level).
- The user corrected code style ("I don't write like that") — a style rule.

## Where to write

| Kind of decision | Where |
|---|---|
| Concerns any development and any direction (principle, process) | `core/` or `approaches/process/` |
| True for a whole work area but not outside it (for a server — architecture, pattern, server security measure, tag) | direction module (kind `direction`) — the file of its slot: `architecture`, `patterns`, `checklist`, `review.tags`, `security` (`core/modules.md`, «Direction module») |
| A checklist item true for any development | `core/checklist.md` (with an anchor); true for an area — the direction checklist (with an anchor); stack form — a module checklist item linking to the anchor |
| A rule of a specific stack/SDK, runtime, IDE | module `modules/<name>/…` — the slot file (`core/modules.md`, «Slots») |
| A company agreement shared by all its projects and stacks (branches and commits, MR acceptance, approval before code, service must-haves, URL scheme and API response format, text language) — wrong in another team | organization module (kind `org`; which — from the project module list) — the `org.*` slot file (`core/modules.md`, «Organization module»); in the core — a slot reference and a rule for the "missing" case |
| An MR comment / incident | a tag in the catalog (`approaches/process/review-tags.md` or slot `review.tags` of the direction, stack or organization module — by the rule's level) + a core or module checklist item; a reviewer check technique — slot `review.checks` |
| Only for one project (historical, service quirk) | «Project rules» of `AGENTS.md` in the project root |
| A dispute not yet resolved | `core/decisions.md`, section «Open» |

Project rules («Project rules» of `AGENTS.md`) override the framework within that project, except what is not overridable (`contract.md`, «Rule override»). A local rule repeating in 2+ projects — raise it into the framework.

## Shared or specific

The framework is the reference: its rule is true in any project of its stack. An exception for one task, one release, one project or service, a user's answer in a specific situation, "it just happened this way" in one project — is not a framework rule: it is «Project rules» of the project's `AGENTS.md` (P) or a decision in the task artifacts (L). It goes into the framework only if stated as a general rule with an explicit condition true for any project of the stack; an exception weakening a general rule for one scenario — no. The recommendation is always the reference: a possible exception (rule option, question to the user) is shown as a separate argued option, not recommended; "per recommendation" does not pick it. An exception in the framework itself — only if technically argued and true in any project in the same situation (`context.Background()` at application init — there is no request context yet), not for one task's convenience. Before (F) the role writes in one sentence why the rule is general; cannot — (P) or (L). A specific rule found in the framework is not deferred to the backlog: a separate question to the user right away (generalize / to project rules / delete) and the fix in the same batch.

## Application

- Any deviation is first a row in the task's `rules-log.md` (section «Task deviation log»), rule changes — after the review.
- Changing the framework itself is maintainer work, a `/jdi` task in the framework's own repository (`install.sh --link`); development roles do not edit the framework.
