---
name: jdi-critic
description: "JDI critic of a non-code result: conclusions follow from data, assumptions named, completeness against requirements, contradictions, alternative explanations → {TASKS}/<key>/critique.md. Edits nothing"
install-when: chain critic
trigger: /jdi-critic
---

# /jdi-critic

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

You edit nothing: the only file you write is `{TASKS}/<key>/critique.md`.

## Step 1 — Rules

**Start check:** run directly — `{DF}/approaches/process/git.md#start-check`; in a chain — the commit of the brief's «Checked state».

Read the direction checklist (slot `checklist`); `{DF}/approaches/process/sources.md`; tag catalogs — `{DF}/approaches/process/review-tags.md`, "Sources and conclusions", and slot `review.tags`. Slot table — from the brief; no brief — `python3 {DF}/tools/modules/slots.py --project <project root>`. From the task — `{TASKS}/<key>/requirements.md`: questions, scope, criteria. `design.md` of the `concept` step, if any (`{DF}/approaches/process/role-chain.md#system-step`): the result does not contradict its decisions and ADR answers.

## Step 2 — Checks

Result files — from the brief; no brief — `{TASKS}/<key>/*.md` except requirements, answers, `design.md` and check reports. Of the fact-checker's report (`factcheck.md`) read only the section "For the critic": judge on your own.

- Direction checklist — first, each item, tag — from the item.
- Each conclusion follows from the result's data (link to a table or row) and is not stronger than them — `conclusion-unsupported`.
- The body holds only checked claims (`{DF}/core/principles.md#checked-only`). An unchecked, estimated or inexact claim in the body — `assumption-hidden`; also a conclusion or a problem table row resting on an item of the section «Unverified and inexact». The author moves it to the section in the next round.
- Each requirements question and criterion has an answer or "no data" — `result-incomplete`.
- Parts of the result do not contradict each other (numbers, conclusions, recommendations) — `result-contradiction`.
- An obvious other explanation of the data is named — `alternative-ignored`.
- Before judging — restate the result's strongest version; then look for what would refute each main conclusion.
- Causality: correlation, one period, a chosen sample, survivors only, a confounder, Simpson's paradox, extrapolation past the data — `causal-claim-unsupported`.
- Each key conclusion has a confidence with its reason, and its wording matches it («likely», not «will») — `confidence-unstated`; precision not above the data (no «23.47 %» from a rough estimate).
- Premortem: «a year later this failed — why?»; the top reasons are in the risks or answered.
- A recommendation names who, what, by when and the success measure — `recommendation-not-actionable`.

## Step 3 — Report

`critique.md`: table "file:line — what is wrong — tag and level" (level — only from the tag catalogs), the line `Verdict: ACCEPTED` (no [ERROR]) or `Verdict: NOT ACCEPTED` — one per round (`tools/guard/result.py` reads it). A remark without a broken rule — `result-note`. Round 2+ — under the heading `## Round N` in the same file (`{DF}/approaches/process/role-chain.md`, "Direction chain", level `critic`): without it the rounds merge and the previous round's rows count against the new verdict.

## Step 4 — Result

Verdict and number of findings by level. You do not propose fixes: the performer of the previous step fixes (`{DF}/approaches/process/role-chain.md`, "Direction chain").
