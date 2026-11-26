# Form: technical task

File `docs/tasks/<key>/tech-task.md` — work of one performer that fits one sprint: a part of a story (`task.md`) or a standalone technical task. Missing or empty required section → `task not ready: <sections>`.

```markdown
# Tech task: <verb> <what>

## Context
Story: <story key> — <which part of it this task closes> | none: <why the task is needed>
Code: <where in the code, a sample to follow>
Adjacent: <adjacent tasks and whether they wait for this one> | none

## Contract
- Method and path: <METHOD /path>
- Parameters: <name, type, required>
- Success: <status and body>
- Errors: <status — when>
- Permission: <who may call>

## What to do
- <step>
- <migrations, permissions, API docs, tests — when needed>

## Tester note
1. <where and under which role to check> — <what should result>

## Done when
- [ ] review passed
- [ ] QA checked the tester note
- [ ] docs updated (if touched)

## Dependencies
- Blocked by: <task key> | none
- Blocks: <task key> | none
```

- «Contract» — only when the task joins another one (front ↔ back, mobile ↔ back); otherwise omit the section. A contract change edits both tasks.
- «Code» in Context — by slot `task.context` of the project's development chain table (`slots.py` prints a table per chain); no table fills it — the line from the requirements or `none`.
- No business decisions here: they belong to the story; a missing one — a question to the story's author.
- Into the tracker — slot `tracker.publish`, a plan first, the write on the user's «yes».
