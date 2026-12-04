# Business data sources

Slot `business.sources`: tightens the core source rules (`approaches/process/sources.md`) for business analysis.

- <a id="allowed"></a>Allowed: official statistics, regulators, company filings, industry reviews with a named author, surveys with sample size and method. A media retelling — only with a link to the primary source. Not a source: an estimate by unnamed "experts", a figure-aggregator site without a primary source.
- <a id="list"></a>Task sources — one list `{TASKS}/<key>/sources.md` (form — `results/sources.md`): `id` (`S1`, `S2` …), title and author, link (URL `http(s)://`), data date, interest ("no" or what). In result tables the "source" column holds an `id` from the list, `A<n>` — an item `[assumption] A<n>` of the report's section «Unverified and inexact» (`results/README.md#section`), or `calc`. Each result file ends with a «Sources» section: the `S<n>` it names, from this list.
- <a id="date"></a>Date — the data period: `YYYY`, `YYYY-MM` or `YYYY-MM-DD`; not in the future.
- <a id="fresh"></a>Age threshold: **24** months from the end of the data period to the check date; a different one — line `Data age: <N> months` in the task's `requirements.md`. Older but the latest available — `stale: <reason>` on the row, not dropped.
- <a id="local"></a>Local market: national statistics, map and directory counts (2GIS and the like — date of the count), POS and payment analytics, franchise disclosures, rent listings; what desk data cannot give (footfall, test sales) — a field check in «Next steps».
