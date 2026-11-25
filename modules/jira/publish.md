# Result → Jira issues

Slot `tracker.publish`: a ready result file of any direction becomes tracker issues. Forms it takes: `task.md` (one issue) and `decomposition.md` (an epic and an issue per row) of the `product` direction. Another form — exit 2: the result stays a file the user passes on.

```
python3 {DF}/modules/jira/publish.py create docs/tasks/<key>/decomposition.md --project ABC [--type Task] [--parent ABC-1] [--epic-field customfield_N] [--field NAME=VALUE]
python3 {DF}/modules/jira/publish.py update docs/tasks/<key>/task.md
python3 {DF}/modules/jira/publish.py link ABC-11 ABC-12 [--type Blocks]
```

1. Ask the user for the project key and the issue type when not named (the plan needs `--project`).
2. Run the command without `--apply` — the plan: `create`, `exists`, `update`, `link` lines; nothing is written. Show it to the user.
3. On the user's «yes» — the same command with `--apply` (stop `jira-publish`, `guard.json`). Each write is printed; a failed one does not stop the rest.
4. Name the created keys in the result (`tracker.json` next to the file).

- No duplicates: labels `jdi-<task key>` and `jdi-<task key>-<id>`; a repeat run finds the issue by label and does not create a second one.
- A changed file — `update`: summary and description of the issues in `tracker.json` (not the `--parent` issue); status, assignee, sprint stay as the team set them.
- A failed write does not stop the rest; `tracker.json` keeps what was created, a repeat `create` adds the rest. The epic not created — its rows are skipped.
- Required fields of the site beyond summary and type — the error names them; ask the user for the values, do not guess; then `--field NAME=VALUE` (every issue) or `--epic-set NAME=VALUE` (the epic only: Epic Name of Data Center); NAME — the field id from the error (`customfield_N`), VALUE — a string, `{…}`/`[…]` — JSON; summary, type, project, description, parent — not through `--field`.
- Epic and children: `--parent <key>` — the rows go under an existing issue (not when `tracker.json` already has the epic — exit 2); Data Center epic — `--epic-field` (the «Epic Link» field id, `GET /rest/api/2/field`).
- `link A B` — «A blocks B»; the row's «depends on» of a decomposition gives the same link, sent once — when one of the two issues is created; a failed link — `link A B`. Check one link on the site after the first run.

Access — `README.md`; requests and limits — `api.md#writes`.
