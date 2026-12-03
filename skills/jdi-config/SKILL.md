---
name: jdi-config
description: "JDI project setup: add a project rule checked against the framework, create and connect an own module (organization, stack, direction), override an overridable rule; show the module chain, rules, overrides and models"
trigger: /jdi-config
---

# /jdi-config

```
/jdi-config show                                   # modules chain, project rules, overrides, models mode
/jdi-config link <project name>                     # map a relationship with a local project
/jdi-config rule "<text>"                          # a project rule into «Project rules» of AGENTS.md, checked against the framework
/jdi-config module new org|stack|direction <name> [--path <folder>]   # own module, connected in .jdi/modules.json
/jdi-config override <file#anchor | module:file#anchor>               # only a rule marked overridable
```

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`). Talk in the language of `.jdi/settings.json`. Every file write — after the user's "yes" to the shown text; commit — only on their "yes". The framework copy `{DF}` is not edited: own modules live outside it.

## Step 1 — show

`python3 {DF}/tools/modules/slots.py --project <project root>` — the line «project modules», table titles (chains) and the «Overrides» block; `python3 {DF}/tools/project/doc.py show <project root> --sections rules` — rules as a list (none — say so); `python3 {DF}/tools/models/models.py show --project <project root>` — models mode (no config — "all roles on the environment's model"). One message, up to 25 lines; the full table — on request.

For `link`, follow `{DF}/approaches/process/systems.md#link-by-name`.

## Step 2 — rule

1. Find what the framework already says on the topic: grep for the rule's key words over `{DF}/core/`, `{DF}/approaches/`, the files of slots `checklist`, `conventions`, `style`, `security`, `review.tags` from the slot table (Step 1) and «Project rules» of `AGENTS.md`. Read each hit in its file.
2. Verdict, one of:
   - **duplicate** — the framework or «Project rules» of `AGENTS.md` says the same: not added; show where;
   - **adds or tightens** — added;
   - **contradicts a framework rule** — project rules override the framework, except what is not overridable (`{DF}/core/contract.md`, «Rule override»): show the rule it overrides (file, anchor) and ask "yes"; a rule that weakens a [SECURITY] rule (security tag catalogs: `{DF}/approaches/process/security.md` and slot `security`) or cancels «Gaps and disputes» (decide unclear cases without asking) is never added in a project: explain why and offer a proposal to the framework (a `rules-log.md` row, `{DF}/core/rules-evolution.md`);
   - **true for any project of the stack** — added, plus a line: worth proposing to the framework (`{DF}/core/rules-evolution.md`, «Shared or specific»).
3. Write to the section `## Project rules` of `AGENTS.md` in the project root (no file or no section — first `python3 {DF}/tools/project/doc.py draft <project root>`; `{DF}/approaches/process/project-doc.md`): `- <rule> — <why, one line> (<YYYY-MM-DD>)`, overriding — plus `(overrides <file>#<anchor>)`; a «none» line there — replaced.

## Step 3 — module new

1. Questions in one list, with a recommendation each: what the module gives (one line); organization — which `org.*` agreements (branches and commits, MR review, approval before code, service, API format, text language); stack — the project sign file, direction (`--requires`, e.g. `backend`), check commands, analyzers; direction — what a task delivers (result form), its roles, how a result is checked (by program, by a critic, none). Folder: default `.jdi/modules/<name>` (committed — the team gets it); `--path` — the user's folder.
2. `python3 {DF}/tools/modules/new.py <kind> <name> [--title <label>] [--requires <modules>] --path <folder> --project <project root>`: writes the module from the template, adds the line to `.jdi/modules.json`, runs `check.py` and prints what is left (`ready.py`). Own roles of a direction — `new.py role <folder> jdi-<role> --project <project root>` per role, then its step in slot `chain`.
3. Fill each item from the answers and the area's practice; then `python3 {DF}/tools/modules/ready.py <folder>` and `python3 {DF}/tools/modules/check.py --project <project root>` — until both are clean. Module roles and the core roles its chain or slots ask for (the critic — a `critic` step; `{DF}/core/modules.md#core-on-demand`) appear after `install.sh --update <project>`.

## Step 4 — override

1. `python3 {DF}/tools/modules/new.py override <rule> --project <project root> --reason "<replacement and why>"` (`--module <folder>` — into a chosen own module): it checks the rule is marked «overridable by a module» and is not [SECURITY] (`{DF}/core/modules.md`, «Rule override»), finds or creates the project's own module, writes the replacement and runs `check.py`.
2. Refused — the reason from the output in plain words; instead: a project rule (Step 2) that adds or tightens, or a proposal to the framework. Overridable rules — grep `overridable by a module` over `{DF}/core/`, `{DF}/approaches/` and `{DF}/modules/`.
3. Done — `slots.py --project <project root>` shows it in «Overrides»: roles code by the replacement, the reviewer does not count it as a violation.
