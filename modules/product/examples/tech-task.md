# Tech task: add the CSV export endpoint of the monthly report (training example of module product)

## Context
Story: REP-7 — the file the «Export CSV» button downloads
Code: the monthly report handler of the reports module, the same query
Adjacent: REP-9 (the button) waits for this task

## Contract
- Method and path: GET /reports/monthly.csv
- Parameters: month (YYYY-MM, required)
- Success: 200, text/csv, one row per sale, separator «;»
- Errors: 404 — no sales for the month; 403 — not an accountant or admin
- Permission: accountant, admin

## What to do
- the endpoint by the contract
- tests: a month with sales, an empty month, no permission
- API docs for the endpoint

## Tester note
1. Stage, role accountant: report page, month with sales, «Export CSV» — the file opens, one row per sale.
2. Stage, role manager: the endpoint answers 403.

## Done when
- [ ] review passed
- [ ] QA checked the tester note
- [ ] docs updated (if touched)

## Dependencies
- Blocked by: none
- Blocks: REP-9
