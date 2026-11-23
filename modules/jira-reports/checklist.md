# Checklist of Jira team reports

Marks as in the core checklist: **E** — [ERROR], **W** — [WARNING], **I** — [INFO]. Layout — `structure.md`; program check — `verify.py` (slot `verify.commands`); snapshot fields and flow — slot `tracker.api` (`snapshot`).

- <a id="token"></a>**E** The token — only in the environment or an `--env-file` outside the task folder: not in a script, the report, a snapshot or a command shown in the result (by program) — `jira-token-leak`
- <a id="snapshot"></a>**E** Analysis scripts read `analysis/data/jira-snapshot.json`, not Jira; the «Reproduce:» line names the snapshot time, board, JQL and sha256 (by program) — `jira-live-in-analysis`
- <a id="readonly"></a>**E** Jira is only read: `fetch.py` (GET); no transitions, comments, field edits — `data-write-in-analysis`
- <a id="period-margin"></a>**W** The JQL takes the period with a margin (`updated >= <start>`), the period filter — in the script by `created`, `done_at` or the sprint dates; a snapshot narrowed by `resolved` loses reopened and carried-over issues (by program: a JQL by `resolved`) — `jira-period-cut`
- <a id="developer"></a>**W** Work of a person — by `flow.developer`, not the assignee at the end (tester, lead); the share of issues with no development status — in the limitations — `jira-wrong-person`
- <a id="history"></a>**W** Issues in `meta.changelog_incomplete` — counted and named in the limitations, or excluded with their count (by program: the count or the keys in «Limitations») — `jira-incomplete-history`
- <a id="statuses"></a>**W** Board statuses mapped to categories — from `statuses`; development statuses (`dev_status`) checked against the board's workflow, a status outside both named — `jira-incomplete-history`
