# Form: status

File `{TASKS}/<key>/status.md`.

A report kind on the base of slot `report.base`. This Markdown is the source; the spec `status.json` is built from it by slot `pdf.render` (`from-md`), never by hand; the PDF — from that spec under the same name (`report.base`, «Result»).

```markdown
# Status: <scope>, <date>

How obtained:
- Sources: <tracker, notes, people asked; data as of YYYY-MM-DD>
- Tools: <tracker filter, script, or none>
- Coverage: <N of M tasks of the scope> | not measured — <reason>

## Done
- <result>

## Next
- <task>

## Blockers
- <blocker> — owner: <name>, due: YYYY-MM-DD

## Deviations
- <deviation from plan and why, or none>

## Unverified and inexact
- [<mark>] <what> — <why not checked> — check: <how>

| Conclusion | If | Otherwise | Question to |
|---|---|---|---|
| <what follows> | [<mark>] <unchecked fact> | <what follows if not> | <who confirms what> |
```

- «How obtained» — under the title, 3 lines of ≤20 words, each filled; «Coverage» without a count — `not measured — <reason>` (`report.base#how`).
- «Unverified and inexact» — after «Deviations»: an item — a mark (`[unverified]`, `[estimate]`, `[assumption]`, `[depends on prod]`), what, why, how to check; none — «—». Marks — only here (`core/principles.md#checked-only`; `report.base`, «Checked only»). A conclusion that rests on an unchecked item (a date holds, a blocker clears) — a row of the table `Conclusion | If | Otherwise | Question to`, every cell filled; none — no table (`report.base#conditional`).
