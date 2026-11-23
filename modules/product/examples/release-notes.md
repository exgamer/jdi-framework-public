# Release notes: 1.4 (training example of module product)

## Changes
| task | status | depends on | user change |
|---|---|---|---|
| T2 | done | T1 (released) | accountant downloads the monthly report as CSV |
| T3 | done | T2 | empty month shows «no sales for the period» |

## Config
- none

## Migrations
- none

## Rollback
- hide the «Export CSV» button by the feature flag
