# Checklist of the "documentation" direction

Marks as in the core checklist: **E** — [ERROR], **W** — [WARNING], **I** — [INFO]. Details — slot `docs.guides` (`doc-*` keys); templates — `results/`.

## Every document

- <a id="links"></a>**E** Relative links lead to an existing file, an anchor — to an existing heading or `<a id>` — `docs-broken-link`
- <a id="paths"></a>**E** Paths in the text (`dir/file`, `file.json`) exist in the project (by program) — `docs-missing-path`
- <a id="steps"></a>**E** Guide steps can be done in order: the command, where to run it, what to see in response — `docs-steps-broken`
- <a id="run"></a>**E** An example the reader runs is a `run` block with its `output` block as the tool prints it; it passes on a temporary copy of the project (by program); never run on the project itself — `docs-steps-broken`
- <a id="type"></a>**W** One document — one type (tutorial, how-to, reference, explanation, readme — by program), picked by the reader's need; a README has what it is, «Install», «Usage» (by program), configuration, help, license — `docs-incomplete` — `guides/types.md`, `guides/readme.md`
- <a id="platforms"></a>**W** Platforms are named (line `Platforms:`, by program); a command differing by OS or shell (Windows, PowerShell) — per platform or "not covered" — `docs-incomplete`
- <a id="code-lang"></a>**W** A code block has a language (`bash`, `json`, `text`) — `docs-format`
- <a id="url"></a>**W** An external URL is full (`https://host/path`), no spaces — `docs-format`
- <a id="reader"></a>**W** The reader is named, and what they can do after reading (line «Reader:» of `docs.md` — by program) — `docs-incomplete`
- <a id="rollback"></a>**W** A guide that changes the system has a result check and a rollback — `docs-incomplete`
- <a id="one-place"></a>**W** A rule or value is in one place, the rest — by link — `docs-inconsistent`
- <a id="terms"></a>**W** Terms and button names — as in the system; one term per meaning in the document set — `docs-inconsistent` — `guides/style.md#terms`
- <a id="secrets"></a>**E** Examples have no real secrets, tokens, personal data — placeholders — `docs-secret-in-example`
- <a id="style"></a>**W** Plain language: one idea per sentence, active voice, imperative for instructions, a step — one action and its expected result — `docs-style` — `guides/style.md`
- <a id="placeholders"></a>**W** A value to replace — `<NAME>` in one style, explained once after the block; reserved example values (`example.com`, `192.0.2.0/24`) — `docs-format` — `guides/style.md#placeholders`
- <a id="headings"></a>**W** Heading levels go down one at a time; a section is not empty; no `TODO`, `TBD`, `FIXME` left in the text (by program) — `docs-structure` — `guides/structure.md#headings`
- <a id="alt-text"></a>**W** An image has alt text (by program); a diagram or screenshot has its key point in text — `docs-a11y` — `guides/access.md#a11y`
- <a id="link-text"></a>**W** Link text names the target, not "here" or "link" (by program) — `docs-a11y` — `guides/structure.md#links`
- <a id="diagram"></a>**W** A diagram answers one question, has its text source (Mermaid, PlantUML) in the repository, labelled arrows — `docs-format` — `guides/diagrams.md`
- <a id="with-code"></a>**W** A change of behaviour, flag, endpoint or option updates its document in the same change; reference is generated from the source where possible — `docs-stale` — `guides/docs-as-code.md#repo`
- <a id="owner"></a>**W** A fast-ageing document (runbook, onboarding, setup) names its owner and the last check date (by program for runbook, onboarding) — `docs-stale` — `guides/docs-as-code.md#owners`
- <a id="self-contained"></a>**W** A section answers on its own (names its subject, no "as above"); no fact only in an image or video; agent instructions (`AGENTS.md`, `CLAUDE.md`) short, with commands that run — `docs-structure` — `guides/docs-as-code.md#ai`
- <a id="l10n"></a>**W** A translation names its source version; code, commands and untranslated UI labels stay as they are — `docs-inconsistent` — `guides/access.md#l10n`

## By kind

- <a id="api"></a>**E** API reference: the contract is the source; each operation — auth with scope, parameters with limits, request and response examples, every client-handled error with its action; a breaking change — a new version, a deprecation date and a changelog entry — `docs-critical-gap` — `guides/api.md`
- <a id="runbook"></a>**E** Runbook: what the alert means and its impact, diagnose steps with normal and bad output, mitigation with check and undo, escalation condition and contact (sections — by program) — `docs-critical-gap` — `guides/operations.md#runbook`
- <a id="postmortem"></a>**W** Postmortem: blameless; impact in numbers; UTC timeline; trigger and contributing factors; action items with owner, due date, tracker link (sections, UTC, the action table — by program) — `docs-incomplete` — `guides/operations.md#postmortem`
- <a id="adr"></a>**W** ADR: status with date, context, two or more options, decision, consequences with the negative ones; an accepted ADR is superseded by a new one, not rewritten (status, sections, two options, numbering, index — by program) — `docs-incomplete` — `guides/adr.md`
- <a id="changelog"></a>**W** Changelog: `[Unreleased]` on top, version with ISO date, Keep a Changelog groups, entries for the user, breaking changes marked with the upgrade action, SemVer; release notes are a separate text for users (headings, order, dates, version links — by program) — `docs-incomplete` — `guides/changelog.md`
- <a id="onboarding"></a>**W** Onboarding: a goal, ordered stages with a self-check each, access requests first, tool versions per platform, a first task (goal, access first, first task — by program) — `docs-incomplete` — `guides/onboarding.md`
