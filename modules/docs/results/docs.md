# Form: documentation

Documents go into the project's documentation files. The list of what was written — `docs/tasks/<key>/docs.md`; `verify.py` checks what it lists.

```markdown
# Documentation: <topic>

Reader: <who, and what they can do after reading>
Platforms: <OS and shell the steps are checked on; others — "not covered">
Checked against: <version, commit or release of the system>

## Files
- `<path from project root>.md` — <tutorial | how-to | reference | explanation | readme> — <what is in it>
```

- Type (Diátaxis): tutorial — learning by doing, how-to — steps to a goal, reference — facts to look up, explanation — why; one document — one type. `readme` — what it is, «Install», «Usage», configuration, where to get help, license. How to pick and the type of a kind (ADR, runbook, changelog…) — slot `docs.guides` (`doc-types`); templates of the kinds — `results/<kind>.md`.
- In the documents: a link to a project file is relative (`[text](../<path>.md#<anchor>)`), an external one — a full URL `https://…`, a code block has a language, a path in text — in backticks from the project root.
- An example the reader runs — a block «```bash run» (or `sh`, `python`); its output — the next block «```text output», as the tool prints it (`...` — any lines). `verify.py` runs it on a temporary copy of the project.
- A kind (`results/<kind>.md`: adr, runbook, postmortem, onboarding, changelog) — in brackets after the type: «— how-to (runbook) —»; `docs/adr/NNNN-*.md` and `CHANGELOG.md` — by path. `verify.py` checks the kind's sections and lines (Status with date, Owner and Last checked, the action table, changelog headings and links) and the ADR numbering.
- `verify.py` also finds: a skipped heading level, an empty section, `TODO`/`TBD`/`FIXME` outside code, an image without alt text, link text "here"/"link".
