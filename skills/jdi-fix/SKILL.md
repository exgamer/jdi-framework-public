---
name: jdi-fix
description: "JDI bug fix: reproduce with a failing test → find the cause → fix it, the test stays; independent review checks the test failed before the fix. Beyond bug-fix boundaries (a feature, a redesign) — /jdi. --step — stops after the cause and after the fix; --hotfix — a hotfix branch per the organization's flow"
trigger: /jdi-fix
---

# /jdi-fix

`{DF}` — the framework root: `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

```
/jdi-fix <bug or task key>            # auto: analysis → test → cause → fix → review → result
/jdi-fix --step <bug or task key>     # stop and "ok" after the cause and after the fix
/jdi-fix --hotfix <bug or task key>   # hotfix branch (slot org.git)
```

Order, boundaries, `bug.md`, the "test failed before the fix" check — `{DF}/approaches/process/bugfix.md`; here — who and when.

## Phase 0 — Context

**Start check** — `{DF}/approaches/process/git.md#start-check`, before anything that gives conclusions.

Read `{DF}/core/principles.md`, `{DF}/approaches/process/bugfix.md`, `{DF}/approaches/process/role-chain.md` (sections "Role context" and "Coordinator: resume and restart"). Project doc — as in `/jdi`, Phase 0 («Project doc»), the brief line — the one in Phase 3 below. You are the coordinator, as in `/jdi` (`{DF}/skills/jdi/SKILL.md`, Phase 0): development and review are done by fresh agents `jdi-code` and `jdi-review`, you write no code (except the code A/B — Phase 3); run labels and names — per the `role-chain.md` table. Stack and slot table (into the agents' brief), task key (tracker number or slug), previous session artifacts (`{TASKS}/<key>/`, continue from them) — as in `/jdi`, Phase 0; code navigation and the resume mark — `role-chain.md`, "Code navigation", "Resume mark" (`resume.py set jdi-fix <key>`; flags — `--flags "--step --hotfix"`, whichever are given). The user's answers along the way — straight into `{TASKS}/<key>/answers.md`.

**Session restart** — `role-chain.md`, "Session restart". At each boundary run `python3 {DF}/tools/usage/session.py context <project root> --task <key>`; «restart: yes» (context over min(250K, 70% of the window) or compacted) or a launch denied with «JDI: restart before the next role» — steps 1–4 of «Session restart» now: everything written down, no agent running, the «Now» line, the reason told to the user; the restart itself — the runtime's operation (slot `runtime.ops`, «restart with resume»). Boundary — after Phase 3 (developer result and the "test failed before the fix" check), after each review round of Phase 4, after Phase 5 before the `rules-log.md` review. The line "Now: Phase N, next step — …" goes into the `bug.md` header (one line, replaces the previous one); a new session resumes from it.

## Phase 1 — Analysis (no questions to the user)

0. Backlog start — `{DF}/approaches/process/role-chain.md#backlog`, «Start» (`backlog.py list --grep`). `/jdi-fix B7` — the row is the task text; run `set --status taken --task <key>`. Matching rows go into the developer's brief as «Known in the backlog».

1. `bugfix.md`, "Steps", item 1 — yourself: symptom, expected behavior and where it comes from, reproduction — from the request, tracker (a key with slot `tracker.issue` — the issue read into `{TASKS}/<key>/issue.md` by that slot first), logs, code (`grep` by error text, route, name) → section "Symptom" of `bug.md`. Read only what the symptom and the boundaries need — the developer looks for the cause.
2. Boundaries: the fix is already clearly beyond `bugfix.md`, "Boundaries" — stop, propose `/jdi <key>` with `bug.md`; a stop without a fix — `stop-exit` below.
3. Environment pre-check — tests can be built and run (as in `/jdi`, Phase 1, item 5).

**`stop-exit`** — every exit without a fix (beyond the boundaries, "does not reproduce", "out of scope", the user drops the bug): `python3 {DF}/tools/usage/session.py spend <project root> --task <key> --task-kind fix --route fix --outcome stopped` (`role-chain.md`, «usage»), then `resume.py done jdi-fix <key> --note "<reason>"`.

## Phase 2 — Questions

One message, only what blocks the work: unclear expected behavior, no data to reproduce, environment. Each — options and a recommendation. Working branch: "I'll create `<branch>` from `<base>` — ok?". Name and base — per slot `org.git`; no slot — `{DF}/approaches/process/git.md`, "Branches"; a library package — from `main`. With `--hotfix` the base is the hotfix base of `org.git`. Absent in `origin` or no slot — stop and ask with options (`git.md#fallback`); no quiet `main`. Last item — the new-questions policy, as in `/jdi`, Phase 2. No questions — straight to Phase 3, saying what will be done. Autonomy «questions: recommended» (`guard.py autonomy`) — no message: recommendations taken (`role-chain.md#autonomy`).

## Phase 3 — Fix

Branch per the answer, from the fresh `origin/<base>` after `git fetch` (`{DF}/approaches/process/git.md#sync`); the tree must be clean — `git status --porcelain -- . ':!.jdi' ':!.claude' ':!.opencode' ':!AGENTS.md' ':!CLAUDE.md'` empty (JDI install files, task artifacts, the project doc and its bridge files do not count; nor do the audit's confirming test files — `{DF}/approaches/process/security-audit.md#confirm-by-test`, as `{DF}/approaches/process/bugfix.md` allows bug tests for `/jdi`), otherwise a question (the check before the fix takes code from `HEAD`). Red base — lazy, as in `/jdi` (`{DF}/approaches/process/self-check.md`, "Running checks"). Who writes the fix — `python3 {DF}/tools/context/ab.py code <project root> --task <key>` (`{DF}/approaches/process/role-chain.md#self-code`): `self` — you, by the same steps and checks (the brief below — not needed); `agent` — a fresh `jdi-code` agent, brief per `role-chain.md#brief` (artifacts — `bug.md` (+ `answers.md`); Language, Checked state, Slot table, Done when, Check, Handoff, Project doc — as in that template) with the additions of mode `fix`:

```
Mode: fix — {DF}/approaches/process/bugfix.md, "Steps", items 2–7.
Base branch: <base> (with --hotfix — the hotfix base).
Done when: the bug test fails before the fix and passes after; result — per `bugfix.md`.
```

Developer result — per `bugfix.md`: "Test", "Cause", "Fix", "Corrupted data", "Out of scope" are written in `bug.md`; returned "does not reproduce" or "out of scope" — stop, show the user (`bugfix.md`) — no code change without a "yes"; the user moves to `/jdi` (the bug test stays in the tree and joins the plan — `bugfix.md`, "Boundaries") or drops the bug — `stop-exit` (Phase 1).

After the result:
1. `git status` — only files named in `bug.md` changed (and `AGENTS.md` with its bridge files — `{DF}/approaches/process/project-doc.md`); role gates — `selfcheck.py gate … --accept` (`{DF}/approaches/process/self-check.md`, "Running checks").
2. **The "test failed before the fix" check** — yourself, `selfcheck.py prefix` (`bugfix.md`, "Check before the fix"); result — into `bug.md`, "Test". Exit 1 — send the same developer (`SendMessage`, exception — `bugfix.md`, "Same developer") back to `bugfix.md`, "Steps", item 2; a second time — stop, show.

`--step` — stop and "ok" after "Cause" (the developer returns it before changing code: in the brief — "stop after the cause, item 4"; after "ok" the same agent continues via `SendMessage`) and after the fix.

## Phase 4 — Review

Before it — the base signal `python3 {DF}/tools/git/sync.py <project root> --base <base> --task <key>` (`git.md#sync`; exit 2 — a question: merge now on a commit «yes», or at the end). `jdi-review`, brief with mode `fix` and the base branch (task base per slot `org.git`, with `--hotfix` — the hotfix base; no slot and for a library package — `main`) → `review.md`: a normal diff review + `bugfix.md`, "Bug fix review". Fixes and repeat rounds — as in `/jdi`, Phase 6, review depth too (`{DF}/core/principles.md#review-depth`; arm `self` of Phase 3 — you; else a fresh developer on the findings, rounds on the delta, at most 3 rounds); the fix brief — with `Mode: fix` and finding numbers, the developer updates "Fix" and, if the finding is about it, "Corrupted data" in `bug.md`; the bug test changed — repeat the check before the fix.

## Phase 5 — Result

First the sync with the base and the full run — as in `/jdi`, Phase 7 («Sync with the base», «Full run»): `sync.py` exit 0 — `selfcheck.py … --full` now, once, after the review and fixes; behind — the full run after the commit and the merge; red — as in `/jdi`, Phase 7. Then the project doc check — as in `/jdi`, Phase 7; the project backlog — the End step of `{DF}/approaches/process/role-chain.md#backlog` (found outside the change, the defect in neighboring places left out of scope); the bug came as a tracker key — the result back to its issue, `{DF}/approaches/process/role-chain.md#tracker-result` (its plan — in `result.md` below, the write on «yes» asked in chat); a project linked to an audit — `systems.py audit-event` (`role-chain.md#systems`, «End»); the order of the end — `role-chain.md#route-end`: spend line, `result.md`, `health.py --write`, `result.py final`.

Then the list below goes to `{TASKS}/<key>/result.md`; in chat — as in `/jdi`, Phase 7 (`{DF}/core/principles.md#brevity`, «Chat»):
- symptom and cause — one line each; where fixed (files);
- bug test: path and name; check on the pre-fix copy — fails / not run (why); full run — result;
- the same defect in neighboring places — fixed / out of scope; impact — what was run;
- corrupted data — what the bug could write, how to find it, how to restore (`bug.md`, "Corrupted data"): on stage/prod — a ready command for a human, locally — the question "run it?", on "yes" you run it yourself, each operation separately (`bugfix.md`, "Steps", item 7);
- the verdict of the independent AI review (`/jdi`, Phase 7: "independent AI review", not "review passed"); out of scope — what is proposed separately;
- the section «Unverified and inexact» (`{DF}/core/principles.md#checked-only`; no items — «—»), then the line `Not checked: <what and the risk>` (`{DF}/core/principles.md#not-checked`);
- `--hotfix` — branch from the hotfix base and a line about carrying the fix over per the organization's branch flow (slot `org.git`); no slot or no base — Phase 2 (`git.md#fallback`); a library package — `--hotfix` does not apply, branch from `main`;
- usage — `python3 {DF}/tools/usage/session.py spend <project root> --task <key> --task-kind fix --route fix` (slot `runtime.usage`; none — "spend not measured"), a line in the result;
- ready to commit: branch and message per `{DF}/approaches/process/git.md` and slot `org.git` (task artifacts — `git.md`, "Commits"), no Claude/AI signatures (`{DF}/core/principles.md`, "Git"). **Commit and push — only after an explicit "yes"**; the MR — `git.md#mr-open` (a question only with slot `host.open`, else the draft stays in `result.md`).

`result.md` written — `health.py --write`, then `python3 {DF}/tools/guard/result.py final <project root> <key>` before the message (`role-chain.md#route-end`): exit 1 — fix `result.md` and repeat.

Then — the `rules-log.md` review, as in `/jdi`, Phase 8 (mark — `resume.py done jdi-fix <key> --note "<commit or decision>"`). A bug whose class a rule can catch — a row in `rules-log.md` proposing "framework: a tag in the catalog and a checklist item (core or stack)" (`{DF}/core/rules-evolution.md`, "When to add").
