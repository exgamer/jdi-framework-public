# Changelog and release notes

The rule — `checklist.md#changelog`; template — `results/changelog.md`.

---

## <a id="changelog"></a>Changelog (Keep a Changelog)

A list of notable changes per version, for people who use or upgrade the product. File `CHANGELOG.md` in the repository root.

- Newest version first. Section `## [Unreleased]` at the top collects changes before a release.
- A version heading: `## [1.4.0] - 2026-03-01` — the version and an ISO 8601 date.
- Groups in this order, only the non-empty ones: `### Added`, `### Changed`, `### Deprecated`, `### Removed`, `### Fixed`, `### Security`.
- An entry — one line for the user: what changed for them, not the commit message. "Export supports CSV", not "refactor exporter".
- A breaking change — marked (`**Breaking:**`) with what the user must do to upgrade, or a link to the upgrade guide.
- An entry links to its issue or MR when the project has public ones.
- A yanked release — `## [1.3.1] - 2026-02-10 [YANKED]` and the reason.
- Version links at the bottom: `[1.4.0]: https://<host>/<repo>/compare/v1.3.0...v1.4.0`.
- Not a git log dump. Why: a commit list shows how the code changed, not what the user gets.
- Each MR with a user-visible change adds its line under `[Unreleased]` in the same MR. Generation from Conventional Commits is fine if the commit subjects are written for users.

## <a id="semver"></a>Semantic Versioning

`MAJOR.MINOR.PATCH`:

- MAJOR — a breaking change of the public API: removed or renamed items, changed behaviour a client depends on.
- MINOR — a new feature that keeps compatibility; a deprecation.
- PATCH — a fix that keeps compatibility.
- `0.y.z` — no compatibility promise; say so in README.
- Pre-release: `2.0.0-rc.1`. Build metadata (`+build.5`) does not change precedence.
- State what "public API" means for the project: the HTTP API, the exported package, the CLI flags, the config file.

## <a id="release-notes"></a>Release notes

Release notes and changelog are different documents for different readers.

| | Changelog | Release notes |
|---|---|---|
| Reader | developer, integrator, admin who upgrades | user, customer, support, sales |
| Scope | every notable change of one component | what matters to the user in one release, maybe several components |
| Form | fixed groups, one line per change | highlights first, short explanation, screenshots, links to guides |
| Tone | facts | benefit and how to use it |
| Where | `CHANGELOG.md` in the repository | release page, product site, in-app "What's new" |

- Release notes start with the 1–3 changes that matter most, then the rest by group.
- Say what the user must do: a migration, a new setting, a removed feature with its replacement.
- Known issues and workarounds — a section, not hidden.
- The same fact in both documents — the same wording and numbers (`checklist.md#one-place`).
