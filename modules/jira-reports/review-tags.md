# Tag catalog of Jira team reports

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `jira-token-leak` | [SECURITY] | The Jira token in a script, the report, a snapshot or a shown command | `checklist.md`, «token» |
| `jira-live-in-analysis` | [ERROR] | An analysis script reads Jira instead of the snapshot, or «Reproduce:» does not name the snapshot | `checklist.md`, «snapshot» |
| `jira-period-cut` | [WARNING] | The snapshot or the period filter cut by `resolved`: reopened and carried-over issues lost | `checklist.md`, «period-margin» |
| `jira-wrong-person` | [WARNING] | Work of a person counted by the assignee at the end, not by `flow.developer` | `checklist.md`, «developer» |
| `jira-incomplete-history` | [WARNING] | Cut histories or unmapped statuses not counted or not named | `checklist.md`, «history», «statuses» |
