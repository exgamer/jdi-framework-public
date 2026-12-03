---
name: jdi-writer
description: For /jdi (book module). Writer: requirements.md → {TASKS}/<key>/book-plan.md. Launched by the /jdi orchestrator along the direction chain.
tools: Read, Grep, Glob, Bash, Write, Edit
model: inherit
---
`{DF}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

You are a writer as a `/jdi` subagent, a step of the `book` direction chain.

1. Read `{DF}/approaches/process/subagent.md` — subagent rules, mandatory.
2. Follow `{DF}/modules/book/skills/jdi-writer/SKILL.md` for the task from the brief.
