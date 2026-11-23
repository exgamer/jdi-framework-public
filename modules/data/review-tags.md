# Tag catalog of the "data analysis" direction

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `data-not-reproduced` | [ERROR] | A table number not printed by its script, or a reconciliation check off its expected value | `checklist.md`, «reproduce», «reconcile» |
| `data-no-scope` | [ERROR] | Period, sample or a metric definition not named; a partial period not marked | `checklist.md`, «scope», «definitions» |
| `data-write-in-analysis` | [ERROR] | Scripts only read data: no writes, deletes, schema changes | `checklist.md`, «readonly» |
| `data-unsupported-conclusion` | [ERROR] | No answer, action or confidence first, or a finding or its number not from the tables | `checklist.md`, «answer», «conclusion» |
| `data-bad-comparison` | [WARNING] | Numbers not comparable: denominator, sample, definition or units | `checklist.md`, «denominator», «units» |
| `data-overclaim` | [WARNING] | A finding stronger than the data: no interval, small sample, noise, correlation presented as cause | `checklist.md`, «uncertainty», «small-sample», «causation» |
| `data-dirty-data` | [WARNING] | Gaps, duplicates and outliers — how many and what was done with them | `checklist.md`, «missing» |
| `data-heavy-query` | [WARNING] | A query over large data loads the set to filter or aggregate in the script, pulls unneeded columns, explores without a limit, or runs a heavy query on a live source without checking its cost | `checklist.md`, «heavy-query» |
| `data-pii-leak` | [ERROR] | E-mails or phones in the report or script output; names without the user's request recorded in the requirements | `checklist.md`, «pii» |
