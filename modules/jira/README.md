# jira

Task tracker module (`kind: "tracker"`, `core/modules.md`, «Tracker module»): Jira for a project of any direction — backend, frontend, data, docs. Connecting it adds no direction and does not change the task route; team delivery reports on top of it — module `jira-reports` (direction `data`).

- Connecting: `{"name": "jira", "source": "{DF}/modules/jira"}` in the project's `.jdi/modules.json` (or the installer, step «Hosting / IDE / tests / tracker»), then `install.sh <project>`.
- Access: `JIRA_BASE_URL` (https), `JIRA_EMAIL`, `JIRA_TOKEN` in the environment (Cloud — an API token; Data Center — a PAT with an empty `JIRA_EMAIL`), or `--env-file <path>` outside the repository. The token is never printed or written.
- `issue.md` + `issue.py` — slot `tracker.issue`: `/jdi ABC-123` reads the issue into `docs/tasks/ABC-123/issue.md`, the roles work from it.
- `publish.md` + `publish.py create|update|link` — slot `tracker.publish`: `task.md`, `tech-task.md`, `decomposition.md` or rows of the project backlog → Jira issues (epic → children, «depends on» → links of a chosen type, a link to the story, a model label; keys — in the backlog rows); without `--apply` — the plan, the write — on the user's «yes».
- Slot `tracker.api` (map): `api.md` — Cloud and Data Center, access, requests, paging, rate limits, JQL, issue, fields, boards and sprints, reference data, writes, webhooks, security; `model.md` — Jira objects (projects, issue hierarchy, workflow and status categories, boards, sprints, rank, links, history, permissions) and what they imply for a tracker of your own; `snapshot.md` + `fetch.py` — a read-only board snapshot with history, sprints and flow fields.
- `guard.json` — a write request to Jira (`curl` with POST/PUT/PATCH/DELETE or a body to `/rest/api|agile/`) and `publish.py … --apply` stop for the user's «yes».

Lint: none — the module adds no code rules.
