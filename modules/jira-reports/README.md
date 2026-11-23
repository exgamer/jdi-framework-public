# Jira team reports (stack of the data direction)

Jira as the data of team delivery reports — velocity, sprint scope, burndown, flow, quality, people comparison (report catalog — `agile-reports.md` of the data direction). Stands on the data direction and on the tracker module `jira` (`requires`): access, API and the board snapshot `fetch.py` come from `jira`; this module adds the report layout, checklist, tags and a training example. Jira in a project of another direction (backend, frontend) — only `jira`, without this module.

- Connecting: `{"name": "jira-reports", "source": "{DF}/modules/jira-reports"}` in the `modules` list of the project's `.jdi/modules.json` (the chain data → jira-reports with `jira`: the data roles, chain and check come with it), then `install.sh <project>`.
- Access — slot `tracker.api` (`api`), «Access».
- Fetch: `python3 {DF}/modules/jira/fetch.py --board <id | name> --out docs/tasks/<key>/analysis/data --jql "updated >= <period start>"`.
- Report layout — `structure.md`; snapshot fields and flow (developer, cycle and lead time, reopens, sprint participation) — slot `tracker.api` (`snapshot`); checklist — `checklist.md`, tags — `review-tags.md`.
- Training example — `examples/data-analysis.md`, `examples/analysis/team.py` on a snapshot of a fake board.
- Example: `/jdi CarcityDev board for 2026: compare the frontend developers A, B, C — throughput, cycle time, reopens`.

Lint: none — the result is a report, its program check is the data direction's `verify.py`.
