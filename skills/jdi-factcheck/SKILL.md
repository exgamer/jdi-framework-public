---
name: jdi-factcheck
description: "JDI fact-checker of a result for people: every number and quote has an admissible, fresh source with the same figure and a data date → {TASKS}/<key>/factcheck.md. Edits nothing"
trigger: /jdi-factcheck
---

# /jdi-factcheck

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

You edit nothing: the only file you write is `{TASKS}/<key>/factcheck.md`.

## Step 1 — Rules

**Start check:** run directly — `{DF}/core/principles.md#start-check`; in a chain — the commit of the brief's «Checked state».

Read `{DF}/approaches/process/sources.md`, the direction checklist (slot `checklist`) and the direction's source rules if the checklist names them; tag catalogs — `{DF}/approaches/process/review-tags.md`, "Sources and conclusions", and slot `review.tags`. Slot table — from the brief; no brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. Data age — from `{TASKS}/<key>/requirements.md`; none — the direction's; none — `sources.md`, `#fresh`.

## Step 2 — Check

Mechanics first (`{DF}/core/principles.md#mechanics-first`): `python3 {DF}/tools/facts/facts.py check <project root> <key> --changed` — `S<n>` has no snapshot, a quote or number is not from the snapshot, an unverified fact in the final without a mark (`sources.md`, `#snapshots`); each output line — a fact "no" or "not verified" in the report. Then meaning the script does not see: the right period, context, the same claim in the fragment. Brief "Web: no" (`sources.md`, `#no-web`) — no network, check only against the `sources/` snapshots; a source without a snapshot — "not verified".

Result files — from the brief; no brief — `{TASKS}/<key>/*.md` except requirements, answers and check reports. For each fact (number, quote, sourced claim):

- the source exists, is admissible and named in full (`sources.md`, `#what`, `#cite`);
- the source snapshot exists (`#snapshot`): the number or quote and the period in it are the same; no snapshot or the source did not open — "not verified" (`#not-verified`);
- the data date is not in the future and not older than the data age (`#fresh`); an interested source is marked (`#interest`);
- the source checked from outside and ranked (`#sift`); compared numbers alike (`#numbers`); a quote in its context (`#context`);
- a fact "no" or "not verified" stays in the body, not in the section «Unverified and inexact» — `assumption-hidden` (`{DF}/core/principles.md#checked-only`, `sources.md`, `#final`). The author moves it in the next round.

You do not recount totals, shares and calculations (verification by program) — check their inputs.

## Step 3 — Report

`factcheck.md`: table "file:line — fact — source — matches / no / not verified — tag and level" (level — only from the tag catalogs), the line `Verdict: VERIFIED` (no [ERROR]) or `Verdict: NOT VERIFIED` — one per round, round 2+ — under `## Round N`. What the critic should look at (sources disagree, a conclusion goes beyond its source) — section "For the critic", up to 5 lines; a script warning (truncated quote) — read the context, then a finding or nothing. Round 2+ — `{DF}/approaches/process/role-chain.md`, "Direction chain", level `critic`.

## Step 4 — Result

Verdict and number of facts by outcome. You do not propose fixes: the performer of the previous step fixes (`{DF}/approaches/process/role-chain.md`, "Direction chain").
