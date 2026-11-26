# Form: decomposition

File `docs/tasks/<key>/decomposition.md` — an epic header, then the tasks. Tasks are cut by value (vertically): each gives a user result, or is `tech`, `research`, `refactor` with a reason. Research and refactor — separate tasks. A header section missing or empty → `epic not ready: <sections>`.

```markdown
# Decomposition: <area>: <function>
Max size: 2d

## Goal
<the problem and why — 1–3 sentences>

## Requirements
Source: <link to the requirements document>
Customer: <who on the business side>

## Scope
In: <what is in>
Out: <what is not>

## Affected parts
- <app, admin panel, service, data store, integration>

## Success criteria
- <a metric or an observable result>

## Dependencies & integrations
- <external systems, other teams, related epics> | none

## Risks
- <risk> | none

## Tasks
| id | task | result | criterion | size | kind | depends on |
|---|---|---|---|---|---|---|
| T1 | <task> | <what the user gets> | <condition → result> | 1d | user | — |
| T2 | <task> | <result> | <criterion> | 2d | tech: <risk removed> | T1 |
| T3 | <question> | <answer> | <criterion> | 1d | research: <why> | — |
```

- `Max size` — optional, default `2d`; size per `README.md#form-size`, dependencies per `README.md#form-deps`.
- `kind` — `user`, or `tech|research|refactor: <reason>`.
- Into the project backlog — at the end of the task (`backlog.py import`, slot `backlog.source` — `backlog_source.py`): the epic and a row per task, «depends on» kept. Into the tracker — slot `tracker.publish`: an epic (the header is its description) and an issue per row, «depends on» → links; a plan first, the write on the user's «yes».
