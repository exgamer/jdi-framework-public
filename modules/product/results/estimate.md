# Form: estimate

File `{TASKS}/<key>/estimate.md`. The team gives the estimate; the model proposes. Team estimate (story points, sizes) ≠ `/jdi` agent cost.

A report kind on the base of slot `report.base`. This Markdown is the source; beside it — the spec `estimate.json` of the same text, the PDF from it by slot `pdf.render` under the same name (`report.base`, «Result»).

```markdown
# Estimate: <epic or task>
Scale: S, M, L, XL
Estimated by: model (proposal)

| task | estimate | unknowns | assumptions | risk |
|---|---|---|---|---|
| <task> | M | <what is unknown or none> | <assumption or none> | <risk or none> |

## Unverified and inexact
- [<mark>] <what> — <why not checked> — check: <how>
```

- `Scale` — optional, default `S, M, L, XL`; the largest value or above it → split the task.
- `Estimated by` — `model (proposal)` or `team`.
- «Unverified and inexact» — after the table: an item — a mark (`[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]`), what, why, how to check; none — «—». Marks — only here (`core/principles.md#checked-only`; `report.base`, «Checked only»).
