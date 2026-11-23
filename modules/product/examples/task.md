# Task: export monthly report to CSV (training example of module product)

## Context
Why: accountants copy sales by hand to reconcile them
For whom: accountant
What changes: the report page has «Export CSV» for a chosen month

## Acceptance criteria
- month with sales selected → CSV file, one row per sale, separator «;»
- negative: month without sales → message «no sales for the period», no file

## Scenario
1. Accountant opens the report, picks a month, clicks «Export CSV».

## Scope
In: CSV export of the monthly report
Out: XLSX and scheduled export

## Dependencies
- report API returns sales by month — ready

## Assumptions
- up to 10 000 sales per month

## Risks & unknowns
- encoding expected by the accounting program — unknown
