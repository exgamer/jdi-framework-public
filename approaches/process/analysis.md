# Requirements analysis: the `/jdi-analyst` role

Turns task text (often business text: "shops want promo codes", "the admin should see only their own") into **requirements** that allow unambiguous design, code and tests.

First step of `/jdi` discovery, before the architect. Output — `docs/tasks/<key>/requirements.md`. The analyst does not ask questions — they go to the shared `/jdi` list (Phase 2).

---

## What it does

1. **Reads the task and context**: task text, links, tracker (an issue read by slot `tracker.issue` — `docs/tasks/<key>/issue.md`; the tracker's objects and fields — slot `tracker.api`; the organization's issue types, links and fields — slot `org.tracker`); similar functionality already in the project; the project glossary, if any.
2. **Participants and permissions**: who acts (buyer, shop employee, admin, external system, cron) and what each may do; what limits each (own shop, own parking, own data).
3. **Scenarios**: each participant's main path + alternative and negative ones (no permission, no data, repeat, **concurrently** — two participants/two clicks/repeated callback/several instances, external system unavailable, stale data; slot `patterns` (`concurrency`)) — only cases with their own branch in a rule (`testing.md#only-needed`). A user interface — section **«Screens»**: each screen the task adds or changes, `new` or `changed` (the UI design step reads it, `skills/jdi/SKILL.md`, Phase 1).
4. **Business rules** — exact, verifiable wording: not "limit per buyer" but "the limit is counted by `customer_id`; does a cancelled order return the usage: yes/no?". Each rule is numbered; tests reference it. A requirement numbered in its source document (`FR-12` of a requirements spec) — cite that number, do not copy its text. A rule that must hold across several entities or services at once (a total, a status pair, a sum computed in two places) — also an **invariant** `I<n>` with where it is enforced: QA writes a case per place it can break.
5. **Acceptance criteria** — verifiable "given / when / then" statements over scenarios and rules; QA writes cases from them, review checks code against them.
6. **Non-functional**: speed (which operations are hot and what response time is acceptable), volumes (rows, requests per second, export size — slot `patterns` (`performance`)), availability, audit/history, localization (kz/ru/en), time and timezone, money (currency, rounding); an external input — what stands in front of the service (`security.md#front`).
7. **Boundaries**: what is in the task, what is explicitly not, what is deferred — the minimal working slice (`core/principles.md`, "Scope"). **Parts** — the request holds sub-goals that are tasks by themselves (own participants or scenarios, own AC, another service or repository, a stage of a roadmap): each part — its scenarios and AC, and what it needs from another part (its result, a contract, nothing); the architect decides the order and how to run them (`planning.md`, «Parts»).
8. **Terms**: what each word of the task means in this project (is the promo code case-sensitive? is "active" a status or a period?).
**How to find what the task does not say** (items 3–8): every rule gets a concrete example with numbers (it becomes an AC — a rule with no example is not yet clear); every entity — its lifecycle (who creates, changes, deletes or archives it, what history is kept); every action — the role × action permission table; hidden needs — audit, notifications, exports, localization, accessibility, existing data migration, limits and abuse, personal data retention; a domain with many events — events in past tense on a timeline, then who triggers each and what it changes. Non-functional — in numbers (p95, availability, volume), not adjectives.

9. **Ambiguities** — everything not derivable from the task and the project: a question with options and a recommendation (to the shared list). A question only people outside the task answer — whom it is for and by when. What code or meaning answers — find out and record where from.

A technical task ("add an index", "rename a file") — two lines: what, and the done criterion.

## `requirements.md` format

`## ` headings — only these, verbatim; the note in brackets may be dropped (`result.py check` holds others; a direction chain without `code` — its own sections).

```markdown
# Requirements — <key>

**Goal:** 1–2 sentences: why the business needs it.
**Subject:** system | other — only in a chain without `code` when slot `chain.system-step` is filled (`role-chain.md#system-step`): `system` — the task describes a future system (own storage, contracts or events with other systems, integrations).

## Participants
| Participant | Can do | Limited by |
|---|---|---|

## Scenarios
- S1 <participant>: <main path>
  - S1.a <alternative / negative>

## Business rules
- R1 <exact wording> | R1 = FR-12 (<source document>)
- R2 …

## Acceptance criteria
- AC1 (S1, R1) Given … When … Then …

## Invariants (rules over several entities or services; none — omit)
- I1 <a rule that must always hold, e.g. «every shipped order has a paid invoice», «the amount is the same in every service computing it»> — where it is enforced

## Non-functional
- …

## Boundaries
- In: …  Out: …  Deferred: …
- Parts (only when the request holds separate sub-goals): P1 <sub-goal> — scenarios, AC…; needs from P2: <result / contract / nothing>
- Stages (only a product of several stages or modules): stage → what it delivers; this task — its stage in full, later stages — goals only

## Screens (a user interface only)
| Screen | Change |
|---|---|
| <screen> | new / changed: <what changes in it> |

## Terms
- …

## Ambiguities (→ shared question list)
- Q1 <question> — options, recommendation; what is already found out and where from; outside the task — for: <whom>, by: <date>
```

## Who uses it

| Role | Takes from `requirements.md` |
|---|---|
| Architect | "What and why", API and data — from scenarios and rules; acceptance criteria — referenced in `design.md` |
| Security engineer | participants, permissions, limits — the basis of the threat model |
| Developer | rules R* — how to implement; AC* — done criteria |
| QA | AC* → test cases one to one, S*.a — negative cases |
| UI design (slot `design.roles`) | «Screens» — whether the step runs and what it covers; scenarios and terms — flows and copy |
| Review | code matches R* and AC* |

A requirement changed along the way (user's answer, new knowledge) — `requirements.md` is updated, not only the code.
