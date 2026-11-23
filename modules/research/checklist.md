# Checklist of the "research and comparison" direction

Marks as in the core checklist: **E** — [ERROR], **W** — [WARNING], **I** — [INFO]. "By program" — `verify.py`.

- <a id="source"></a>**E** Every fact cell has a source from the list and a date (by program) — `research-no-source`
- <a id="date"></a>**E** A source date is the data date (release, publication), not the check date; not in the future (by program; equal to the snapshot's `accessed:` — a warning) — `research-no-source`
- <a id="fresh"></a>**W** Data is not older than the task's data age (`Data age:` in requirements; default 12 months) or marked `stale: <reason>` (by program, a warning line) — `research-stale`
- <a id="criteria-rule"></a>**W** Criteria with a measure, must-haves and weights per scenario, and a decision rule — before the comparison; every criterion is a comparison row (by program) — `research-uneven-criteria`
- <a id="conclusion"></a>**E** A finding follows from the table and the decision rule: a recommendation per scenario with the reason; no finding without support in rows — `research-unsupported-conclusion`
- <a id="numbers"></a>**E** Numbers in findings match the table — `research-unsupported-conclusion`
- <a id="confidence"></a>**E** A finding has a confidence (high, medium, low) with the reason (by program); a single run, a secondary or vendor benchmark — no higher than low — `research-unsupported-conclusion`
- <a id="benchmark"></a>**E** Measurements are compared only under the same conditions: hardware, model, quantization, backend, context length, metric (e.g. prompt vs generation tok/s, TTFT), version — in the «Conditions» line; different — "not comparable" — `research-benchmark-unequal`
- <a id="primary"></a>**W** The source is primary (official docs, release notes > maintainer issues > independent benchmark with method > blog); a secondary one is marked with where the primary is — `research-secondary-source`
- <a id="criteria"></a>**W** Criteria come from the requirements, each has a measure; the same for all options — `research-uneven-criteria`
- <a id="version"></a>**W** Options are compared on a named version, plan, configuration — row «version compared» with release dates (by program) — `research-uneven-criteria`
- <a id="gaps"></a>**W** What was not found is named under the table with where and how it was searched, not filled with a guess — `research-hidden-gap`
- <a id="bias"></a>**W** A source's conflict of interest (a vendor about itself) is marked in the source line — `research-biased-source`
- <a id="license"></a>**W** Licensing — code licence, app terms and model licence (commercial use) separately — `research-uneven-criteria`
- <a id="conditions"></a>**I** Conditions under which the finding changes are named — `research-conditions`
- <a id="search-log"></a>**W** The search is reproducible: where, which queries, the date — under the sources, so a gap is a fact, not a guess — `research-hidden-gap`
- <a id="runs"></a>**E** An own measurement — at least 3 runs, the median and spread, warm-up excluded — `research-benchmark-unequal`
