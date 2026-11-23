# Form: release notes

File `docs/tasks/<key>/release-notes.md`. Only done tasks; each item — change for the user.

```markdown
# Release notes: <version>

## Changes
| task | status | depends on | user change |
|---|---|---|---|
| T1 | done | — | <what the user can do now> |
| T2 | done | T1, T0 (released) | <change> |

## Config
- none

## Migrations
- none

## Rollback
- <how to roll back>
```

- `depends on` — tasks of this table, or `<id> (released)`.
