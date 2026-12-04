# Form: estimate

File `{TASKS}/<key>/estimate.md`. The team gives the estimate; the model proposes. Team estimate (story points, sizes) ≠ `/jdi` agent cost.

A report kind on the base of slot `report.base`. This Markdown is the source; the spec `estimate.json` is built from it by slot `pdf.render` (`from-md`), never by hand; the PDF — from that spec under the same name (`report.base`, «Result»).

```markdown
# Estimate: <epic or task>
Scale: S, M, L, XL
Estimated by: model (proposal)

How obtained:
- Sources: <requirements, design, code read; data as of YYYY-MM-DD>
- Tools: <scripts, searches, or none>
- Coverage: <N of M tasks estimated> | not measured — <reason>

| task | estimate | unknowns | assumptions | risk |
|---|---|---|---|---|
| <task> | M | <what is unknown or none> | <assumption or none> | <risk or none> |

## Unverified and inexact
- [<mark>] <what> — <why not checked> — check: <how>

| Conclusion | If | Otherwise | Question to |
|---|---|---|---|
| <estimate holds, no split> | [<mark>] <unchecked fact> | <estimate if not> | <who confirms what> |
```

- `Scale` — optional, default `S, M, L, XL`; the largest value or above it → split the task.
- `Estimated by` — `model (proposal)` or `team`.
- «How obtained» — after `Scale` and `Estimated by`, before the table: 3 lines of ≤20 words, each filled; «Coverage» without a count — `not measured — <reason>` (`report.base#how`).
- «Unverified and inexact» — after the table: an item — a mark (`[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]`), what, why, how to check; none — «—». Marks — only here (`core/principles.md#checked-only`; `report.base`, «Checked only»). An estimate that rests on an unchecked assumption — a row of the table `Conclusion | If | Otherwise | Question to`, every cell filled; none — no table (`report.base#conditional`).
