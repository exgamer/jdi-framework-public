# Report: January sprint velocity and flow per developer (training example of module jira-reports)

Period: 2026-01-01 — 2026-01-31
Sample: board «CarcityDev» snapshot, issues without subtasks done in the period, 3 issues; developers Alice and Bob named at the user's request (requirements)
Answer: the January sprint completed 4 of 8 committed SP, say/do 37.5 %; Alice closed 2 issues, Bob 1, cycle time median 96 h, `p85` 120 h (n = 3; История 96 h, n = 1; Баг median 72 h, `p85` 120 h, n = 2). Only tracked work is counted (reviews, help, meetings are not); Alice's mix is an История and a Баг, Bob's one Баг — compare within a type, not the totals.
So what: too few issues to compare people; repeat on a quarter of sprints.
Confidence: low (3 done issues, one sprint)
Reproduce: snapshot `analysis/data/jira-snapshot.json` of board «CarcityDev», fetched 2026-02-10T00:00:00Z, JQL `updated >= 2026-01-01`, sha256 `0458c29af7366dbd433134407ae1fee910dea81b83642a1d6b2d80f13449abe2`

How obtained:
- Sources: the Jira board snapshot fetched 2026-02-10, issues updated since 2026-01-01
- Tools: the team script over the snapshot: sprint story points, cycle time, reopens
- Coverage: 3 of 3 done issues; 1 of them with a cut history

## Findings
- The January sprint completed 4 SP of 8 committed — by its committed and completed SP (appendix «Metrics»)
- Alice's cycle time median is 60 h, Bob's 120 h — within one reopened bug of Bob's, not a level, see «Unverified and inexact» — by metrics «cycle time median Alice, h», «cycle time median Bob, h», «reopen rate, %»

## Unverified and inexact
- [estimate] reopen rate 33.3 % — a lower bound: the history of CD-5 is cut, its reopens are not seen — check: fetch its full changelog and run the script again

| Conclusion | If | Otherwise | Question to |
|---|---|---|---|
| the gap between Alice and Bob is one reopened bug, not a level | [estimate] the cut history of CD-5 hides no more reopens | rework is higher than counted; compare the people again | the analyst: fetch the full changelog of CD-5 and rerun the script |

## Limitations
- 3 done issues and one sprint — a training sample: no comparison of people at this size, no interval
- 1 issue with a cut history not read in full — its rework is not counted
- The tester who took an issue after review is not its developer: attribution by `flow.developer`

# Appendix: definitions and data

The sprint `S1` in the metric names — the board's January sprint.

## Definitions

| metric | formula | unit | grain |
|---|---|---|---|
| S1 committed, SP | story points of issues in the sprint at its start (`sp_at_start`) | SP | issue |
| S1 completed, SP | story points of issues done in the sprint (`sp_at_end`) | SP | issue |
| S1 say/do, % | completed of committed SP / committed SP × 100 | % | issue |
| issues done | issues without subtasks with `done_at` in the period | issues | issue |
| done by | issues done whose `flow.developer` is the person | issues | issue |
| cycle time median | median of `cycle_hours` of issues done (of the person) | calendar hours | issue |
| cycle time p85 | nearest-rank p85 of `cycle_hours`: the value at rank ceil(0.85 × n) of the sorted ones; n < 5 — p85 = maximum (not a percentile estimate) | calendar hours | issue |
| cycle time n | issues done with `cycle_hours`, overall and per type (`type`: История, Баг) | issues | issue |
| reopen rate, % | issues done with `reopened` > 0 / issues done × 100 | % | issue |
| incomplete histories | keys in `meta.changelog_incomplete` | issues | issue |

## Metrics

| metric | value | script |
|---|---|---|
| S1 committed, SP | 8 | `analysis/team.py` |
| S1 completed, SP | 4 | `analysis/team.py` |
| S1 say/do, % | 37.5 | `analysis/team.py` |
| issues done | 3 | `analysis/team.py` |
| done by Alice | 2 | `analysis/team.py` |
| done by Bob | 1 | `analysis/team.py` |
| cycle time median, h | 96 | `analysis/team.py` |
| cycle time median Alice, h | 60 | `analysis/team.py` |
| cycle time median Bob, h | 120 | `analysis/team.py` |
| cycle time p85, h | 120 | `analysis/team.py` |
| cycle time n | 3 | `analysis/team.py` |
| cycle time median История, h | 96 | `analysis/team.py` |
| cycle time p85 История, h | 96 | `analysis/team.py` |
| cycle time n История | 1 | `analysis/team.py` |
| cycle time median Баг, h | 72 | `analysis/team.py` |
| cycle time p85 Баг, h | 120 | `analysis/team.py` |
| cycle time n Баг | 2 | `analysis/team.py` |
| reopen rate, % | 33.3 | `analysis/team.py` |
| incomplete histories | 1 | `analysis/team.py` |

## Reconciliation

| check | value | expected | script |
|---|---|---|---|
| done by developers, sum | 3 | 3 | `analysis/team.py` |
