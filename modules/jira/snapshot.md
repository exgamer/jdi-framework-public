# Jira board snapshot

`fetch.py` — a read-only snapshot of one board with issue history, sprints and flow fields, for any work that needs board data as a fixed file (team reports — module `jira-reports`; a backlog review, a migration of issues, test data for a tracker of your own). Scripts read the snapshot, not Jira: a rerun gives the same result, a refetch is a separate step with its own date. Access and API — `api.md`.

```
python3 {DF}/modules/jira/fetch.py --board <id | name> --out <dir> [--jql "<filter>"] [--dev-status <regex>] [--env-file <path>]
```

Writes `<dir>/jira-snapshot.json`, prints the issue count, incomplete histories, the file and its sha256 (for a «Reproduce:» line). `JIRA_NOW` (ISO time) fixes the snapshot time — the end of open intervals. Exit: 0 — written; 1 — a Jira or access error; 2 — usage.

<a id="snapshot"></a>
## Snapshot

- `meta` — `site` (host), `board` {id, name, type}, `jql`, `fetched_at` (UTC; open intervals end here), `issues`, `sp_field` (the board's estimation field; none — story points are `null`), `dev_status` (regex of development statuses), `changelog_incomplete` (keys whose history was cut and not read in full).
- `statuses` — status name → category: `new` (to do), `indeterminate` (in progress, review, testing), `done`.
- `sprints` (scrum board) — id, name, state, goal, `start`, `end` (planned), `complete` (actual).
- `issues[]` — `key`, `summary`, `type` (name as in Jira: «Баг», «История»), `subtask`, `status`, `category`, `assignee` and `reporter` {id, name} (no e-mail), `created`, `resolved`, `story_points` (now), `labels`, `components`, `parent`, `sprints` (names), `timespent_hours`, `estimate_hours`, `events[]` — {at, field: `status` | `assignee` | `sp` | `sprint`, from, to, by}, `flow`.

Times — ISO UTC; hours — calendar, not working (a weekend inside an interval counts).

<a id="flow"></a>
## Flow

Computed by `fetch.py` from the events, the same for every report:

- `in_progress_at` — the first entry into an `indeterminate` status; `done_at` — the last entry into `done` (reopened and not closed again — `null`; done without history — `resolved`).
- `cycle_hours` = `done_at` − `in_progress_at`; `lead_hours` = `done_at` − `created`.
- `status_hours`, `category_hours` — hours in each status and category up to `fetched_at` (time in `done` is not work).
- `reopened` — transitions from `done` back to another category; `dev_entries` — entries into a development status (`dev_status`), more than 1 — rework.
- `dev_hours_by_assignee` — hours in development statuses per assignee; `developer` — the one with the most of them (none — the last assignee). The assignee at the end is often the tester or the lead: the work of a person — by `developer`.
- `sprints` — per board sprint the issue was in: `at_start` (in it at the sprint start — committed), `added_at` / `removed_at` (after the start), `at_end`, `done_in_sprint` (done between the start and the actual end, still in it), `sp_at_start` (committed story points), `sp_at_end`.
