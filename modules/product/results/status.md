# Form: status

File `{TASKS}/<key>/status.md`.

A report kind on the base of slot `report.base`. This Markdown is the source; beside it — the spec `status.json` of the same text, the PDF from it by slot `pdf.render` under the same name (`report.base`, «Result»).

```markdown
# Status: <scope>, <date>

## Done
- <result>

## Next
- <task>

## Blockers
- <blocker> — owner: <name>, due: YYYY-MM-DD

## Deviations
- <deviation from plan and why, or none>

## Unverified and inexact
- [<mark>] <what> — <why not checked> — check: <how>
```

- «Unverified and inexact» — after «Deviations»: an item — a mark (`[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]`), what, why, how to check; none — «—». Marks — only here (`core/principles.md#checked-only`; `report.base`, «Checked only»).
