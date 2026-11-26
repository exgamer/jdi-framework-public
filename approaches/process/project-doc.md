# Project doc for AI — `AGENTS.md`

`AGENTS.md` in the project root — the open standard (agents.md) for instructions to AI agents: plain Markdown that Codex, Cursor, GitHub Copilot, Gemini CLI, opencode, Aider, Windsurf and others read by themselves. The framework keeps there everything it knows about the project as knowledge: what it is for, the project's own rules, traps, how to build and test, where things are, its words and decisions. One place: roles read it instead of exploring (Grep/Read) at the start of every task; there is no second project file of rules or notes. Not here — what scripts read (`.jdi/modules.json`, `settings.json`, `models.json` — setup) and what is generated (the project map, `.jdi/sdk-ref/`); code structure in detail — the map (`code-navigation.md`, «Project map»).

- **For any AI** — readable as is, whole or by section, without the framework: no slots, framework paths or commands needed to understand it. A tool that does not read `AGENTS.md` by itself gets a bridge file from its runtime module (slot `agents.bridge`; Claude Code — `CLAUDE.md` with the line `@AGENTS.md`).
- **For the team** — in git with the code; updated in the same commit as the change it describes; the first task commits it with its code. Ignored by git — a finding of the check.
- **The team's own content stays** — an existing `AGENTS.md` is not rewritten: the framework adds its missing sections; other headings and their text are the team's.
- **Subprojects** — a monorepo may hold an `AGENTS.md` per subproject (the standard: the closest one to the edited file wins); the framework keeps the root one. A project folder that is not a repository itself (several repositories side by side) — the file stays in the folder root outside git: the check says so, how the team shares it — its decision.
- **Never out of scope** — `AGENTS.md` and its bridge files: not counted by the clean-tree check before a branch or by the developer's file scope (`selfcheck.py`), allowed in any performer's file list (not the reviewer's or security engineer's: they write only their reports), not `scope-creep`, not a result for the fact check (`tools/facts/facts.py --changed`) (`role-chain.md`, `#branch`; `bugfix.md`).
- **Any direction** — the sections below are common; a direction module adds its own through slot `project.doc` (development — build and test, environment).

## Format — for a model <a id="format"></a>

- Section headings — exactly as below, in English (the standard's convention and the address: `doc.py show`, the check); the text — in the project's language (`language` of `.jdi/settings.json`).
- In the framework's sections one line — one fact: `- <fact> — <why or where> (<YYYY-MM-DD>)`; no prose paragraphs, tables, code blocks or nested lists; a command — inline `` `make test` `` (an agent runs listed commands and fixes failures).
- Links instead of copies: `.env.example`, `Makefile`, README sections, a file path; the doc says what is not written there.
- The whole file — up to 150 lines and 20 000 characters (about 5K tokens): a model with a small window reads the sections its work needs, never more than the whole file.
- A section with nothing to say — one line «none» / «нет». Facts, not plans; no secrets, personal data, internal hosts beyond what the repository already shows.

## Sections <a id="sections"></a>

Order — by how much a section changes the work: what the project is, what is required, what breaks, how to build and run, then reference. A direction's sections (slot `project.doc`) go after `Pitfalls`. Line format (also in a module's `project.doc` file): `` - `id` — Heading — what it holds ``.

- `overview` — Project overview — what the project does and for whom, 1–3 lines
- `rules` — Project rules — the project's own rules, one per line: `- <rule> — <why> (<date>)`, overriding a framework rule — plus `(overrides <file>#<anchor>)`; they override any module except what is not overridable (`core/contract.md`, «Rule override»); added by `/jdi-config rule` and the log review (P), not mid-task
- `pitfalls` — Pitfalls — what is not obvious and broke or slowed work before: order of steps, hidden dependencies, fragile places
- `structure` — Project structure — each top-level directory of the repository and what it is for; inside them — the project map
- `glossary` — Glossary — words of the subject area and of this project with their meaning, one line each
- `decisions` — Decisions — decisions that shape the work and are not visible in the code, with the date (a rule a role must follow — `Project rules`, not here)

## Reading by role <a id="reading"></a>

The runtime loads `AGENTS.md` into every session by itself (natively or through its bridge) — a role reads it there, not again. Not in the context (a runtime without it, compact mode of a small window, a model given only a pack) — `python3 {DF}/tools/project/doc.py show <project root> --role <role>`: only these sections; `+direction` — also the direction's sections; a role not listed (a module's own role) — all sections.

- `analyst` — all
- `architect` — all
- `security` — overview, rules, structure, +direction
- `qa` — overview, rules, pitfalls, +direction
- `code` — rules, pitfalls, structure, +direction
- `review` — rules, pitfalls, structure, +direction
- `orchestrator` — overview, rules

## Draft, update, check <a id="flow"></a>

- **Draft** — `python3 {DF}/tools/project/doc.py draft <project root>`: no `AGENTS.md` — written; one exists — only its missing sections are appended. The script fills what it knows for sure (the rules of an old `.jdi/rules.md` — moved as they are, top-level directories, check commands of the stack slots, `Makefile`, environment and compose files, the first README paragraph) and leaves `<!-- fill: … -->` where only a model can write (overview, pitfalls, glossary, decisions, what each directory is for); missing bridge files of slot `agents.bridge` — created with their line. An old `.jdi/rules.md` is removed once every rule is in `AGENTS.md` (also by `install.sh --update` — `doc.py migrate`: one place right after the update). `/jdi` and `/jdi-fix` run it in Phase 0 when a section is missing; the analyst (short path and `/jdi-fix` — the developer; a `chain` without the analyst — its first performer step) replaces the markers from its exploration.
- **A session without a framework command** — the runtime loads the file itself; a runtime that needs a bridge and lacks it — the start hook names the file (`tools/resume/resume.py hook`).
- **Update** — whoever changes what a section describes updates it in the same change: a new top-level directory, a new environment or compose file, a changed way to build or run, a new trap found; project rules — only through `/jdi-config rule` and the log review.
- **Check** — `python3 {DF}/tools/project/doc.py check <project root>` before the result (`/jdi` Phase 7, `/jdi-fix` Phase 5, short path — the same): no `AGENTS.md`, ignored by git, over the limits, a framework section missing or empty, a `fill` marker left, a table, code block, nested list or paragraph in a framework section (a line not `- ` and not «none»/«нет»), an `(overrides <file>#<anchor>)` whose file or anchor is not in `{DF}` or whose rule is [SECURITY] (the anchor's line or a security catalog), a top-level directory not named in `Project structure`, an environment/compose/Makefile file in the root not named, a bridge file without its line, an old `.jdi/rules.md` still present (a second place: its rules go to `Project rules`, the file is removed). A project rule without « — <why>» or a date at the end — a warning, not a finding. A finding — fixed before the result (the developer, with «Format» above; a chain without code — its last performer step), the file goes into the commit with the code. Meaning (is the glossary right, are pitfalls current) — not checked by the script: the reviewer reads it against the diff (`project-doc-stale`).
