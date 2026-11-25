# Third-party dependencies

Libraries, packages, SDKs and modules of any development — server, client, mobile app, CLI. A third-party script on a web page — the web client's slot `security`, «Third-party code». The level of `dependency-risk` — `approaches/process/security.md`, «Security tag catalog».

---

## <a id="need"></a>Add only on need

- First the standard library, then a dependency the project already has, then own code of a few lines. A new dependency — only when these do not fit.
- A new dependency is the user's decision before code (`approaches/process/planning.md`, «Approval before code», «New technology»); the add command is a stop that asks for "yes".
- One library per job: no second HTTP client, date library, logger or test framework next to the one the project uses; a test runner — one per level (one for unit, one for end-to-end) (`dependency-duplicated`).
- A direct dependency nothing uses any more — removed with the lockfile update (`dependency-unused`).

## <a id="check"></a>Check before adding

- Maintained: recent releases, issues answered, not archived.
- No known vulnerabilities in the chosen version (the ecosystem's audit tool).
- <a id="license"></a>License compatible with the project. A strong copyleft license (GPL, AGPL, SSPL, EUPL… — `../licenses.json`) in a closed product — a question to the user (`dependency-license-copyleft`, checked by `tools/deps/licenses.py`). A weak copyleft one (LGPL, MPL) — check its linking and modification terms; no tag.
- The exact name, copied from the official source: a near-name of a popular package is a typosquatting risk.
- Weight: what it pulls in transitively; in a client bundle or an app package — its size.
- Violation — tag `dependency-risk`; a strong copyleft license — `dependency-license-copyleft`.

## <a id="lockfile"></a>Pinned versions

- The lockfile (`go.sum`, `composer.lock`, `package-lock.json`, `pnpm-lock.yaml`, `Podfile.lock`, Gradle lock) is committed and kept in sync with the manifest (`dependency-risk`).
- Installs in CI and builds use the lockfile only (`npm ci`, `pnpm install --frozen-lockfile`, `composer install`), not a fresh resolve.
- A version range that floats to a new major is not accepted.
- Internal packages resolve only from the private registry (scope or namespace bound to it, no public fallback), and CI installs without lifecycle scripts or with an allowlist — tags `dependency-confusion`, `install-scripts-unrestricted`, measures — `approaches/process/security.md`, «Dependencies and registries».

## <a id="updates"></a>Updates

- Updates are regular and small: one dependency per change, its changelog read, tests green. An update bot may group patch updates of one ecosystem into one change (tests green, each package's changelog linked in it); minor and major — each its own change, not grouped (delivery form — the devops direction, «Supply chain»).
- A major version — its own task with the breaking changes listed.
- A security fix in a dependency — not postponed to the next regular update.
- A dependency audit runs in CI.
- Review shows direct dependencies behind (`approaches/process/review.md#deps-fresh`); the update itself — a separate task on the user's «yes».

## <a id="wrap"></a>Wrap where it spreads

- A heavy third-party API used in many places (a payment SDK, a map, an analytics client) — behind an own interface at the edge (slot `architecture` (`modularity`), «Where interfaces, where scenario»). Why: a replacement or a major update then changes one adapter, not the whole code.
- A small utility used in one place — no wrapper (no abstraction "for the future").
