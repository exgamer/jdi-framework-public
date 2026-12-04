# Handling reviewer comments in an MR

Procedure for `/jdi-mr`, side — **MR author**: code written (by us or a human), reviewers left threads; every comment is answered — fixed or refused with reasoning; «we'll fix it later» is not an answer: a fix in this MR or an explicit `TODO` with a tracker task in the code — nothing decided silently: the user decides in discussion, fixes follow the plan, disputed items go to `rules-log.md`.

MR — merge request (GitHub — PR). Hosting operations (get MR, export threads, reply) — slots `host.mr`, `host.threads`, `host.reply` of the hosting module (`core/modules.md`, "Hosting module"; slot table — `python3 {DF}/tools/modules/slots.py --project <project root>`)

Our code review (we are the reviewer) — `review.md`; there `--mr` and "Open reviewer comments" only avoid duplicating others' threads; handling them — here.

```
/jdi-mr <id-or-url>            # open reviewer threads
/jdi-mr <id-or-url> --all      # closed (resolved) ones too — for retrospective and rules
/jdi-mr <id-or-url> --no-post  # do not publish thread replies, only drafts in the document
```

## Principles

- **No comment is lost or decided silently.** Each thread — a document row with the user's decision.
- **A reviewer is not a rule.** A comment is checked against the framework and project rules. Matches — fix per the rule. Contradicts — a dispute: show both sides, the user decides; accepted — into the rules via the log review (`core/rules-evolution.md`, "Review at the end of the task"), rejected — a reasoned thread reply referencing the rule. Neither "the reviewer said so" nor "the project does it this way" is a rule by itself (`core/principles.md`).
- **A style dispute not closed by a rule does not block the MR** — it is recorded (`rules-log.md`) and decided at the log review; the MR goes on.
- **Blocking without a rule reference** — we look for the rule ourselves (core and stack checklists, `security.md`, tag catalogs, regulations, «Project rules» of `AGENTS.md`). Found — the reply references it. Not found — the comment is still handled on its merits (bugs and security are fixed); the missing rule — a `gap`/`review` line in `rules-log.md`.
- **Two stops**: after the document (discussing comments) and after the plan (discussing the plan and reply texts). Commit and push — by a separate "yes" for each.
- **Thread replies are published** — only texts the user confirmed in the plan, at the right moment: a refusal and an answer to a question — right after "yes" to the plan; "fixed" — after pushing the fixes, with the commit hash. `--no-post` — drafts only. Threads are not resolved: whoever opened one closes it (unless slot `org.review` lets the author close a thread after the fix). Framework rules are not edited before the log review.

## Step 1 — MR and branch

1. The project's slot table (`slots.py`, above). No `host.mr` or `host.threads` (no hosting module, the operation is missing in it, no CLI or not authorized) — say so and stop.
2. MR — per slot `host.mr`: number from the link (`<number>`), source branch, target branch, author, last commit, link, title.
3. `git fetch origin`. Switch to the source branch first (`review.md#fix-branch`: clean tree — `git switch`, dirty — stop). State the branch and commit the handling runs on. Local HEAD behind the MR's last commit — `git pull --ff-only` on its own «yes».
4. Task key — from the branch name (format — slot `org.git`; without the slot — from the branch or MR description, not found — a question to the user). Artifacts — `{TASKS}/<key>/`: `design.md`, `requirements.md`, `threats.md`, `review.md`, `rules-log.md` exist — read them, comments are checked against them too.
5. Stack — the slot table header (the stack module chain); stack rules — per its slots; a project on two stacks — per the stack table of the comment's file.

## Step 2 — Threads

All MR threads — per slot `host.threads`.

<a id="thread"></a>**Thread** — fields the hosting module returns: thread id (needed to reply); root — the first note, the comment, and replies — the rest; a note has author, text, time; the root has a file and line in the new version (none — a comment on the whole MR), whether it can be resolved, whether it is resolved. Hosting system notes (status change, push) — dropped.

Take threads where the root author ≠ MR author; the MR author's threads (questions to reviewers) — a separate short line "author asks".

Without `--all` — only unresolved ones (general comments that cannot be resolved — always). Resolved — one number in the summary.

**Prefix** and its class — from the thread export (`host.threads`; mapping — slot `org.prefixes`). Then work by the comment's **class**: **blocking** (bug, security, rule violation — levels [SECURITY], [ERROR]), **suggestion** ([WARNING], [INFO]), **question**, **praise**. **No prefix** or class `none` (prefixes not agreed) — class by content using the same signs, in the column — `— → <class>` (arrow = inferred by us); not mentioned in the reply to the reviewer.

**Thread state**: from the replies — author replied / reviewer agreed / dispute ongoing; and **whether resolved in current HEAD**: the place by the root's file and line, moved — by the quoted code fragment. Statuses: `open`, `fixed in HEAD, thread open` (only a reply needed), `dispute in thread`.

No reviewer threads — say "No open reviewer comments" (and how many resolved), stop.

## Step 3 — Analysis of each comment

For each thread:

1. **Essence** in one line — what the reviewer wants to change and why (own words, not a quote).
2. **Rule**: grep over `{DF}/core/checklist.md`, files of slots `checklist`, `conventions`, `style`, `security`, `review.tags`, `review.checks` (all modules of the stack chain, per the slot table), tag catalogs `{DF}/approaches/process/{review-tags,security}.md`, `{DF}/approaches/`, slots `architecture` and `patterns`, files of `org.*` slots, `{DF}/core/decisions.md`; the project rules — section `Project rules` of the project's `AGENTS.md`. Record the reference (file, item/tag) or "no rule".
3. **Relation to the rules** — one of:
   - **per rule** — matches a framework/project rule (the code broke it; our code — also a `rules-log.md` line: why missed — checklist gap, review did not catch it);
   - **right, no rule** — bug, security, data loss, readability on the merits; fix, a rule candidate (a tag in the catalog and a checklist item — core or stack; or a regulation);
   - **contradicts a rule** — the reviewer asks for what a rule forbids, or the opposite; dispute: show the rule and the reviewer's argument, recommend a side and why;
   - **taste** — a suggestion without a rule and without harm; recommendation by cost (a couple of lines — accept, a restructuring — reject with reasoning);
   - **question** — answer from code, `design.md`, `requirements.md`; a question that exposed a bug becomes "right, no rule";
   - **already done** — resolved in HEAD, only a thread reply needed.
4. **Fix scope**: files, layers, whether a migration/contract/`design.md` is needed. The fix exceeds a small one (limit — `skills/jdi-code/SKILL.md`, Step 2, "small change") — record it: not an in-place fix but `/jdi` or `/jdi-architect` (a bug within the contract — `/jdi-fix`, `bugfix.md`, "Boundaries").
5. **Recommendation**: `fix` / `reject (reasoning)` / `reply` / `dispute — user decides` / `to /jdi`.

No rule and the comment repeats (2+ threads with the same essence, or in `review.md`/past logs) — mark "recurring": a strong framework candidate.

## Step 4 — Document and discussing comments (stop 1)

File `{TASKS}/<key>/mr-<number>.md`:

```markdown
# MR <number> — <title>

Branch <source> → <target>, author <username>, HEAD <sha7>, handled <YYYY-MM-DD HH:MM>.
Reviewer threads: open N (blocking B, suggestions S, questions Q, praise P, no prefix U), resolved M.

## Comments

| # | Prefix | File:line | Reviewer | Essence | Rule | Relation | Status in HEAD | Recommendation | Decision |
|---|--------|-----------|----------|---------|------|----------|----------------|----------------|----------|
| T1 | blocking | app/Http/Requests/StoreRequest.php:24 | ivanov | `exists:` in Request — a DB query from validation | slot `checklist`, `#request-no-db`, tag `request-queries-db` | per rule | open | fix: check in the service via the repository | |
| T2 | nit | …Service.php:58 | petrov | remove a docblock that repeats the name | `core/style.md`, `comment-restates-name` | per rule | open | fix | |
| T3 | — → suggestion | … | ivanov | return an array instead of a DTO, "simpler" | slot `conventions`, `#write-dto`, P-18 | contradicts a rule | open | dispute: rule P-18 — DTO along the whole chain; I recommend rejecting with a reference | |
| T4 | question | … | sidorov | why a transaction around a single write | `design.md`, "Transaction boundaries" | question | — | reply | |

## Author asks
…

## Decisions
(after discussion)

## Fix plan
(after decisions)

## Thread replies
(drafts, published only on "yes")

## Result
```

Headings — verbatim. Written — run `python3 {DF}/tools/guard/result.py mr <project root> <key> <number>`; exit 1 — fix the headings.

In chat — the table without "Rule" and "Decision", then questions on disputed rows as text: options and a recommendation each, one list (`core/principles.md`, "Gaps and disputes"). The user answers per row or "all per recommendation". No plan before decisions. Decisions — into the "Decision" column and the "Decisions" section (who decided: user / per recommendation).

Decision "the reviewer is right, the rule is wrong" — do not edit the rule now: a `contradiction` line in `rules-log.md`, the rule changes at the log review (`core/rules-evolution.md`, "Review at the end of the task"); the code fix in this task — per the user's decision.

## Step 5 — Fix plan and discussion (stop 2)

From the `fix` decisions — the "Fix plan" section:

- order: security → blocking → accepted suggestions; dependent fixes — together;
- each: thread(s), files, what changes, tests to add/fix, whether it touches `design.md`/`threats.md`/Swagger/migrations (update them too);
- what is not fixed here: "to /jdi" fixes — a separate list with the reason;
- checks after: `selfcheck.py` gates over changed files with `--accept` (Step 6) and self-check (`self-check.md`, "Running checks");
- **reply texts** for each thread (section "Thread replies", below) and the publication moment: "after 'yes'" for refusals, questions and what is already done in HEAD; "after push" for fixes.

Show the plan with reply texts, discuss, get a "yes". "Yes" to the plan = permission to publish these texts at the stated moments (without `--no-post`). The plan changes — the document changes.

## Step 6 — Execution

- Fixes — per the stack developer's rules: `skills/jdi-code/SKILL.md`, Steps "Rules", "What the SDK already has", "Sample", "Code" (checklist, SDK/core version and slot `sdk.capabilities`, reference example, code with unit tests). Only files from the plan. Same violation in neighboring code outside the threads — not fixed silently: a finding in "Result".
- After each fix — tests of the affected package; at the end — a full run of the stack's tests and linter.
- **Accepting the fixes:** `python3 {DF}/tools/selfcheck/selfcheck.py gate <project root> --task <key> --files <fix files> --accept`; red — fix before the next step.
- **Review of the fixes** — when an accepted thread is [SECURITY] or blocking: before the commit, a repeat round of `/jdi-review` on the delta (`review.md`, "Repeat round"). State ref — the last MR commit before the fixes; previous findings — those accepted threads; files — the fix files. Findings of the round — fixed or sent to the user before the commit.
- **Before the push question** — `python3 {DF}/tools/git/sync.py <project root> --base <MR target branch> --task <key>`; the verdict goes into the question (`git.md#sync`).
- **Thread replies** — a text for each thread in the "Thread replies" section, per "How to write a reply" below. Publishing — per slot `host.reply`; no slot — replies stay drafts, list them in "Result".
  - Right after "yes" to the plan: refusals, answers to questions, "already done in HEAD".
  - After pushing fixes (push — by its own "yes"): "fixed" replies with the hash. No push in this session — these replies stay drafts, list them in "Result".
  - Text changed from the plan — show the new text, get a separate "yes".
  - `--no-post` — publish nothing. Threads are not resolved by us: whoever opened one closes it (unless slot `org.review` lets the author close a thread after the fix). Mark each publication in the document: thread, time, note `id`.
- The task's `rules-log.md` — lines for each comment that touched the rules: `review` (a violation kind absent from checklists and tag catalogs), `contradiction` (reviewer against a rule), `gap` (no rule), `dispute` (touches `core/decisions.md`); the "Proposal" column — where to. Format — `core/rules-evolution.md`.
- Commit — per `git.md` (format — slot `org.git`), one logical change, **only on "yes"**. Remind the user: after significant fixes earlier approvals reset, a reviewer with a blocking comment re-checks (the hosting may reset them by itself — slot `org.review`).

### How to write a reply

Replies go under the user's account to a live developer. General text rule — `core/style.md`, "Any text for people" (essence in the first sentence, no thanks, bureaucratese, retelling or mentioning the framework). For threads:

- 1–3 sentences, essence first: what I did / why not / the answer. Tone as in the thread (informal if the reviewer is).
- Fixed: what exactly and where — file/class, commit hash. Do not retell the diff.
- Rejected: the reason in one sentence and a reference to the rule or regulation (item/tag), if any. Do not argue taste — no rule, say so: "left as is, reason …".
- Question: answer on the merits, if needed — where in the code/design.
- One thought — no list.

```
bad:  Thanks for the comment! You are absolutely right, the exists: check in Request does
      run a DB query. As part of the fix, this check was moved to the service,
      where the lookup is done via the repository. Hope everything is correct now 🙂
good: Moved the check from StoreRequest to BuildingService via the repository, Request now only
      validates the format — 3f9a2c1.

bad:  Thank you for the suggestion. However, according to the rules adopted in the project, data
      between layers is passed via DTOs, so it was decided to keep the current implementation.
good: Kept the DTO: we don't pass arrays between layers (regulation, the item on DTOs along the whole chain),
      otherwise setter typing is lost.
```

## Step 7 — Result

The "Result" section in the document and in chat, no longer than 15 lines (empty until then: non-empty marks a finished task for `tools/journal/journal.py`):

- fixed (threads, files), rejected with reasoning (threads), answered (threads), sent to `/jdi`;
- tests/linter — the result in words, and output on failure;
- replies published / left as drafts (and why — no push, `--no-post`);
- lines in `rules-log.md` and an offer to review them (`core/rules-evolution.md`, "Review at the end of the task");
- what awaits confirmation: commit, push, "fixed" replies.
