# Template: changelog

Type `reference`. File `CHANGELOG.md`. Rules — slot `docs.guides` (`doc-changelog`).

````markdown
# Changelog

All notable changes are in this file. Format — [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions — [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- <What the user can do now.>

## [<x.y.z>] - <YYYY-MM-DD>

### Changed
- **Breaking:** <what changed>. To upgrade: <action or link>.

### Fixed
- <What works now that did not.>

[Unreleased]: https://<host>/<repo>/compare/v<x.y.z>...HEAD
[<x.y.z>]: https://<host>/<repo>/compare/v<prev>...v<x.y.z>
````

Groups in order, only non-empty: Added, Changed, Deprecated, Removed, Fixed, Security.
