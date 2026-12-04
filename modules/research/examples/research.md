# Research: a message queue for 5K events per second (training example of module research)

Question: which queue the notification service should use; figures and sources are fictional, only to show the form.
Answer: notifications with latency up to 20 ms — queue A.

How obtained:
- Sources: the documentation of both queues, data as of 2026-05-14
- Tools: search on the vendor sites; no load test run
- Coverage: 5 of 6 comparison cells filled from sources

## Criteria

Decision rule: must-haves first, then the largest weighted sum.

| criterion | measure | must-have | weight, notifications |
|---|---|---|---|
| p99 latency, ms | less is better | yes | 3 |
| managed service | yes is better | no | 1 |

## Sources
- [S1] Queue A documentation, section "Limits"; kind: vendor about itself — 2026-05-14
- [S2] Queue B documentation, pricing page; kind: vendor about itself — 2026-04-02

## Comparison

| criterion | queue A | queue B |
|---|---|---|
| version compared | 3.2 [S1, 2026-05] | 1.8 [S2, 2026-04] |
| p99 latency, ms | 12 [S1, 2026-05] | 30 [S2, 2026-04] |
| managed service | yes [S1, 2026-05] | — |

Conditions: both latencies — the vendors' own figures on different hardware; not comparable beyond the order of magnitude.
Not found: a managed service for queue B — not mentioned in the documentation [S2]. Searched: the vendor site, "queue B managed", 2026-05-14.

## Findings
- notifications: queue A — by the row «p99 latency»; holds while the vendors' figures hold, see «Unverified and inexact» — confidence: low (vendor figures, different hardware)

## Unverified and inexact
- [estimate] the latency gap between queue A and queue B — the vendors measured on different hardware, so only the order is known — check: a load test of both at 5K events per second on the same hardware

| Conclusion | If | Otherwise | Question to |
|---|---|---|---|
| notifications: queue A, by p99 latency | [estimate] queue A stays faster than queue B on the same hardware | latency does not decide; queue A only as the managed service | notification service team: a load test of both at 5K events per second |
