# Lunch delivery market, Sampletown, 2026

> Training data: figures are fictional.

How obtained:
- Sources: a statistics yearbook S1 and a market review S2; data as of 2026-06.
- Tools: program recount of shares, growth, TAM/SAM/SOM by both methods.
- Coverage: 3 of 6 sourced rows checked against snapshots; the bottom-up rows rest on assumptions.

| segment | volume, m c.u. | share, % | source | date |
|---|---|---|---|---|
| offices | 54 | 60.0 | S2 | 2026-03 |
| individuals | 27 | 30.0 | S2 | 2026-03 |
| schools | 9 | 10.0 | S1 | 2026-06 |
| total | 90 | 100.0 | calc | — |

| metric | 2025, m c.u. | 2026, m c.u. | growth, % | source | date |
|---|---|---|---|---|---|
| market total | 75 | 90 | 20.0 | S2 | 2026-03 |

| level | method | volume, m c.u. | gap, % | source | date |
|---|---|---|---|---|---|
| TAM | top-down | 90 | — | S2 | 2026-03 |
| TAM | bottom-up | 81 | -10.0 | calc, A3, A6, A7 | — |
| SAM | top-down | 54 | — | S2 | 2026-03 |
| SAM | bottom-up | 48.6 | -10.0 | calc, A3 | — |
| SOM | top-down | 5.4 | — | calc, A4 | — |
| SOM | bottom-up | 4.86 | -10.0 | calc, A3, A4 | — |

Top-down: TAM — the whole market (S2), SAM — the office segment (S2), SOM — 10 % of SAM in 3 years (A4).

Bottom-up — each level from its own segment of buyers:

- SAM (offices): 30 000 office workers × 60 % ordering × 225 c.u. a month × 12 months = 48.6 m c.u. (A3).
- TAM (all lunch buyers): offices 48.6 + individuals 24.3 + schools 8.1 = 81 m c.u. (calc, A3, A6, A7); individuals — 15 000 customers × 135 c.u. a month × 12 months (A6), schools — 4 500 pupils × 150 c.u. a month × 12 months (A7).
- SOM (reachable offices): 3 000 office workers reachable by the client × 60 % × 225 c.u. a month × 12 months = 4.86 m c.u. (A3, A4).

## Unverified and inexact

- [unverified] The 20 % growth — order count or price: S2 does not separate them; check: an aggregator's order statistics for 2025–2026.

| Conclusion | If | Otherwise | Question to |
|---|---|---|---|
| Demand grows: more office lunches ordered each year | [unverified] the 20 % growth is order growth, not price growth | Order count is flat; a new entrant takes share from the leaders | An aggregator: order counts for 2025 and 2026 |

Assumptions A3, A4, A6, A7 of the bottom-up rows — items of the report's section «Unverified and inexact».

## Sources

- S1 — "Sampletown in figures" yearbook, training statistics office, 2026-06: https://example.org/edu/stat-2026
- S2 — "Food delivery" review, training agency "Review-T", 2026-03: https://example.org/edu/delivery-review
