# Form: prioritization

File `{TASKS}/<key>/prioritization.md`. Priority — MoSCoW (`checklist.md#priority`).

A report kind on the base of slot `report.base`. This Markdown is the source; beside it — the spec `prioritization.json` of the same text, the PDF from it by slot `pdf.render` under the same name (`report.base`, «Result»).

```markdown
# Prioritization: <scope>
Capacity: 10d

| task | priority | size | kind | why |
|---|---|---|---|---|
| <task> | Must | 3d | user | <value> |
| <task> | Should | 2d | tech | <risk removed> |

## Unverified and inexact
- [<mark>] <what> — <why not checked> — check: <how>
```

- `Capacity` — optional; when set, sum of Must sizes ≤ capacity. Size per `README.md#form-size`.
- `kind` `tech` — `why` names the risk removed.
- «Unverified and inexact» — after the table: an item — a mark (`[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]`), what, why, how to check; none — «—». Marks — only here (`core/principles.md#checked-only`; `report.base`, «Checked only»).
