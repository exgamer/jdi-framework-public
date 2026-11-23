# Form: research

File `docs/tasks/<key>/research.md`. `verify.py` parses the sections and labels below: do not rename.

```markdown
# Research: <topic>

Question: <what we decide and for which scenarios>
Answer: <recommendation per scenario, one line each>

## Criteria

Decision rule: <must-haves first, then the largest weighted sum | other rule>

| criterion | measure | must-have | weight, <scenario A> | weight, <scenario B> |
|---|---|---|---|---|
| <criterion, unit> | <how measured; better — more or less> | yes | 3 | 1 |

## Sources
- [S1] <title, publisher, URL; kind: official | maintainer | independent | vendor about itself> — 2026-05-14

## Comparison

| criterion | <option A> | <option B> |
|---|---|---|
| version compared | <version, release date> [S1, 2026-05] | — |
| <criterion, unit> | <value> [S1, 2026-05] | — |

Conditions: <for measurements: hardware, model, quantization, backend, context length, metric, version — the same for all options, or "not comparable: …">
Not found: <what>. Searched: <queries, where, date>

## Findings
- <scenario>: <option> — by rows <criteria>; holds under <conditions> — confidence: <high | medium | low> (<why>)
```

- A fact cell — the value and `[S<n>, YYYY-MM]` or `[S<n>, YYYY-MM-DD]`; no data — "—".
- A source date — of the data (release, publication), not of the check (the check date — `accessed:` of the snapshot); never in the future; older than the data age — `stale: <reason>` on the line.
- Every «Criteria» row is a «Comparison» row with the same name.
