# Form: contract review

File `{TASKS}/<key>/legal-review.md`. `verify.py` parses the sections and lines below: do not rename.

A report kind on the base of slot `report.base`. This Markdown is the source; the spec `legal-review.json` — built by slot `pdf.render` from this Markdown, the PDF from it under the same name (`report.base`, «Result»).

```markdown
# Review: <document>

> Not a substitute for a lawyer: risks and questions for a lawyer based only on the provided document; laws as of <date>, jurisdiction <country>. Not legal advice and not advice to sign.

Document: <file name, revision, date>
Party: <whom we read for>
Contract type: <services | work | licence | supply | mixed: …> — <by which clauses>
Jurisdiction: <country; specifics — slot `legal.jurisdiction`>

How obtained:
- Sources: <the document and the laws read — the list «Sources»; laws as of YYYY-MM-DD>
- Tools: <reading by clause; official edition or mirror>
- Coverage: <N of M points found in the document; K of L cited norms checked against the official edition> | not measured — <reason>

## Summary
Position: <strong | balanced | weak for the party> — <why>
- <key risk> — <clause> — rating: high

## Points

| point | where in the document | what it says | without the clause — default law | risk for the party | question for the lawyer |
|---|---|---|---|---|---|
| Parties | | | | | |
| Subject | | | | | |
| Term | | | | | |
| Payment | | | | | |
| Acceptance | | | | | |
| Warranty | | | | | |
| Liability | | | | | |
| Liability cap | | | | | |
| Confidentiality | | | | | |
| Force majeure | | | | | |
| Intellectual property | | | | | |
| Personal data | | | | | |
| Termination | | | | | |
| Disputes | | | | | |
| Governing law | | | | | |
| Language | | | | | |
| Notices and amendments | | | | | |
| Assignment | | | | | |

## Risks
1. <risk> — <clause N | none> — rating: <high | medium | low> — <consequences>

## Proposals

| risk | clause | current wording | proposed wording | priority | fallback |
|---|---|---|---|---|---|
| 1 | <clause N> | «<verbatim>» | «<proposed>» | <deal-breaker | important | nice> | <the minimum to accept> |

## Questions for the lawyer
- <clause> — <what to clarify>

## Unverified and inexact
- [<mark>] <what> — <why not checked> — check: <how>

## Sources
- [S1] <law or document, edition, URL; kind: official | mirror — check against the official edition> — <edition date>
```

- A point absent from the document — `none` in «where»; the risk — what its absence threatens; «without the clause» — the default rule of the law (the dispositive norm), its source.
- Summary — 3–5 key risks; risks — high to low; a high or medium risk has a proposal.
- Amounts, penalties, caps, payment terms — numbers from the document; a share of the contract value — `calc`.
- «Unverified and inexact» — after «Questions for the lawyer»: an item — a mark (`[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]`), what, why, how to check (a norm from a mirror not checked against the official edition, a law not read); none — «—». Marks — only here; a risk or proposal that rests on such an item — a row of the table `Conclusion | If | Otherwise | Question to` here, every cell filled (`core/principles.md#checked-only`; `report.base`, «Checked only», «conditional»).
- «How obtained» — under the card, 3 lines of ≤20 words (`report.base`, «How obtained»).
- «Sources» — the laws and documents the cells cite as `[S<n>]`: the reader opens no task file (`report.base`, «Self-contained»).
