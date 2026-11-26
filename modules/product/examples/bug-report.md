# Bug: CSV export is empty when the month has refunds (training example of module product)
Severity: Major

## Description
The monthly CSV export comes without rows when the month has at least one refund.

## Environment
Env: stage
Platform: admin panel
Version: 2.14.0, Chrome 131
Role: accountant

## Steps
1. Open the report, pick a month with sales and a refund.
2. Click «Export CSV».

## Actual
The file has only the header row.

## Expected
One row per sale, refunds included (acceptance criterion 1 of the story, requirement FR-2).

## Frequency
always

## Source
QA — none

## Attachments
- screen recording; request id 7f3c (no personal data)
