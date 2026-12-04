# Report: payment conversion for a week (training example of module data)

Period: 2026-10-01 — 2026-10-07
Sample: orders from the script's `records`, excluding test ones (2 of 10 excluded), 8 records
Answer: 5 of 8 orders paid, conversion 62.5 %.
So what: too few orders to act on; repeat on a month of data.
Confidence: low (8 orders, one week)
Reproduce: Python 3.9+, data — the `records` list inside the orders script (appendix «Metrics»; no external source), no randomness

How obtained:
- Sources: the `records` list inside the orders script, data as of 2026-10-07
- Tools: the orders script: filter, counts and reconciliation sums
- Coverage: 8 of 10 records after excluding test ones

## Findings
- 5 of 8 orders paid — by metrics «orders», «paid orders»

## Unverified and inexact
—

## Limitations
- 8 orders — a training sample, no trend conclusion can be drawn; no confidence interval at this size

# Appendix: definitions and data

## Definitions

| metric | formula | unit | grain |
|---|---|---|---|
| records before filter | count of all records | records | order |
| test records excluded | records with the test flag | records | order |
| orders | count of orders in the period, test records excluded | orders | order |
| paid orders | orders with a payment | orders | order |
| payment conversion, % | paid orders / orders × 100 | % | order |
| top channel by paid orders | channel with the most paid orders; a tie — the smallest name by plain string comparison | channel and orders | channel |

## Metrics

| metric | value | script |
|---|---|---|
| records before filter | 10 | `analysis/orders.py` |
| test records excluded | 2 | `analysis/orders.py` |
| orders | 8 | `analysis/orders.py` |
| paid orders | 5 | `analysis/orders.py` |
| payment conversion, % | 62.5 | `analysis/orders.py` |
| top channel by paid orders | card — 3 orders | `analysis/orders.py` |

## Reconciliation

| check | value | expected | script |
|---|---|---|---|
| paid by channel, sum | 5 | 5 | `analysis/orders.py` |
| after filter + excluded = all | 10 | 10 | `analysis/orders.py` |
