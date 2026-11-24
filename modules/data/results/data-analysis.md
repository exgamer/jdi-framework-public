# Form: analysis report

Report — `docs/tasks/<key>/data-analysis.md`, scripts — `docs/tasks/<key>/analysis/` (`.py` or `.sh`; SQL — inside a wrapper). A script runs from its own directory and prints lines `<metric>: <value>`; `verify.py` matches them against the tables.

A report kind — analysis that answers a question, on the base of slot `report.base` (layers, numbers, language, limits): the header lines below are its main part, the findings — no urgency levels. The source — this Markdown, checked by `verify.py`; a PDF for people (the user asks, or the task names readers outside the team) — a spec of the same text built by slot `pdf.render`, its numbers — from the tables, not retyped.

```markdown
# Report: <analysis question>

Period: <YYYY-MM-DD> — <YYYY-MM-DD>[, partial: <why — the current month, data lag>]
Sample: <what is included, filters, record count>
Answer: <the answer to the question, with the key numbers>
So what: <what to do or decide because of it>
Confidence: <high | medium | low> (<why: sample size, noise, data quality>)
Reproduce: <tool versions, data snapshot or hash, seed>

## Definitions

| metric | formula | unit | grain |
|---|---|---|---|
| <name> | <numerator / denominator, filters> | <unit> | <one row = order, user, day> |

## Metrics

| metric | value | script |
|---|---|---|
| <name, as the script prints it> | <number[, unit or ID]> | `analysis/<script>.py` |

## Reconciliation

| check | value | expected | script |
|---|---|---|---|
| <parts sum to the total; rows after each filter> | <number> | <number> | `analysis/<script>.py` |

## Findings
- <finding> — by metrics <names>; a difference between groups or periods — with its interval or error

## Limitations
- <gaps, duplicates, outliers, small sample, what was not checked>
```

- A table number may be rounded: matching is to the last digit of the number in the report; a value cell may carry a unit or a pseudonymous ID — the number is its last one.
- Every number in «Answer:», «So what:» and «Findings» is a value of the tables.
