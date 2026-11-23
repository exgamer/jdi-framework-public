# Form: book plan

Plan — `docs/tasks/<key>/book-plan.md`, chapters — project files from the plan. `verify.py` parses the sections and lines below: do not rename.

```markdown
# Plan: <title>

Reader: <who, and what they can do after the book>
Kind: <book | course>
Prerequisites: <what the reader knows and has installed before chapter 1>
Environment: <OS, terminal, tool versions; variants — Windows, macOS, Linux — or "only …">
Style: <addressing the reader, level, sentence length>

## Chapters

| # | chapter | file | words from | words to | goal | topics | status |
|---|---|---|---|---|---|---|---|
| 1 | <title> | `<path from project root>.md` | 800 | 1500 | after the chapter the reader can <action> | <topic>, <topic> | written |
| 2 | <title> | `<path>.md` | ~1000 | | after the chapter the reader can <action> | <topic> | planned |

## Glossary

| term | do not write | definition |
|---|---|---|
| <term> | <variant>, <variant> | <one line> |
```

- A chapter starts with the line `# <title from the plan>`; volume — the chapter's words without code blocks; «~N» — N ± 20 %.
- Status `planned` — not written yet (a plan of N chapters, chapter K written); the plan changes — first the plan, then the chapters.
- Chapter order: goal → concepts → worked example → exercise with «Expected result:» (a course — required) → summary → bridge to the next chapter (only its «topics»).
- «do not write» — spellings of the term that must not appear in chapters (comma-separated).
