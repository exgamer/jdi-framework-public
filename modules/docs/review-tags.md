# Tag catalog of the "documentation" direction

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `docs-broken-link` | [ERROR] | Relative links lead to an existing file, an anchor — to an existing heading or `<a id>` | `checklist.md`, «links» |
| `docs-missing-path` | [ERROR] | Paths in the text (`dir/file`) exist in the project | `checklist.md`, «paths» |
| `docs-steps-broken` | [ERROR] | A step cannot be done in order, or an example fails or prints other than its output block | `checklist.md`, «steps», «run» |
| `docs-format` | [WARNING] | A code block without a language, an external URL not in format, placeholders in mixed styles, a diagram without a text source | `checklist.md`, «code-lang», «url», «placeholders», «diagram» |
| `docs-incomplete` | [WARNING] | Reader, type, platforms, README sections, result check or rollback missing; a required part of a postmortem, ADR, changelog or onboarding missing | `checklist.md`, «reader», «rollback», «type», «platforms», «postmortem», «adr», «changelog», «onboarding» |
| `docs-inconsistent` | [WARNING] | One value in two places, a name not as in the system, two terms for one meaning, a translation without its source version | `checklist.md`, «one-place», «terms», «l10n» |
| `docs-secret-in-example` | [ERROR] | Examples have no real secrets, tokens, personal data — placeholders | `checklist.md`, «secrets» |
| `docs-style` | [WARNING] | Long multi-idea sentences, passive voice in instructions, a step with several actions or without its expected result | `checklist.md`, «style» |
| `docs-structure` | [WARNING] | A skipped heading level, an empty section, a `TODO`/`TBD`/`FIXME` left in the text, a section that depends on its neighbours, a fact only in an image | `checklist.md`, «headings», «self-contained» |
| `docs-a11y` | [WARNING] | An image without alt text, link text "here" or "link", a diagram or screenshot with no text for its key point | `checklist.md`, «alt-text», «link-text» |
| `docs-stale` | [WARNING] | A behaviour change without its document change, a hand-copied reference, a fast-ageing document without owner or check date | `checklist.md`, «with-code», «owner» |
| `docs-critical-gap` | [ERROR] | A required part of an API reference or a runbook missing: the reader acts wrong in production (auth, errors, versioning; diagnose, undo, escalation) | `checklist.md`, «api», «runbook» |
