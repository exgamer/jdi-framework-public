# Team delivery reports: Scrum and Kanban

Reports a team or a manager builds from a task tracker, with metric definitions and how not to mislead — a periodic report kind on the base of slot `report.base`. Fields — the tracker module's snapshot (Jira — slot `tracker.api` (`snapshot`) of module `jira`: `flow`, `sprints`); another tracker — the same meanings from its export. Each report — a section of `data-analysis.md` with its metrics in the tables (result form, slot `data.result`); several reports — one report with several questions.

<a id="common"></a>
## Common rules

- Unit — an issue without subtasks (`subtask: false`; subtasks — inside their parent); bugs and stories — separately or the mix stated: the bug share changes every flow number.
- Period — by the event the report is about: done (`done_at`), created, sprint dates; the current sprint or month — «partial».
- Time — the median and p85 with n, not the mean: cycle time is skewed by a few long issues; calendar hours — said so.
- Story points — a team's own scale: not compared across teams, not summed with hours; issues without points — counted and named.
- A trend — at least 6 sprints or 3 months; fewer — values without a «trend».
- A number the snapshot cannot fully support (a cut issue history, issues without points or without a development status) — an item of the report's section «Unverified and inexact» with its mark, not a finding (result form, slot `data.result`; `core/principles.md#checked-only`).
- A metric is a question to the team, not a target: a velocity or count target gets inflated points and split issues (Goodhart) — a finding names what to ask, not who to blame.

<a id="velocity"></a>
## Velocity and commitment

Question: how much the team finishes per sprint and how well it plans.
- **Committed** — story points of issues in the sprint at its start (`sprints.<s>.at_start`, `sp_at_start`).
- **Completed** — story points of issues done in the sprint (`done_in_sprint`, `sp_at_end`).
- **Say/do** — completed of committed / committed, %; added work — separately (below).
- **Velocity** — completed per sprint; the forecast — the median of the last 6 with their range, not the last one.

<a id="sprint-report"></a>
## Sprint report: scope change

Question: what happened to the plan.
- Added after the start (`added_at`), removed (`removed_at`), carried over (in the sprint at the end, not done — and in the next one), re-estimated (`sp_at_start` ≠ `sp_at_end`) — count and story points each; the sprint goal (`sprints[].goal`) — met or not, if the team records it.
- Reconciliation: committed + added − removed = done + not done at the end.

<a id="burn"></a>
## Burndown and burnup

Question: is the sprint or release on track. By day of the sprint: remaining (burndown) or done and total scope (burnup) in story points or issues; burnup shows scope growth that burndown hides — for a release or an epic, burnup.

<a id="flow"></a>
## Flow: cycle time, lead time, throughput, WIP

Question: how fast and how predictably work goes through.
- **Cycle time** — `cycle_hours` (start of work → done); **lead time** — `lead_hours` (created → done); median, p85, n; per type.
- **Control chart** — cycle time of each done issue by its `done_at`; points above p85 — issues to discuss.
- **Throughput** — issues done per week or sprint; with cycle time — the forecast «N issues by date» (Monte Carlo over past throughput — with its seed).
- **WIP** — issues in `indeterminate` at a moment; **aging WIP** — how long each open issue has been in work against p85 cycle time.
- **Flow efficiency** — hours in active statuses / cycle time, %; waiting statuses (queue for review, for testing) — named per board.
- **Cumulative flow** — issues per category by day; a widening band — a bottleneck.

<a id="quality"></a>
## Quality and rework

- **Reopen rate** — done issues with `reopened` > 0 / done issues; **rework** — `dev_entries` > 1.
- **Bug share** — bugs / all done; **escaped bugs** — bugs created after the release of the issue they are linked to (links — if the team links them).
- **Estimate accuracy** — hours per story point (`timespent_hours` or development hours / points) by point size: a spread — re-estimation candidates, not a person's fault.

<a id="people"></a>
## People comparison

When the user names the people to compare (the requirements record who and why), names stay in the report (data checklist, «pii»). The work of a person is the tracked work: reviews, help, meetings, incidents and research are not in it — said in the answer, not only in the limitations.
- **Attribution** — the developer of an issue (`flow.developer`), not the assignee at the end; issues with no development status — counted per person.
- **Exposure** — per active month (a month with development hours) or known presence (start date, leave — from the user); raw totals of people with different exposure — not compared.
- **Like with like** — per type and size: a person on bugs and a person on large stories are compared within type, or the mix is shown next to the numbers.
- **Against the group** — each person against the median of the others (ratio, rank) with n and spread; a small group — a description, not «significantly better»: a difference within the others' range — «within the team's range».
- **Several metrics at once** — throughput, cycle time, reopen rate, points: one metric ranks people by one trade-off (fast and reopened, slow and clean).
- **Trend of the person** — first half against second half of the period: a change is often more telling than a level.
