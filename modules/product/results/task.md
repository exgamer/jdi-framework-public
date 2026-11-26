# Form: story

File `docs/tasks/<key>/task.md` — one story (INVEST: independent, valuable, small, testable): system behaviour through the user's eyes, no technical decisions — those go to technical tasks (`tech-task.md`). Missing or empty required section → `task not ready: <sections>`.

```markdown
# Task: <role> can <action>

## Context
As <role>, I want <action>, so that <value>
Why: <problem or goal; why now, how it works today>
What changes: <behaviour after the task>

## Requirements
- <source document or link>: <item numbers, e.g. FR-3, NFR-1>

## Acceptance criteria
- Given <condition>, when <action>, then <result>
- negative: given <error, no access, empty>, when <action>, then <system response>

## Scenario
1. <step>

## Business rules
- <limits, calculations, statuses, notification texts>

## Roles & data
Who may: <who sees and who does what>
Personal or payment data: yes | no
External systems: <systems or none>

## Mockups
Mockup: <link> | none: <reason>
Checked by a designer: yes | no

## Scope
In: <what is done>
Out: <what is not done>

## Dependencies
- <team, service, decision, research task> — ready | not ready

## Assumptions
- <assumption>

## Risks & unknowns
- <risk or unknown>

## Open questions
- <question> — to: <whom>, by: <YYYY-MM-DD>

## Ready for refinement
- [ ] all sections filled
- [ ] requirement refs present
- [ ] criteria testable: given / when / then
- [ ] agreed by the product owner
- [ ] mockup checked by a designer (a user interface)
- [ ] sent to the team in advance

## Estimate
<optional: size from estimate.md>
```

- The role — an actor from the requirements, not a generic «user».
- «Requirements» — numbers of the source document, not copied text; no numbered source — `- none: <reason>`.
- A criterion — «given … when … then …» or «condition → result».
- A dependency line ends with its status: `— ready` or `— not ready`.
- Research or a spike — a separate task, here in «Dependencies» (`— not ready`), not in Scope «In».
- One story: a second `US-<n>` or an estimate above `Max size: <n>d` (line before the sections, default 2d) — split via `decomposition.md`.
- A threshold not from the task's requirements, answers or spec — `(proposed)` on its line (`prd.md` form).
- «Ready for refinement» — people tick the items; the writer leaves the unchecked ones.
- The file is the handoff: to a person as is, to `/jdi` as the task text (development checks it by `task.ready`). Into the tracker — slot `tracker.publish`, a plan first, the write on the user's «yes».
