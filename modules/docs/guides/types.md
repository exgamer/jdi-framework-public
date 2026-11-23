# Document types

How to pick a document type and a kind. The rule — `checklist.md#type`; tag — `docs-incomplete`.

---

## <a id="diataxis"></a>Four types (Diátaxis) and readme

| Type | Reader's need | Reader's state | Form | Not in it |
|---|---|---|---|---|
| tutorial | learn by doing | new, at study | one safe path to a visible result; every step works | choices, theory, all options |
| how-to | reach a goal | knows the basics, at work | goal, prerequisites, numbered steps, result check | teaching, background |
| reference | look up a fact | at work | complete, exact, same structure for every item | steps, opinions |
| explanation | understand why | at study, away from the task | context, reasons, trade-offs, alternatives | steps, full parameter lists |
| readme | decide and start | first contact | what it is, Install, Usage, configuration, help, license | full reference |

Why: a document with two types serves no reader well. A learner gets lost in options; a worker reads theory to find one step.

## <a id="pick"></a>How to pick

Ask in order. The first "yes" gives the type.

1. Does the reader meet the system for the first time and decide whether to use it? — readme.
2. Does the reader learn a skill and has no goal of their own yet? — tutorial.
3. Does the reader have a concrete goal ("roll back a release", "add a field")? — how-to.
4. Does the reader look up a value, parameter, code or contract? — reference.
5. Does the reader ask "why is it so" or "what are the options"? — explanation.

- A request covers two needs — write two documents and link them. Example: "deploy guide with all config options" → a how-to and a reference page with the options.
- A section of another type inside a document — a link to that document, not a copy (`checklist.md#one-place`).
- Unclear reader or goal — a question in the result, not a guess.

## <a id="kinds"></a>Document kinds

A kind is a known form; its type goes into the `docs.md` list, the kind — in brackets after it for adr, runbook, postmortem, onboarding, changelog («— how-to (runbook) —»), checked by `verify.py`.

| Kind | Type | Rules | Template |
|---|---|---|---|
| README of a service or library | readme | slot `docs.guides` (`doc-readme`) | `results/readme.md` |
| Tutorial, getting started | tutorial | `#tutorial` below | `results/tutorial.md` |
| How-to, procedure, deploy guide | how-to | `#how-to` below | `results/how-to.md` |
| Runbook | how-to | slot `docs.guides` (`doc-ops`), «Runbook» | `results/runbook.md` |
| Onboarding guide | tutorial | slot `docs.guides` (`doc-onboarding`) | `results/onboarding.md` |
| API reference | reference | slot `docs.guides` (`doc-api`) | `results/api.md` |
| Configuration, CLI, error codes | reference | `#reference` below | — |
| Changelog | reference | slot `docs.guides` (`doc-changelog`) | `results/changelog.md` |
| Release notes | explanation | slot `docs.guides` (`doc-changelog`), «Release notes» | — |
| ADR | explanation | slot `docs.guides` (`doc-adr`) | `results/adr.md` |
| RFC, design document | explanation | slot `docs.guides` (`doc-adr`), «RFC and design document» | — |
| Postmortem | explanation | slot `docs.guides` (`doc-ops`), «Postmortem» | `results/postmortem.md` |
| Architecture overview | explanation | slot `docs.guides` (`doc-diagrams`) | — |

Every kind also follows slot `docs.guides` (`doc-style`) and (`doc-structure`). More kinds and their templates (concept, glossary, troubleshooting, installation) — The Good Docs Project templates; adapt them to the project's style.

## <a id="tutorial"></a>Tutorial

- One path, no choices. Every step gives a visible result the reader can compare.
- Name the end result in the first paragraph: "you will build X and see Y".
- Prerequisites with versions. The reader starts from a clean state.
- Explain only what the step needs. Deeper reasons — a link to an explanation.
- Check the whole path from a clean state before publishing. Why: a tutorial broken at step 5 loses the reader at step 5.

## <a id="how-to"></a>How-to

- The title names the goal: "Roll back a release", not "Rollbacks".
- Start with when to use it and the prerequisites: access, tools, versions.
- Numbered steps. One action per step, then the expected result (slot `docs.guides` (`doc-style`), «Steps»).
- A step that changes the system — a result check and a rollback (`checklist.md#rollback`).
- Branches — a short condition at the step: "If the job is still running, wait for it". A long branch — a separate how-to.

## <a id="reference"></a>Reference

- Same structure for every item: name, type, default, allowed values, example, since-version.
- Complete: every item of the system, or the stated scope ("public flags only").
- Generate it from the source when possible (OpenAPI, `--help`, config schema). Why: a hand copy goes stale on the next release.
- Sort by the reader's lookup order: alphabet, or the order in the file the reader edits.

## <a id="explanation"></a>Explanation

- Answer one "why" or "how does it work". Name it in the title: "Why events go through an outbox".
- Give context, the options considered and the trade-offs. Opinions are allowed and marked as such.
- No step lists. A procedure the reader needs — a link to a how-to.
