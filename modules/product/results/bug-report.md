# Form: bug report

File `docs/tasks/<key>/bug-report.md` — a defect for the tracker, from production or from testing. Missing or empty required section → `bug report not ready: <sections>`. Fixing a bug in code — `/jdi-fix`, not this form.

```markdown
# Bug: <what is wrong> when <condition>
Severity: Blocker | Critical | Major | Minor | Trivial

## Description
<what is wrong — one sentence>

## Environment
Env: <prod / stage / test>
Platform: <platform or app>
Version: <app version, device, browser>
Role: <user role>

## Steps
1. <step>

## Actual
<what happens>

## Expected
<what should happen; an acceptance criterion or requirement number if any>

## Frequency
always | sometimes | once

## Source
<QA | error tracker | user channel | business | team> — <link or none>

## Attachments
- <screenshot, video, logs, request or transaction id>
```

<a id="severity"></a>Severity — the impact on the user:

| Severity | When |
|---|---|
| Blocker | a key scenario is broken for all users, no workaround |
| Critical | loss of money or data, a data leak, or a scenario broken for part of the users |
| Major | works wrong, a workaround exists |
| Minor | an inconvenience, the scenario completes |
| Trivial | typos, spacing, colors |

- Priority — the order of fixing, set by a person; the form does not set it.
- Attachments — no personal or payment data in clear: mask it.
