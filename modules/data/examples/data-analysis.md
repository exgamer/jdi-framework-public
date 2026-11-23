# Report: payment conversion for a week (training example of module data)

Period: 2026-10-01 — 2026-10-07
Sample: orders from the script's `orders`, excluding test ones, 8 records
Answer: 5 of 8 orders paid, conversion 62.5 %.
So what: too few orders to act on; repeat on a month of data.
Confidence: low (8 orders, one week)

## Definitions

| metric | formula | unit | grain |
|---|---|---|---|
| orders | count of orders in the period | orders | order |
| paid orders | orders with a payment | orders | order |
| payment conversion, % | paid orders / orders × 100 | % | order |
| top channel by paid orders | channel with the most paid orders | channel and orders | channel |

## Metrics

| metric | value | script |
|---|---|---|
| orders | 8 | `analysis/orders.py` |
| paid orders | 5 | `analysis/orders.py` |
| payment conversion, % | 62.5 | `analysis/orders.py` |
| top channel by paid orders | card — 3 orders | `analysis/orders.py` |

## Reconciliation

| check | value | expected | script |
|---|---|---|---|
| paid by channel, sum | 5 | 5 | `analysis/orders.py` |

## Findings
- 5 of 8 orders paid — by metrics «orders», «paid orders»

## Limitations
- 8 orders — a training sample, no trend conclusion can be drawn; no confidence interval at this size
