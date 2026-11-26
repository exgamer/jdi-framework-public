# Decomposition: Reports: CSV export (training example of module product)
Max size: 2d

## Goal
Accountants copy monthly sales by hand to reconcile them; an export removes the manual step.

## Requirements
Source: requirements spec «CSV export»
Customer: chief accountant

## Scope
In: CSV export of the monthly report
Out: XLSX and scheduled export

## Affected parts
- report page of the admin panel
- reports service

## Success criteria
- accountants reconcile a month without copying sales by hand

## Dependencies & integrations
- the accounting program reads the file

## Risks
- the encoding the accounting program expects is unknown

## Tasks
| id | task | result | criterion | size | kind | depends on |
|---|---|---|---|---|---|---|
| T1 | Encoding of the accounting program | encoding chosen | file opens without broken letters | 4h | research: encoding unknown | — |
| T2 | Export button and file | accountant downloads CSV | month with sales → file | 2d | user | T1 |
| T3 | Empty month message | accountant sees why no file | empty month → message | 1d | user | T2 |
