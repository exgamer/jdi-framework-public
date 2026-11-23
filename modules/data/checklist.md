# Checklist of the "data analysis" direction

Marks as in the core checklist: **E** — [ERROR], **W** — [WARNING], **I** — [INFO]. "By program" — `verify.py`.

- <a id="reproduce"></a>**E** Every number in the metrics and reconciliation tables is printed by its script; a rerun gives the same number (by program) — `data-not-reproduced`
- <a id="scope"></a>**E** Period (dates from — to) and sample (what is included, filters, record count) are named; an incomplete period (current month, data lag) — marked "partial" (by program) and not compared with full ones as equal — `data-no-scope`
- <a id="definitions"></a>**E** Every metric is defined: formula (numerator / denominator, filters), unit, grain (by program: defined) — `data-no-scope`
- <a id="reconcile"></a>**E** Reconciliation: parts sum to the total, row counts after each filter — a check with its expected value (by program) — `data-not-reproduced`
- <a id="readonly"></a>**E** Scripts only read data: no writes, deletes, schema changes — `data-write-in-analysis`
- <a id="answer"></a>**E** The answer first: «Answer:», «So what:», «Confidence:» with the reason (by program) — `data-unsupported-conclusion`
- <a id="conclusion"></a>**E** A finding rests on the table metrics; every number in the answer and findings is a table value (by program) — `data-unsupported-conclusion`
- <a id="denominator"></a>**W** A share or conversion names its denominator; a comparison uses one sample and one definition — `data-bad-comparison`
- <a id="units"></a>**W** Numbers have units, one rounding per report; a skewed distribution — the median next to the mean — `data-bad-comparison`
- <a id="uncertainty"></a>**W** A difference between groups or periods comes with its interval or standard error, or "within noise" — `data-overclaim`
- <a id="small-sample"></a>**W** Few observations or a difference within noise — stated in the limitations — `data-overclaim`
- <a id="causation"></a>**W** Correlation is not presented as cause without a check (experiment, control of factors) — `data-overclaim`
- <a id="missing"></a>**W** Gaps, duplicates and outliers — how many and what was done with them — `data-dirty-data`
- <a id="heavy-query"></a>**W** A query over large data — filters, aggregates and joins in the source (SQL, the API's filter), only the needed columns, a limit or a sample while exploring (core `#live-data` — for personal data); a heavy query on a live source — its cost first (`EXPLAIN`, a run on a sample) — `data-heavy-query`
- <a id="pii"></a>**E** The report and script output have no personal data: e-mails, phones (by program); names — only when the user asked to compare named people and the requirements record who and why, otherwise top-N — by pseudonymous ID — `data-pii-leak`
- <a id="team-reports"></a>**W** A team delivery report (velocity, sprint scope, flow, quality, people comparison) — by the definitions and rules of `agile-reports.md`; a people comparison — attribution, exposure, like with like, against the group — `data-bad-comparison`
- <a id="segments"></a>**W** An overall trend is checked by the main segments (a reversal — Simpson's paradox); a sample of survivors only (active users, closed deals) — stated — `data-overclaim`
- <a id="periods"></a>**W** Periods compared like for like: length, weekdays, season, data lag (year over year, not a holiday week against a normal one) — `data-bad-comparison`
- <a id="charts"></a>**W** A chart does not mislead: bars from zero, one scale for compared series, unit and period in the title — `data-bad-comparison`
