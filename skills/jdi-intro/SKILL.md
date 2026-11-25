---
name: jdi-intro
description: "JDI tour for a new user: which command when, how a task runs and when the user is needed, artifacts, resuming after a restart, usage, project rules; ends with a first task for their goal. Changes nothing"
trigger: /jdi-intro
---

# /jdi-intro

```
/jdi-intro            # the whole tour, for the user's goal
/jdi-intro <topic>    # one topic: "commands", "modes", "resume", "usage", "analyzers", "rules", "setup" …
```

`{DF}` — the framework root: `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop.

The tour only tells: no file or git changes, no agents or other commands, no resume mark. The tour hint in the project's first session comes from a hook (`{DF}/tools/resume/resume.py`); the tour does not touch it.

## Source — `GUIDE.md`, not your own copy

Before the tour read from `{DF}/GUIDE.md` only: the opening (up to «Problems it solves»), «How work looks», «Roles», «Models: cloud, local, hybrid», «What is checked by program», «Getting started» — not the rule-structure sections. `{DF}/TOOLS.md` — not in full: only the section of the step you are explaining («Checks and gates», «Sessions, usage, journals», «Models and context»; `grep -n '^## '` for offsets). Take commands, scenarios, modes and tools only from there, briefly in your own words. Not in the guide — say so and link `{DF}/skills/<command>/SKILL.md`, do not make it up. The guide contradicts the command's skill (`{DF}/skills/<command>/SKILL.md`) — describe that command per its skill and say the guide is outdated: a proposal for the framework maintainer.

## Step 1 — Goal

Detect the stack yourself, as `/jdi` does (`python3 {DF}/tools/modules/slots.py --project <project root>`), without asking; no stack module (frontend, Python, the folder is not a project) — say so: `/jdi` still works, at the "no stack module" level (GUIDE.md, "Scenarios"), the tour — without stack examples. In one message: what the framework is (2–3 lines from the start of `{DF}/README.md`), the detected stack, the installed directions (`kind: direction` in `{DF}/modules/*/module.json`, label `title`) and one question — where they want to start: new feature · small change · document opinion · bug · review of someone else's MR · reviewer comments in your MR · legacy refactor or migration · security audit · a non-code task (one item per installed non-code direction — with its own `chain` slot) · just look around. "bug" or "feature" is enough as an answer. A goal of a direction not installed (GUIDE.md, the "Direction" row) — say so: `./install.sh <project>` from the framework clone, step "Directions" (INSTALL.md); the tour goes on with what is installed.

## Step 2 — Tour

Parts one at a time, each 5–10 lines, with the file that has more; at the end of a part — "next / question / enough". "Enough" — straight to Step 3. Order and emphasis — per the goal from Step 1: the command for the goal — first and in more detail, the rest — one line each.

1. **Commands and scenarios** — the GUIDE.md "Roles" table and "Scenarios": which command when; `/jdi` picks the route itself — document opinion, short for a small task, full, bug — to `/jdi-fix`; `--full` / `--short` — by hand. A non-code goal — the direction's chain (its `module.json`, slot `chain`) instead of the development steps: e.g. analyst → researcher → fact-checker (`/jdi-factcheck`: every number and quote against its source snapshot) → critic (`/jdi-critic`: conclusions follow from the data, assumptions named) → review; both only report, edit nothing, and run inside the chain, not by hand.
2. **How a task runs** — "How the work looks": exploration → one list of questions ("1 — yes, 2 — B, the rest per recommendation") → code in waves → QA → independent review → result → log review. The user is needed for answers (permissions the plan needs — commit, DB, external — are items of the same list, re-confirmed at the action), the log and "yes" to commit; in a long task — also a session restart; a DB action on real data — on their "yes". Commit and push — only on their "yes".
3. **Modes** — `--step` (stop after each role — for the first task), `--hotfix` of `/jdi-fix`, refactor and stack migration (the question "contract or by the rules"), `/jdi-review --mr` (findings into the MR after «yes» to the plan, `--no-post` — the report only), `/jdi-parallel` (several tasks at once), `/jdi-security audit`, `/jdi-audit` (a system of several repositories, from a workspace folder).
4. **Artifacts and resuming** — `docs/tasks/<key>/` (what is in which files); the project backlog `docs/backlog.md` — one queue between tasks (deferred, debt, risks), `/jdi` without a task — the project summary; after a session restart (`runtime.ops`, "restart with resume") "continue" is enough, without the hook — `/jdi` without a task; a long task asks for a session restart itself.
5. **Usage and checks** — `tools/usage/session.py spend` (the task's `usage.md` from the runtime's sessions, the metrics log — estimates of next tasks come from it), `tools/selfcheck/selfcheck.py` (build, tests, linter and framework analyzers in one command; the developer does not hand over red; what the analyzer does not catch — the "check by eye" list); what each analyzer catches — GUIDE.md, "What is checked by program". Before work `/jdi` runs `tools/route/route.py` (short or full path by the request's signs); the reviewer — `tools/impact/impact.py` (uses of what the diff changed: enum values, env variables, removed declarations); a non-code result — `tools/facts/facts.py` and the direction's `verify.py` (numbers against sources, recount). The user runs none of them by hand.
6. **Models** — only with a model config (`python3 {DF}/tools/models/models.py show --project <project root>`, line "session"): a session model in compact mode (small window, local) — `/jdi` takes only small tasks by the short path and honestly stops a larger one with options (split it, a bigger-window or hybrid model, by hand); a non-code direction chain also stops there; an empty model answer is an error, not a result; hybrid — chosen roles on the local model, the orchestrator in the cloud; a small local model (qwen3-14b on one 12 GB card) — only small fixes and may fail, prefer hybrid or a bigger, faster model (the runtime module's setup guide, "What to expect"); before work — `models.py check` (GUIDE.md, "Problems it solves"). No config — skip this part.
7. **Rules and setup** — the project rules («Project rules» of `AGENTS.md`) take precedence over the framework (except a rule with [SECURITY] — `core/contract.md`, «Rule override»); disagree with a rule — propose changing it (a row in `rules-log.md`, review at the end of the task), not a workaround; the framework is edited by the maintainer (`/jdi-rule`, installed with `install.sh --maintainer`). A tool missing on the machine (linter, `glab`, docker) — `install.sh --doctor <project>` from the framework clone. `/jdi-config` (GUIDE.md, "Roles"): `rule "<text>"` — a project rule checked against the framework, `module new org|stack|direction <name>` — own module, `override <rule>` — a rule marked overridable, `show` — what is connected.

`/jdi-intro <topic>` — the stack from Step 1 (yourself, no question), this part and Step 3; no goal given — in Step 3 the "look around" option.

## Step 3 — First task

For the goal — a ready command line: feature — `/jdi --step <task>`, small change — `/jdi <task>` (short path; in compact mode — the only kind `/jdi` takes), opinion — `/jdi look at <document> and give an opinion`, bug — `/jdi-fix --step <bug>`, MR — `/jdi-review --mr <id>` or `/jdi-mr <id>`, refactor — `/jdi --step refactor <module>`, migration — `/jdi --step migrate <module> from php to go`, audit — `/jdi-security audit` (a system of several repositories — `/jdi-audit`), a non-code direction — `/jdi --step <task>` with a typical task of that direction (its `README.md` or result forms `results/`), "look around" — the stack reference example (slot `example`; stack not found — reference examples of all stack modules: slot `example` in `{DF}/modules/*/module.json` of modules with `kind: stack`) and `/jdi --step` on a small task. Do not run it yourself — the user sends the task.
