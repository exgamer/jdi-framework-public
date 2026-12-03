---
name: jdi-ui
description: "UI designer (design module): ux.md → visual system on design tokens (DTCG), components and states, contrast, breakpoints, motion, mockups as HTML pages → {TASKS}/<key>/ui.md and design/; verified by verify.py"
trigger: /jdi-ui
---

# /jdi-ui

`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

## Step 1 — Rules, task, the existing look

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Slot table — from the brief; without a brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Read the UI practices (slot `design.visual`) and the surface ones (slot `design.surface`), the result forms (slot `design.results`), the UI direction's design-system rule when the table has one (slot `patterns`); from the task — `requirements.md` and `ux.md`. The project's look: token files (CSS variables, a Tailwind theme, a tokens JSON), the UI kit, two or three screens close to the task — extend them (`#existing`); a mockup from a design tool — its tokens through slot `design.import` (`#import`), listed names — open questions.

## Step 2 — System

Direction (`#existing`: the existing look, or 2–3 directions with a recommendation for a new one); tokens — `design/tokens.json` in DTCG and `design/tokens.css` (`#tokens`): the project's tokens first, a new one only for a value the system lacks; colors and the contrast table (`#color`), type (`#type`), space (`#space`), components with all states from the kit first (`#components`), the surface's layout, targets and conventions (slot `design.surface`: web — `#layout`, a mobile app — `#platforms`), motion (`#motion`); themes — `tokens.<theme>.json` and their pairs in the contrast table.

## Step 3 — Mockups

One `design/<file>.html` per «Screens» row of `ux.md` (`#mockups`): copy from the content table, edge data, every state as its own section, styles only via `var(--…)`, labels, alt texts and accessible names; the project's breakpoints; light and dark where both exist.

## Step 4 — Program check

The slot `design.verify` command (`python3 {DF}/modules/design/verify.py <project root> <key>`) — fix every finding until exit 0. Slot `ui.look` filled — each mockup at the project's widths (`--url file://…/design/<file>.html`, `ui.look`, «When»): open the screenshots, fix overflow and clipped text.

## Step 5 — Result

`ui.md` with the hand-off (`#handoff`); summary per `{DF}/approaches/process/subagent.md`, «Summary to the orchestrator»: the direction, new tokens and components, mockup files (to open in a browser), `verify.py` result, open questions.
