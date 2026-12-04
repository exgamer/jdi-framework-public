# Form: prioritization

File `{TASKS}/<key>/prioritization.md`. Priority — MoSCoW (`checklist.md#priority`).

A report kind on the base of slot `report.base`. This Markdown is the source; the spec `prioritization.json` is built from it by slot `pdf.render` (`from-md`), never by hand; the PDF — from that spec under the same name (`report.base`, «Result»).

```markdown
# Prioritization: <scope>
Capacity: 10d

How obtained:
- Sources: <requirements, backlog, people asked; data as of YYYY-MM-DD>
- Tools: <scripts, tracker filter, or none>
- Coverage: <N of M backlog items ranked> | not measured — <reason>

| task | priority | size | kind | why |
|---|---|---|---|---|
| <task> | Must | 3d | user | <value> |
| <task> | Should | 2d | tech | <risk removed> |

## Unverified and inexact
- [<mark>] <what> — <why not checked> — check: <how>

| Conclusion | If | Otherwise | Question to |
|---|---|---|---|
| <Must fits capacity> | [<mark>] <unchecked fact> | <what moves out if not> | <who confirms what> |
```

- `Capacity` — optional; when set, sum of Must sizes ≤ capacity. Size per `README.md#form-size`.
- `kind` `tech` — `why` names the risk removed.
- «How obtained» — after `Capacity`, before the table: 3 lines of ≤20 words, each filled; «Coverage» without a count — `not measured — <reason>` (`report.base#how`).
- «Unverified and inexact» — after the table: an item — a mark (`[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]`), what, why, how to check; none — «—». Marks — only here (`core/principles.md#checked-only`; `report.base`, «Checked only»). A priority or the capacity fit that rests on an unchecked item — a row of the table `Conclusion | If | Otherwise | Question to`, every cell filled; none — no table (`report.base#conditional`).
