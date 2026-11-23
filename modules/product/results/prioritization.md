# Form: prioritization

File `docs/tasks/<key>/prioritization.md`. Priority — MoSCoW (`checklist.md#priority`).

```markdown
# Prioritization: <scope>
Capacity: 10d

| task | priority | size | kind | why |
|---|---|---|---|---|
| <task> | Must | 3d | user | <value> |
| <task> | Should | 2d | tech | <risk removed> |
```

- `Capacity` — optional; when set, sum of Must sizes ≤ capacity. Size per `README.md#form-size`.
- `kind` `tech` — `why` names the risk removed.
