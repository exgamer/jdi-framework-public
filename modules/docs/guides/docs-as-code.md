# Docs as code

Documents live, change and get checked like code. The rule — `checklist.md#with-code`, `checklist.md#owner`; tag — `docs-stale`.

---

## <a id="repo"></a>In the repository

- Documents are Markdown or MDX (or AsciiDoc, reStructuredText) in the same repository as the code they describe: `README.md`, `docs/`, `CHANGELOG.md`, `docs/adr/`.
- A change of behaviour, a flag, an endpoint or a config option changes its document in the same MR. Why: a separate docs task comes late or never.
- Definition of done of a change includes its documents. The MR review covers them: correctness against the code, the checklist of this direction.
- A docs site builds a preview per MR (Docusaurus, MkDocs Material, Starlight, Sphinx on the hosting's pages or a preview service). Why: reviewers see the rendered page, broken navigation and diagrams.
- Style guide: the project's own, or by default the Google developer documentation style guide or the Microsoft Writing Style Guide. Name it in `CONTRIBUTING.md` and encode it in the prose linter.
- Generated reference (API, CLI, config) — generated in the build from the source, not edited by hand.
- Documents of a released version stay available for that version (a tag, a versioned site); the latest version is the default, an old one shows a banner.

## <a id="checks"></a>Checks in CI

Cheap checks on every MR; each one runs locally with the same command.

| Check | Catches | Tools (examples) |
|---|---|---|
| Internal links and anchors | a moved file, a renamed heading | this direction's `verify.py`, `lychee`, `markdown-link-check` |
| External links | dead pages — schedule it, do not block the MR | `lychee` on a schedule |
| Markdown lint | heading levels, list form, code fence language | `markdownlint` |
| Prose lint | banned words, terms, passive voice | `Vale` with the project's vocabulary |
| Spelling | typos in text, not in code | `cspell`, `codespell` |
| Doc tests | samples that do not run or print other output | `run` blocks of this direction; `doctest`, `go test` examples |
| Contract lint | API descriptions, examples, breaking changes | `Spectral`, `buf breaking`, `oasdiff` |

- A check with many false findings is turned off for the rule, not ignored. Why: ignored red trains people to skip all red.

## <a id="owners"></a>Owners and freshness

- Each document or folder has an owner team: `CODEOWNERS` or a line at the top. The owner reviews its MRs.
- A "Last checked" date or version for documents that go stale fast: runbooks, onboarding, setup guides.
- A periodic review (for example each quarter): the owner checks or deletes documents not checked since. A wrong document is worse than none: delete it or mark it outdated with a link to the replacement.
- An unowned document — find an owner or delete it.
- Stale-page detection on a schedule: pages whose «Last checked» date or last commit is older than the review period, while the code they describe changed — a list to the owners. Why: nobody notices a stale page until a reader fails on it.

## <a id="ai"></a>Readers that are AI tools

Assistants, search and coding agents read the docs too. What helps them helps human scanners.

- A section answers on its own: it names its subject, not "as above" or "this". Why: a tool retrieves one section without its neighbours.
- Clean heading hierarchy, one topic per page, descriptive headings — they are the chunk boundaries.
- No fact only in an image, a video or a diagram picture: the text carries it (slot `docs.guides` (`doc-access`)).
- A public docs site may publish `/llms.txt`: the site name, a one-line summary and links to the key pages as Markdown; optionally plain `.md` versions of pages.
- Repository instructions for coding agents (`AGENTS.md`, `CLAUDE.md` and similar): short, current, commands that run (build, test, lint), project rules not visible from the code; links instead of copies of the docs. Review them like code; a stale command there misleads every agent run.

## <a id="measure"></a>Measure

- Search queries with no result — missing documents or missing terms; add the document or the synonym.
- Top search queries and top pages — keep these exact and current first.
- A feedback widget on each page ("Was this helpful?" + a comment) — read the comments, not only the score.
- Support tickets and chat questions that a document answers — link the document in the answer; repeated questions with no document — a new document.
- Time to first success for a tutorial or onboarding — measured on newcomers.
- Page views alone do not show quality. Why: a confusing page also gets many views.
