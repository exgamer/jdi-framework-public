# GitLab operations

Hosting operations for `/jdi-review --mr` and `/jdi-mr` via CLI `glab`. What to do with the result — in the core: `approaches/process/review.md` (`--mr`) and `approaches/process/mr-threads.md`; here only how to get and send data.

No `glab` or not authorized (`glab auth status`) — no operation: the role follows the "no slot" column of the `host.*` slot (`core/modules.md`, «Slots») and tells the user.

## <a id="mr"></a>MR

- Number from the link: `…/-/merge_requests/<iid>` → `<iid>`, drop everything after `#`; a number is already the number.
- `glab mr view <iid> -F json` → core MR fields:

| core field | GitLab |
|---|---|
| source branch | `source_branch` |
| target branch | `target_branch` |
| author | `author.username` |
| last commit | `sha` |
| link | `web_url` |
| title | `title` |

## <a id="threads"></a>Threads

```
python3 {DF}/modules/gitlab/threads.py <MR number or link> --project <project root> [--all]
```

Prints threads in core fields (`approaches/process/mr-threads.md`, «Thread»): thread id, place, root author, state, prefix → class (slot `org.prefixes`), root text and replies; system notes dropped. Exit 2 — no `glab` or not authorized.

## <a id="reply"></a>Writes into the MR

Thread reply (`/jdi-mr`):

```
glab api -X POST "projects/:fullpath/merge_requests/<iid>/discussions/<thread id>/notes" -f body=…
```

From the response — the note `id`: the role records it in the document. Do not resolve the thread — its opener closes it.

Review findings (`/jdi-review --mr`, `approaches/process/review.md`, «Publishing to the MR»):

```
python3 {DF}/modules/gitlab/review_post.py <iid> --findings <file.json> --project <project root> [--post]
```

File — a JSON list `{"id", "level", "file", "line" or "old_line", "text", "prefix"}` (fields, prefix choice, repeat rules — the script header). Without `--post` — the plan, nothing written: per finding `thread <file:line>` (a line of the MR diff), `general` (one general MR comment; a deleted line — `old line N`) or `posted <id>` (own earlier thread — root author is the current `glab` user — with the same text on the same line, or in the same file before a new push). `--post` — literal, not abbreviated, not through a variable, `-m` or `-c` (stop `gitlab-review-post`) — writes, prints thread and note ids; `@name` in texts is quieted. Exit 1 — a finding is malformed or its prefix does not match the level, nothing written; 2 — no `glab` or not authorized.
