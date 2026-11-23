# Unit economics: <physical point — café, kiosk, shop>, <geography>

| metric | value | unit | source | date |
|---|---|---|---|---|
| average check | <number> | <currency> | S1 | <YYYY-MM> |
| sales per day | <number> | sales | A1 | — |
| working days, per month | <number> | days | A2 | — |
| revenue, per month | <calc> | <currency> | calc | — |
| variable costs, % of revenue | <number> | % | S2 | <YYYY-MM> |
| contribution margin, per month | <calc> | <currency> | calc | — |
| fixed costs, per month | <number> | <currency> | S3, A3 | <YYYY-MM> |
| operating profit, per month | <calc> | <currency> | calc | — |
| break-even, sales per day | <calc> | sales | calc | — |
| capex | <number> | <currency> | S4 | <YYYY-MM> |
| ramp-up, months | <number> | months | A4 | — |
| capex payback, months | <calc> | months | calc | — |

| metric | pessimistic | base | optimistic | unit | source |
|---|---|---|---|---|---|
| sales per day | <number> | <base> | <number> | sales | A1, A5 |
| average check | <number> | <base> | <number> | <currency> | A5 |
| capex payback, months | <calc> | <calc> | <calc> | months | calc |

| driver | change, % | capex payback, months | source |
|---|---|---|---|
| sales per day | -20 | <calc> | calc |
| average check | -10 | <calc> | calc |
| fixed costs, per month | 20 | <calc> | calc |
