# Task: export monthly report to CSV (training example of module product)

## Context
As an accountant, I want to export the monthly sales report to CSV, so that I reconcile sales without copying them by hand
Why: accountants copy sales by hand to reconcile them
What changes: the report page has «Export CSV» for a chosen month

## Requirements
- requirements spec «CSV export»: FR-1, FR-2, NFR-1

## Acceptance criteria
- Given a month with sales, when the accountant clicks «Export CSV», then a CSV file comes with one row per sale, separator «;»
- negative: given a month without sales, when the accountant clicks «Export CSV», then the message «no sales for the period» shows and no file comes

## Scenario
1. Accountant opens the report, picks a month, clicks «Export CSV».

## Business rules
- one row per sale; columns as on the report page

## Roles & data
Who may: accountant and admin export; others do not see the button
Personal or payment data: no
External systems: none

## Mockups
Mockup: none: the button reuses the report page toolbar
Checked by a designer: no

## Scope
In: CSV export of the monthly report
Out: XLSX and scheduled export

## Dependencies
- report API returns sales by month — ready

## Assumptions
- up to 10 000 sales per month

## Risks & unknowns
- encoding expected by the accounting program — unknown

## Open questions
- which encoding the accounting program expects — to: chief accountant, by: 2026-12-01

## Ready for refinement
- [x] all sections filled
- [x] requirement refs present
- [x] criteria testable: given / when / then
- [ ] agreed by the product owner
- [ ] mockup checked by a designer (a user interface)
- [ ] sent to the team in advance
