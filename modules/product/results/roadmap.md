# Form: roadmap

File `docs/tasks/<key>/roadmap.md`. A stage starts and ends no earlier than its dependencies (overlap allowed); `R1 (finish)` — starts only after R1 ends.

```markdown
# Roadmap: <product>

| stage | goal | period | depends on |
|---|---|---|---|
| R1 | <goal> | 2027-Q1 | — |
| R2 | <goal> | 2027-04..2027-05 | R1 (finish) |
```

- Period per `README.md#form-period`, dependencies per `README.md#form-deps`.
