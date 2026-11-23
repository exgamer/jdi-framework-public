# Form: task for development

File `docs/tasks/<key>/task.md` — one story (INVEST: independent, valuable, small, testable). Missing or empty required section → `task not ready: <sections>`.

```markdown
# Task: <title>

## Context
Why: <problem or goal>
For whom: <role>
What changes: <behaviour after the task>

## Acceptance criteria
- <condition> → <result>
- negative: <error, no access, empty> → <system response>

## Scenario
1. <step>

## Scope
In: <what is done>
Out: <what is not done>

## Dependencies
- <team, service, decision, research task> — ready | not ready

## Assumptions
- <assumption>

## Risks & unknowns
- <risk or unknown>

## Tech notes
- <optional>

## Estimate
<optional: size from estimate.md>
```

- A dependency line ends with its status: `— ready` or `— not ready`.
- Research or a spike — a separate task, here in «Dependencies» (`— not ready`), not in Scope «In».
- One story: a second `US-<n>` or an estimate above `Max size: <n>d` (line before the sections, default 2d) — split via `decomposition.md`.
- A threshold not from the task's requirements, answers or spec — `(proposed)` on its line (`prd.md` form).
