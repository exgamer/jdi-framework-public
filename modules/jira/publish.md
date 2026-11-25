# Result → Jira issues

Slot `tracker.publish`: a ready result file of any direction becomes tracker issues. Forms it takes: `task.md` (one issue) and `decomposition.md` (an epic and an issue per row) of the `product` direction, and rows of the project backlog `docs/backlog.md` (`--rows B1,B2`; written by `{DF}/tools/backlog/backlog.py`). A result file of `docs/tasks/<key>/` is published as its backlog rows: with `--apply` imported first (slot `backlog.source` — the project connects a module that reads the form, `product` for these two; else exit 2), the plan writes nothing and shows `new T1` for an item not yet in the backlog; a renamed item stays the same row and issue (`update` sends the new title). The issue key — in the row's «Tracker» column. Another form — exit 2: the result stays a file the user passes on.

```
python3 {DF}/modules/jira/publish.py create docs/tasks/<key>/decomposition.md --project ABC [--type Task] [--parent ABC-1] [--epic-field customfield_N] [--field NAME=VALUE]
python3 {DF}/modules/jira/publish.py update docs/tasks/<key>/task.md
python3 {DF}/modules/jira/publish.py create docs/backlog.md --rows B4,B7 --project ABC
python3 {DF}/modules/jira/publish.py link ABC-11 ABC-12 [--type Blocks]
```

1. Ask the user for the project key and the issue type when not named (the plan needs `--project`).
2. Run the command without `--apply` — the plan: `create`, `exists`, `update`, `link` lines; nothing is written — the tracker nor the backlog. Show it to the user.
3. On the user's «yes» — the same command with `--apply` (stop `jira-publish`, `guard.json`). Each write is printed; a failed one does not stop the rest.
4. Name the created keys in the result (they are in the backlog rows, «Tracker»).

- No duplicates: a row with a key is not created again; labels `jdi-<task key>` and `jdi-<task key>-<id>` (a backlog row — `jdi-<project folder>-backlog-B<n>`: another clone folder name — the committed «Tracker» key guards it); a repeat run finds the issue by label and does not create a second one.
- A changed file — `update`: summary and description of the rows with a key (not the `--parent` issue); status, assignee, sprint stay as the team set them.
- A failed write does not stop the rest; the backlog keeps the keys of what was created, a repeat `create` adds the rest. The epic not created — its rows are skipped.
- Required fields of the site beyond summary and type — the error names them; ask the user for the values, do not guess; then `--field NAME=VALUE` (every issue) or `--epic-set NAME=VALUE` (the epic only: Epic Name of Data Center); NAME — the field id from the error (`customfield_N`), VALUE — a string, `{…}`/`[…]` — JSON; summary, type, project, description, parent — not through `--field`.
- Epic and children: `--parent <key>` — the rows go under an existing issue (not when the epic's row already has a key — exit 2); Data Center epic — `--epic-field` (the «Epic Link» field id, `GET /rest/api/2/field`).
- `link A B` — «A blocks B»; the row's «depends on» of a decomposition gives the same link, sent once — when one of the two issues is created; a failed link — `link A B`. Check one link on the site after the first run.

Access — `README.md`; requests and limits — `api.md#writes`.
