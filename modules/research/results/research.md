# Form: research

File `{TASKS}/<key>/research.md`. `verify.py` parses the sections and labels below: do not rename.

A report kind on the base of slot `report.base`. This Markdown is the source; the spec `research.json` — built by slot `pdf.render` from this Markdown, the PDF from it under the same name (`report.base`, «Result»).

```markdown
# Research: <topic>

Question: <what we decide and for which scenarios>
Answer: <recommendation per scenario, one line each>

How obtained:
- Sources: <what was read or asked — the list «Sources»; data as of YYYY-MM-DD>
- Tools: <search queries and sites, snapshots, measurements run>
- Coverage: <N of M comparison cells filled from sources> | not measured — <reason>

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

## Unverified and inexact
- [<mark>] <what> — <why not checked> — check: <how>
```

- «Unverified and inexact» — after «Findings»: an item — a mark (`[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]`), what, why, how to check; none — «—». Marks — only here; a finding that rests on such an item goes here as a row of the table `Conclusion | If | Otherwise | Question to`, every cell filled; a line of «Findings» on it names the condition and links here (`core/principles.md#checked-only`; `report.base`, «Checked only», «conditional»).
- «How obtained» — under the card, 3 lines of ≤20 words (`report.base`, «How obtained»).

- A fact cell — the value and `[S<n>, YYYY-MM]` or `[S<n>, YYYY-MM-DD]`; no data — "—".
- A source date — of the data (release, publication), not of the check (the check date — `accessed:` of the snapshot); never in the future; older than the data age — `stale: <reason>` on the line.
- Every «Criteria» row is a «Comparison» row with the same name.
