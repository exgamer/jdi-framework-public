# gitlab

Hosting module (`kind: "host"`, `core/modules.md`, «Hosting module»): how roles get an MR and its threads, reply in a thread, publish review findings and open the task's MR on GitLab — via CLI `glab` (installed and authorized). File — `host.md`, one anchor per operation:

| Anchor | Slot | Contents |
|---|---|---|
| `#mr` | `host.mr` | MR number from the link, branches, author, last commit, link, title |
| `#threads` | `host.threads` | fetching threads and mapping to core thread fields |
| `#reply` | `host.reply` | thread reply; review findings into the MR — threads on diff lines, the rest — one general comment |
| `#open` | `host.open` | opening the task's MR as a draft at the end of a route; prints the link |

What to do with an MR and threads — in the core (`approaches/process/review.md`, `--mr`; `approaches/process/mr-threads.md`). Detection: `.gitlab-ci.yml` in the root or `gitlab` in `.git/config`. A project with a `.jdi/modules.json` list gets no detection, and a custom domain without `gitlab` is not detected — in both cases add a line to the list (no list — first `slots.py --project <project root> --write`):

```json
{"name": "gitlab", "source": "{DF}/modules/gitlab"}
```
