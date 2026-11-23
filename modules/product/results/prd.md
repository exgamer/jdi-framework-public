# Form: PRD

File `docs/tasks/<key>/prd.md`. `verify.py` parses the sections and lines below: do not rename sections and labels.

```markdown
# PRD: <product or feature>

## Problem
<who has the problem, what it is, how often>
Evidence: <data, tickets, interviews — with a source>
Why now: <what changed, the cost of waiting>

## Goals
- G1: <goal> — metric: <what to measure>; baseline: <current value | unknown: how to measure>; target: <threshold>; window: <when and over what period>

## Guardrails
- <metric that must not get worse> — threshold: <limit>

## Out of scope
- <what this task does not do>

## Stories

### US-1: <who> wants <what> to <why>
Goal: G1
Priority: Must
Acceptance criteria:
- <condition> → <expected result>
- <negative case> → <system response>

## Analytics
- <event> — when: <trigger>; properties: <…>; measures: G1

## UX
Design: <link | none: reason>
- <screen or step>: empty, loading, error, success — <what the user sees>

## Non-functional
- <performance, availability, security, accessibility — with a measure>

## Assumptions & risks
- <assumption or risk — how to check>

## Open questions
- <question> — owner: <name>
```

- Priority — one of: Must, Should, Could, Won't.
- `Goal:` — one or more goals, comma-separated, each from the «Goals» section.
- A list section may hold `- none` (`README.md#form-none`).
- A threshold (`≤ ≥ < >` number) not from the task's requirements, answers or spec — `(proposed)` on its line and a question in «Open questions».
