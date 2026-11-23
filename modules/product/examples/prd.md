# PRD: report export to CSV (training example of module product)

## Problem
Accountants copy monthly sales by hand into their program to reconcile them.
Evidence: 14 support requests «how to get sales into a file» in September (support tracker, training data)
Why now: the quarterly close is in December; manual copying takes a day per month

## Goals
- G1: the accountant reconciles sales without manual copying — metric: share of exports without a support request; baseline: unknown: no export yet, count requests for one month after launch; target: ≥ 95 %; window: the first full month after launch

## Guardrails
- report page load time — threshold: not worse than before the release

## Out of scope
- XLSX and scheduled export

## Stories

### US-1: an accountant wants to export the monthly report to CSV to reconcile sales in their own program
Goal: G1
Priority: Must
Acceptance criteria:
- month with sales selected → CSV file, one row per sale, separator «;»
- month without sales → message «no sales for the period», no file

### US-2: a manager wants to choose export columns to avoid deleting extra ones
Goal: G1
Priority: Could
Acceptance criteria:
- columns «discount» and «channel» unchecked → they are not in the file, the order of the rest is unchanged

## Analytics
- report_export_clicked — when: «Export CSV» clicked; properties: month, rows; measures: G1

## UX
Design: none: one button on the existing report page
- report page: no sales — message, export in progress — spinner, error — «export failed, try again», done — file download

## Non-functional
- export of 10 000 rows (proposed) — the same request time as the report page

## Assumptions & risks
- up to 10 000 sales per month — check on the largest client

## Open questions
- encoding expected by the accounting program — owner: Aigerim
