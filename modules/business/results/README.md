# Business analysis result forms

Slot `business.results`. Result — files in `{TASKS}/<key>/` (not `result.md`: `/jdi` writes it at the end); which — from the requirements; source list and report — always. Templates alongside.

| Task file | Template | Contents |
|---|---|---|
| `sources.md` | `results/sources.md` | task source list (slot `business.sources`, `#list`) |
| `market.md` | `results/market.md` | market size by segment, growth, TAM/SAM/SOM top-down and bottom-up |
| `competitors.md` | `results/competitors.md` | competitors: positioning, revenue, shares of the market |
| `unit-economics.md` | `results/unit-economics.md` (subscription) or `results/unit-economics-point.md` (café, kiosk, shop) | unit economics, scenarios, sensitivity |
| `conclusions.md` | `results/conclusions.md` | scope, answer, findings with confidence, alternatives, recommendations, key risks, next steps, the section «Unverified and inexact» with the assumptions, sources |

<a id="section"></a>Each of `market.md`, `competitors.md`, `unit-economics.md`, `conclusions.md` is a report kind on the base of slot `report.base` («Checked only»): the section «Unverified and inexact» — marks only in it, each item opens with a mark, nothing — «—». Assumptions — one list, in the report's section: `[assumption] A<n> …` — what it rests on, which finding flips, how to check; an `A<n>` in a table or text of any file is such an item. A finding or the answer that rests on such an item — a row `Conclusion | If | Otherwise | Question to` in that section (`report.base`, «Checked only»). The card (under the title) holds the block «How obtained»: Sources, Tools, Coverage (`report.base`, «The main part»). The file names no task files and ends with a «Sources» section — the `S<n>` it uses, from the task list (`report.base`, «Self-contained»). This Markdown is the source; beside each — the spec `<name>.json` built by slot `pdf.render` from this Markdown, the PDF from it under the same name (`report.base`, «Result»).

## Columns `verify.py` computes by

Data table — a table with a "source" column in `market.md`, `competitors.md`, `unit-economics.md`. A row older than the data age — `stale: <reason>` in its date or source cell (otherwise a `warning:` line). A column is recognized by its header start, case-insensitive.

- <a id="source"></a>"source" — `S<n>` from the list, `A<n>` — an item `[assumption] A<n>` of the report's section «Unverified and inexact», or `calc` (several — comma-separated); "date" — mandatory for a row with `S<n>`, for others — "—" or a period.
- <a id="share"></a>Shares: column "share, %"; the value is the second column; the last row is "total" = sum of rows; share = value / total × 100. Competitor shares: all rows `calc` (the numbers with `S<n>` — in the positioning table), an "others" row = total − listed, the total — a market total of `market.md` in the same unit (header after the comma); competitors.md also has a positioning table with a "format" column.
- <a id="sizing"></a>Market sizing in `market.md`: columns "level" (TAM, SAM, SOM), "method" (top-down, bottom-up), "volume, <unit>", "gap, %" = (bottom-up / top-down − 1) × 100 on a bottom-up row; each level by both methods; TAM ≥ SAM ≥ SOM per method; the formulas — under the table.
- <a id="growth"></a>Growth: column "growth, %" = (the column before it / the column two before it − 1) × 100.
- <a id="unit"></a>Unit economics: columns "metric", "value", "unit"; rows by name prefix: `revenue`, `cogs`, `margin, %` = (revenue − cogs) / revenue × 100, `ARPU` (per month), `lifetime, months`, `LTV` = ARPU × margin / 100 × lifetime, `CAC`, `LTV/CAC`, `payback, months` = CAC / (ARPU × margin / 100). Whatever has inputs is computed.
- <a id="point"></a>Physical point: `average check`, `sales per day`, `working days`, `revenue` = check × sales × days, `variable costs, %`, `contribution margin` = revenue × (1 − variable / 100), `fixed costs` (rent, payroll incl. the owner, utilities), `operating profit` = contribution − fixed, `break-even, sales per day` = fixed / (check × (1 − variable / 100)) / days, `capex`, `ramp-up, months` (no profit until then), `capex payback, months` = ramp-up + capex / operating profit; all of these rows are required once `average check` is there.
- <a id="scenarios"></a>Scenarios: a table "metric | pessimistic | base | optimistic | unit | source"; input rows (`A<n>`) override the base table, `calc` rows are recomputed per column; base = the base table. Sensitivity: "driver | change, % | <result> | source" — the base input changed by the % → payback (a point — capex payback); never pays back — "—". Both tables are required in `unit-economics.md`.
- <a id="units"></a>Unit: for a numeric column — in the header after a comma ("volume, m ₽"); in a table with a "unit" column — in it.
- Precision — by the number of decimals in the cell: "3.3" matches 3.33.
- <a id="report"></a>Report: lines "Period:", "Geography:", "Currency:", "Answer:" (not empty); section "Findings" (each item has "confidence: high | medium | low"); in every file — the section «Unverified and inexact» ([`#section`](#section)), the old section "Assumptions" is a finding.
- <a id="confidence"></a>Confidence: high — two independent primary sources agree; medium — one primary or agreeing secondary ones; low — an assumption, an interested source or a single estimate.
