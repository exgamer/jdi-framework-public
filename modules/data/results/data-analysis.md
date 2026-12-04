# Form: analysis report

Report — `{TASKS}/<key>/data-analysis.md`, scripts — `{TASKS}/<key>/analysis/` (`.py` or `.sh`; SQL — inside a wrapper). A script runs from its own directory and prints lines `<metric>: <value>`; `verify.py` matches them against the tables.

A report kind — analysis that answers a question, on the base of slot `report.base` (layers, numbers, language, limits): the header lines below are its main part, the findings — no urgency levels; definitions, metrics and reconciliation — the appendices, where script paths may stand (`report.base`, «Self-contained»). The source — this Markdown, checked by `verify.py`; the spec `data-analysis.json` — built by slot `pdf.render` from this Markdown, never retyped; the PDF from it under the same name (`report.base`, «Result»).

```markdown
# Report: <analysis question>

Period: <YYYY-MM-DD> — <YYYY-MM-DD>[, partial: <why — the current month, data lag>]
Sample: <what is included, filters, record count>
Answer: <the answer to the question, with the key numbers>
So what: <what to do or decide because of it>
Confidence: <high | medium | low> (<why: sample size, noise, data quality>)
Reproduce: <tool versions, data snapshot or hash, seed>

How obtained:
- Sources: <the data read — system, table or export; data as of YYYY-MM-DD>
- Tools: <the analysis scripts, by name, and what they compute>
- Coverage: <N of M records after the filters> | not measured — <reason>

## Findings
- <finding> — by metrics <names>; a difference between groups or periods — with its interval or error

## Unverified and inexact
- [<mark>] <what> — <why not checked> — check: <how>

## Limitations
- <gaps, duplicates, outliers, small sample, what was not checked>

# Appendix: definitions and data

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
```

- «Unverified and inexact» — before «Limitations»: an item — a mark (`[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]`), what, why, how to check; none — «—». Marks — only here; a finding that rests on such an item goes here as a row of the table `Conclusion | If | Otherwise | Question to`, every cell filled; a line of «Findings» on it names the condition and links here (`core/principles.md#checked-only`; `report.base`, «Checked only», «conditional»).
- «How obtained» — under the card, 3 lines of ≤20 words; a script by its name, its path — in the appendix (`report.base`, «How obtained», «Self-contained»).
- «# Appendix: …» — the heading starts with «Appendix», one level above its sections: `verify.py` reads the `##` sections under it; a script path or a task label before it is an internal reference (`report.base`, «Self-contained»).

- A table number may be rounded: matching is to the last digit of the number in the report; a value cell may carry a unit or a pseudonymous ID — the number is its last one.
- Every number in «Answer:», «So what:» and «Findings» is a value of the tables.
