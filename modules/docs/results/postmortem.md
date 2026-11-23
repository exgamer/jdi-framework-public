# Template: postmortem

Type `explanation`. Rules — slot `docs.guides` (`doc-ops`), «Postmortem». Blameless: actions and systems, not people.

````markdown
# Postmortem: <short title> — <YYYY-MM-DD>

Status: <draft | reviewed>. Author: <team>. Severity: <level>.

## Summary

<What broke, for how long, for whom — 2–3 sentences.>

## Impact

- Duration: <start–end UTC, total>.
- Affected: <users, requests, orders — numbers>.
- Data loss: <none | what>. SLO budget spent: <%>.

## Timeline (UTC)

| Time | Event |
|---|---|
| <HH:MM> | <detection: alert, report> |
| <HH:MM> | <action and its result> |
| <HH:MM> | <resolved> |

## Causes

- Trigger: <what started it>.
- Contributing factors: <process or system gaps>.

## What went well, what went badly, where we were lucky

- <…>

## Action items

| Action | Kind | Owner | Due | Priority | Tracker |
|---|---|---|---|---|---|
| <concrete change> | <prevent | detect | mitigate> | <team> | <YYYY-MM-DD> | <P1> | <link> |
````
