# Form: estimate

File `docs/tasks/<key>/estimate.md`. The team gives the estimate; the model proposes. Team estimate (story points, sizes) ≠ `/jdi` agent cost.

```markdown
# Estimate: <epic or task>
Scale: S, M, L, XL
Estimated by: model (proposal)

| task | estimate | unknowns | assumptions | risk |
|---|---|---|---|---|
| <task> | M | <what is unknown or none> | <assumption or none> | <risk or none> |
```

- `Scale` — optional, default `S, M, L, XL`; the largest value or above it → split the task.
- `Estimated by` — `model (proposal)` or `team`.
