# Estimate: CSV export (training example of module product)
Scale: S, M, L, XL
Estimated by: model (proposal)

How obtained:
- Sources: the export requirements and the report screen code; data as of 2026-11-04
- Tools: code search, no scripts
- Coverage: 2 of 2 tasks of the CSV export

| task | estimate | unknowns | assumptions | risk |
|---|---|---|---|---|
| Export button and file | M | encoding | up to 10 000 rows | none |
| Empty month message | S | none | none | none |

## Unverified and inexact
- [estimate] sizes M and S — a proposal of the model, not of the team — check: the team estimates at planning
- [assumption] up to 10 000 rows — not taken from the data — check: count the rows of the largest month in the accounting export

| Conclusion | If | Otherwise | Question to |
|---|---|---|---|
| Export button and file stays M, no split | [assumption] the largest month has up to 10 000 rows | file built in parts, the task becomes L and is split | accountant: rows in the largest month of the export |
