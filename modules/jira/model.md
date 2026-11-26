# Jira objects and how they relate

What Jira's data means — for reading it right (reports, a task from an issue) and for designing a tracker of your own. API paths — `api.md`.

---

<a id="hierarchy"></a>
## Projects and issues

- **Project** — a key (`ABC`, the prefix of issue keys), a lead, issue types, workflows, permission and notification schemes. Two kinds on Cloud: **company-managed** (schemes shared by projects, admin-configured) and **team-managed** (settings per project; different field names: «Story point estimate», `parent` for epics).
- **Issue** — `key` (`ABC-123`, changes when moved to another project; `id` does not), `summary`, `description`, type, status, resolution, priority, reporter, assignee, labels, components, versions, dates (`created`, `updated`, `resolutiondate`, `duedate`), custom fields.
- **Issue type hierarchy** (levels): Epic (1) → Story / Task / Bug (0) → Sub-task (−1); Premium adds levels above epics (Initiative). A sub-task belongs to exactly one parent and lives in its project.
- **Labels** — free text, no registry; **components** — a fixed list per project with an optional lead; **versions** — releases (`fixVersions` — where it ships, `versions` — affected), with release dates and a released flag.

<a id="workflow"></a>
## Workflow

- A **workflow** — statuses and **transitions** between them; a project maps each issue type to a workflow (workflow scheme).
- **Status** — a name (localized, per site) + a **status category**: `new` (To Do), `indeterminate` (In Progress — development, review, testing…), `done`. Reports and logic go by category; names are for display.
- A transition has **conditions** (who may run it), **validators** (required fields), **post functions** (set resolution, assign, fire events) and an optional **screen** (fields asked on transition).
- **Resolution** — set when the issue is done (Done, Won't Do, Duplicate…); empty resolution = unresolved. On some sites «done» status without resolution exists — a misconfiguration to name in the result.
- **Reopen** — a transition from a `done` category back: the issue counts again as open; reports count reopens.

<a id="agile"></a>
## Boards, sprints, estimation

- A **board** — a saved JQL filter + columns mapped to statuses + swimlanes and quick filters; a board does not own issues — one issue may be on several boards.
- **Scrum**: sprints (planned `start`/`end`, actual `complete`), backlog, estimation field (story points or time), velocity. **Kanban**: continuous flow, WIP limits per column, optional backlog column.
- A **sprint** is shared by boards whose filters include its issues; an unfinished issue at sprint completion moves to the next sprint or the backlog — it then lists several sprints.
- **Rank** — global order (a lexicographic string, LexoRank): the backlog and column order; moving a card changes rank only.
- **Estimation**: story points (relative), original estimate / remaining / time spent (seconds, from worklogs).

<a id="links"></a>
## Links, history, people

- **Issue links** — typed and directed: `Blocks` (blocks / is blocked by), `Relates`, `Duplicate`, `Cloners`; **remote links** — PRs, commits, pages; the development panel (branches, commits, PRs) comes from hosting integrations.
- <a id="story-tasks"></a>**Technical tasks of a story are not its sub-tasks**: a sub-task enters a sprint with its parent, and a story that stays out of sprints cannot carry them. A task gets the story's epic as parent and an «implements»-type link to the story (a site's own link type); «relates» — other links.
- **Changelog** — every field change: who, when, from → to; the basis of flow metrics (time in status, cycle and lead time, reopens, sprint changes, re-estimates).
- **Comments** (with visibility by role or group), **worklogs** (who, when started, how long), **watchers**, **votes**, **attachments**.
- **Users** — `accountId` (Cloud) / `name` (Data Center); the assignee at the end is often not the developer (tester, lead) — work of a person is read from history (time in development statuses by assignee).

<a id="permissions"></a>
## Permissions and notifications

- **Permission scheme** per project: browse, create, edit, transition, assign, comment, delete, administer — granted to roles, groups or users; **issue security levels** hide single issues.
- **Notification scheme** — who gets mail on which event; API writes notify too (`api.md#writes`).
- A user sees only what browse permission allows: search results and reports are per the token's user.

<a id="own-tracker"></a>
## For a tracker of your own

What these objects imply when building a Jira-like product (rules of the stack and direction apply as usual):
- Issue keys — `<project key>-<sequence per project>`; a stable internal id separate from the key (moves and renames).
- Statuses with categories and workflow transitions as data, not code; a transition checks permission and required fields on the server.
- History of every field change as an append-only log — reports, audit, «who changed what».
- Order as a rank string between neighbours (no renumbering on drag and drop — `frontend` slot `patterns` (`web-optimistic`)).
- Boards as saved filters + column mapping; sprints shared across boards.
- Search as a query language or structured filters with a server-side permission filter on every query.
- Custom fields as typed definitions per project or issue type; reports go by field types and status categories, not names.
