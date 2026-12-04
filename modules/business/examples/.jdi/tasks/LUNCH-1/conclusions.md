# Report: lunch delivery to offices, Sampletown

> Training task: the city, companies, sources and figures are fictional. Do not use as facts.

Period: 2026, growth — against 2025 (S2). Geography: Sampletown. Currency: conventional units (c.u.), market tables in m c.u.

How obtained:
- Sources: a statistics yearbook S1, a market review S2, a competitor's report S3, the client's survey S4; data as of 2026-08.
- Tools: program recount of the market, share and unit-economics tables; fact-check against source snapshots; critic.
- Coverage: 6 of 10 sourced table rows checked against snapshots; every computed cell recounted.

Answer: launch only as a 3-month pilot — the economics are at the threshold (F4) and fall below it in the pessimistic scenario.

## Findings

- F1. The market is 90 m c.u., +20 % over the year (market, growth table) — confidence: medium (growth — one source, S2).
- F2. Offices are the main segment, 60 % of the market (market, segment table, S2) — confidence: medium.
- F3. The leader "Lunch-A" holds about 40 % of the 2026 market (competitors, share table) — confidence: medium (calc from competitor revenue in one review).
- F4. LTV/CAC = 3.0 — exactly at the requirements threshold (unit economics) — confidence: low (a model on the assumptions A1, A2: margin and lifetime).

## Alternative explanations

- The 20 % growth may be price growth, not order growth: S2 does not separate them.
- The "Lunch-A" share may be overstated: one estimate for 2026 (S2); its own report (S3) covers only 2025.

## Recommendations

- A 3-month pilot in the office segment (F2) measuring margin and churn: the economics are at the threshold (F4) and rest on assumptions A1, A2.

## Key risks

- Key assumption: margin and lifetime below plan — likelihood: medium (A1, A2 have no delivery data); impact: the pessimistic scenario gives LTV/CAC 1.4 (unit economics, scenarios); mitigation: the 3-month pilot measures margin and churn before scaling.
- Competitors' response: "Lunch-A" cuts its check for offices — likelihood: medium (the leader, 40 % of the market); impact: ARPU −20 % — payback 4.2 months (calc, unit economics, sensitivity); mitigation: fixed-price subscription contracts with business centres in the pilot.

## Next steps

- Measure margin and churn in the pilot; count office lunch orders in two business centres (field check of A3).

## Unverified and inexact

- [assumption] A1 Gross delivery margin is 40 %: as in the client's dining halls, no delivery data; flips F4 if wrong — check: margin in the pilot.
- [assumption] A2 An office client orders for 10 months: from the client's subscription experience, no market data; flips F4 — check: churn in the pilot.
- [assumption] A3 30 000 office workers, 60 % of them order delivered lunches, 9 a month at a check of 25 c.u. (225 c.u. a month — ARPU): from the survey S4 and the yearbook S1; the survey is the client's — flips F4 and the SAM, SOM bottom-up if wrong; check: order count in two business centres.
- [assumption] A4 The client can win 10 % of the office segment in 3 years (3 000 office workers) — the client's target, no market data; check: the pilot's share of the two business centres.
- [assumption] A5 Scenarios: margin 30–45 %, lifetime 6–12 months — the range of the client's other services; check: the pilot.
- [assumption] A6 Individuals: 15 000 customers, 135 c.u. a month each — from the client's café delivery orders, no market data; flips only the TAM bottom-up gap.
- [assumption] A7 Schools: 4 500 pupils with delivered meals, 150 c.u. a month each — estimate, no school data; flips only the TAM bottom-up gap.
- [unverified] Order count by year — no data: S2 gives only money; check: an aggregator's order statistics.

| Conclusion | If | Otherwise | Question to |
|---|---|---|---|
| Scale after the pilot: LTV/CAC 3.0 meets the threshold | [assumption] A1, A2 hold: margin 40 %, an office client stays 10 months | LTV/CAC falls to 1.4, the pessimistic scenario — stop after the pilot | The client's operations: margin and churn measured in the 3-month pilot |

## Sources

- S1 — "Sampletown in figures" yearbook, training statistics office, 2026-06: https://example.org/edu/stat-2026
- S2 — "Food delivery" review, training agency "Review-T", 2026-03: https://example.org/edu/delivery-review
- S3 — Annual report of "Lunch-A" (fictional, interested), 2025-12: https://example.com/edu/lunch-a-2025
- S4 — Survey of 200 office workers, commissioned by the client (interested), 2026-08: https://example.net/edu/survey
