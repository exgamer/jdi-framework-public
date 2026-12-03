---
name: jdi-ux
description: "UX designer (design module): requirements → users and jobs, flows with branches, screens with all states, IA, forms, content, accessibility, walkthrough → {TASKS}/<key>/ux.md, before the UI designer and the architect; `assess code|live` — assessment of a built product in any project (scenarios, heuristics, accessibility, consistency) → ux-review.md"
trigger: /jdi-ux
---

# /jdi-ux

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

Modes: design (default, Steps 1–5) — a task's screens before code; `assess code|live [<screens or section>]` — a built product (Steps A1–A5), alone in any project or in a system audit's `design` dimension; mode `code` — by the code, `live` — the running app (`{DF}/approaches/process/ui-view.md`).

## Step 1 — Rules and task

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Slot table — from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Read the UX practices (slot `design.ux`), the surface ones (slot `design.surface`) and the result forms (slot `design.results`, section `ux.md`); from the task — `{TASKS}/<key>/requirements.md`: participants, scenarios, rules, terms, «Screens». The project's existing screens the task touches — read them (routes, components, texts), so flows extend what users already know.

## Step 2 — Jobs and flows

Users and jobs from the participants and scenarios; a flow per scenario — main, alternative, negative — with branches, entry and exit (`#goal`, `#flows`). A screen idea that serves no scenario — out.

## Step 3 — Screens and content

The «Screens» table — one row per new or changed screen, the mockup file name for the UI designer, every state (`#states`); IA and navigation (`#ia`), forms (`#forms`), the content table — buttons, headings, empty, error and permission texts in the task's terms (`#content`); accessibility decisions (`#a11y`); no deceptive patterns (`#honest`).

## Step 4 — Walkthrough

A cognitive walkthrough of each flow and a heuristic pass (`#walkthrough`) → section «Walkthrough»; what you fixed — fixed in the flows; what needs real users or data — «Open questions» with a recommendation.

## Step 5 — Result

`ux.md` written; summary per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: screens and states, flows, open questions.

## Assess mode

### Step A1 — Rules and priorities

Slot table — from the brief, without one — `slots.py --project <project root>`. Read slot `design.assess`, the result form (slot `design.results`, `ux-review.md`), `checklist.md#built` (slot `design.checklist`), the tags (slot `design.tags`) and `{DF}/approaches/process/ui-view.md`. Key — from the brief, else `ux-<date>`. Questions in one list (`design.assess`, «What matters»): goals, main roles, complaints, metrics, scope; `live` — the app start or the stand, «yes» to run, a test account per role. `live` without the «yes» or the start — `code` with the reason.

### Step A2 — Roles and jobs

From routes, menus, permissions and screens — roles and their key jobs → the user confirms (in an audit — the coordinator's Phase 4 list).

### Step A3 — Scenarios

Each key job: `live` — a `ui.look` scenario per role with a `shot` per step at the project's widths (`--dark` where the product has a dark theme), every screenshot read; `code` — the routes and handlers the steps go through. Steps, dead ends, errors and recovery, no permission.

### Step A4 — Assessment

`checklist.md#built`, the heuristics, accessibility (`live` — the `ui.look` findings judged, a keyboard pass of the main scenario), hierarchy, consistency, texts; «Opinion» and «Research plan» apart from findings.

### Step A5 — Result

`{TASKS}/<key>/ux-review.md` (in an audit — the path of the brief) by the form; `python3 {DF}/modules/design/verify.py <project root> <key>` (in an audit — `verify.py --review <the brief's path>`) — 0 findings (or each explained); summary per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: mode, roles and jobs, findings by level, the main problems, «Not checked».
