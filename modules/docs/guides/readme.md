# README

README of a service or a library — the first page a person opens. The rule — `checklist.md#type`; template — `results/readme.md`.

---

## <a id="order"></a>Order of sections

The reader decides in the first screen whether this is what they need. Keep that screen for it.

1. Name and one sentence: what it does and for whom. Not the technology list.
2. Status line, if useful: build, version, maintenance status ("maintained", "deprecated — use X").
3. **Install** (by program): prerequisites with versions, then commands.
4. **Usage** (by program): the shortest working example with its output.
5. Configuration: the main options with defaults; the full list — a link to the reference.
6. Help: where to ask, how to report a bug, the owner team.
7. License (a library or an open repository).

Optional, after these: features, architecture overview with a link to diagrams, contributing, changelog link, security contact.

## <a id="service"></a>Service README

Add for a service (a deployable application):

- What it owns: the domain, the data, the API — one paragraph, links to the API reference.
- Local run: dependencies (database, queue) and one command to start them (`docker compose up`, `make dev`).
- Configuration: environment variables in a table — name, required, default, meaning. Secrets — the name only, never a value.
- Tests: the command and how long it takes.
- Operations: links to runbooks, dashboards, alerts, the on-call rota.
- Dependencies: services it calls and services that call it.

## <a id="library"></a>Library README

Add for a library (a package other projects include):

- Install from the package registry with the exact package name: `npm install <package>`, `go get <module>`.
- Supported versions: language runtime, frameworks, OS.
- A minimal example that compiles or runs as written.
- The public API — a link to the generated reference.
- Versioning policy: SemVer, what counts as breaking, how long a major version is supported.
- Upgrade guides between major versions — links.

## <a id="keep"></a>Keep it short

- README is a readme type, not the whole manual. Over ~2 screens of detail — move it to `docs/` and link it.
- No stale badges or screenshots. A screenshot that shows an old UI misleads more than no screenshot.
- Commands in README run as written; check them by the `run` block (`checklist.md#run`).
