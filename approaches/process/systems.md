# Systems map and company infrastructure

What the project talks to and what the company runs on — kept between tasks, so the analyst, the architect and the impact map start from what is known instead of finding it again. Two layers, one module: `python3 {DF}/tools/systems/systems.py` (commands and columns — its header) is the only writer; roles and hands do not edit the files.

## Systems map of the project <a id="map"></a>

### Local systems of this machine <a id="local"></a>

Registered projects of one machine grouped into systems: a component — a registered project or a folder inside it,
with a role (e.g. a web client, a server, a worker); a link — `from` calls `to` over a channel, with a contract reference.
Kept in `systems.json` of the JDI state directory (not in git) by `systems.py local` (`install.sh --systems`):
`create`, `attach`, `link`; `unlink`, `detach` (with its links), `drop` — a mistake undone. `systems.py show <project>`
prints the project's links from its side (`out`, `in`, the words of the table below) after its rows — roles read the
local map there, not separately. Check the referenced contract before using a link in an impact assessment.

### Link a project by name <a id="link-by-name"></a>

Treat a request to link the current project to a named project as a system map
update. Resolve the name with `python3 {DF}/tools/systems/systems.py local resolve "<name>"`.
Use an unambiguous exact match. If there are multiple matches, ask which path
the user means. If there is no match, ask for the project path. Confirm a partial
match before writing.

Read the current and target maps with `systems.py local show --project <root>`.
Reuse the existing link when it already describes the relationship. Use an existing
system and component IDs when they fit. For a new system, use
the product name as its ID. Inspect API clients, routing, or the existing system
map to determine the component roles, direction and channel. If these cannot
be determined, ask for the missing detail. The user asking to link the projects
authorizes the local update. Run `create`, `attach` where needed, and `link`,
using the same script, then show the saved direction and contract reference, when available.
A wrong link — `unlink`, not a second link. A project
with no JDI registration can be attached as a directory in its registered
workspace. Leave project documents to their own review process.

`docs/systems.md` — a project doc, committed with the task's files (the team shares it), in any direction: a project without code has systems too (a CRM, a payment provider, a data source). One row — one link: the other system, the direction (`out` we call it, `in` it calls us, `publish`, `consume`, `data` — shared tables, cache, files), the contract (method and path, event or queue, table), why, the source of the row. Names only — no hosts, addresses, credentials, personal data: the file is committed (`add` and `set` refuse a URL, an IP, a host with a port, an internal domain, a secret assignment).

```
bad:  | S3 | billing | out | https://billing.int.corp:8443/v1/charges, token in BILLING_TOKEN | … |
good: | S3 | billing | out | POST /v1/charges | charge a finished parking session | file:docs/billing-api.yaml | … |
```

Filling — always a plan first, the write on the user's «yes» (a wrong row misleads every later task):
- **A file or a folder the user gives** (a schema, an API description, an export, documents): `systems.py scan <project root> <path>` — the files new or changed since the last summary, up to its limit; read them, propose rows (`--source file:<path>` or `folder:<path>`), on «yes» — `add`, then `seen <project root> <path> <the files read>` — the next `scan` lists the rest (a folder over the limit — part by part; `seen` without files — the whole source). Next time the same path — only what changed.
- **Text from the user** — rows with `--source user`, shown before the write.
- **The code** — `systems.py from-map <project root>` (outbound calls of the project map, one row per system): the plan to the user, `--apply` on «yes»; a repeat updates its own rows.
- **A task** — Phase 7 of `/jdi` (`role-chain.md#systems`): links of `design.md` «Impact» and «Contracts» not in the map — proposed rows (`--source design:<key>`).

Reading — `systems.py show <project root> --grep "<2–4 words of the task>"` (a row with any of them): the rows go into the brief as «Known systems». A row is a lead, not proof: the impact map still searches the code (`impact-analysis.md`); an `in`, `publish` or `data` row names a known consumer of the contract (`out` and `consume` — a provider) — the compatibility question names it instead of «consumers unknown».

## System context of an audit <a id="context"></a>

A system audit (`/jdi-audit`) knows the whole system: components, links with their channel and auth, business invariants, personal data, open findings. A finished run writes a snapshot into its workspace `system/` (`audit.py context`, also after the report): `context.json` — not secret (a link's reason masked); `findings.json` — open findings, restricted. The projects add events to `system/changes/`; the current context is the snapshot plus the events. Files and fields — `tools/systems/context.py`. They stay in the workspace, never in a product repository: copies diverge, and findings are vulnerabilities.

- **Link** — once per machine and project: `systems.py link-audit <project root> <workspace>` (the component — by the project's `origin`, else `--component`). The link is personal (`.jdi/settings.local.json`). It also sets the git hooks `post-commit` and `post-merge`; `install.sh` sets them again. No link — everything works as before.
- **Read** — `systems.py show` prints the block «System context» after the map rows: this component, freshness, its open findings (urgent — always; the rest — by `--grep`, else counted; a finding already in the project backlog — with its row; closed since the audit — counted), clashes of branches, then the branches in work, its links, the invariants, its personal data. The line limit cuts links, never findings or clashes.
- **Freshness** — the pinned commit vs HEAD: «N commit(s) since»; HEAD not after it or the commit not in the clone — the context may not match the code: say so with the block. Links changed since the audit — the invariants may be stale: offer a light audit `/jdi-audit --context`.
- **Update** — by script, no agents, any runtime; each update is a new event file, so parallel work does not conflict:
  - the git hook — in the background after each commit and merge: the component's calls and routes from its project map; never blocks the commit; a failure — a line in the block; a hook of its own or a hooks folder outside `.git` (`core.hooksPath`) — not touched, the line to add is printed; a `git worktree` copy uses the main worktree's link;
  - the end of a task — `role-chain.md#systems`, «End»;
  - an event of the component's main branch is state; another branch — «in work», compared with its merge base, until merged — also by a rebase or a squash (a task with uncommitted edits — once a later local commit of its branch is); two branches changing one call or route — a WARNING to both; a branch deleted unmerged — ignored;
  - a new audit snapshot folds the events its commits contain.
- **Who uses it** (the block is a lead, the code is the truth):
  - analyst — links and invariants as constraints; an urgent finding in the task's zone — a question to the user: take it into the task or not;
  - architect — «Impact» names each link of the component the change touches;
  - security engineer — a threat for each touched link with auth `open`, verdict `risk` or `bad`, or a broken invariant;
  - QA — a case for each invariant the task's scenarios can break (its data or its component in `broken_in`);
  - reviewer — a finding when the change repeats an open finding (same tag, same place) or breaks an inbound link (its route removed, renamed or protected differently) without a contract decision in `design.md`.
- **Map rows** — `systems.py from-audit <project root>`: rows for the component's calls (`out`, `in`, source `audit:<run>`); the plan to the user, `--apply` on «yes».

## Company infrastructure <a id="infra"></a>

Environments, CI/CD, registries, databases, brokers, networks, deploy standards, monitoring — the same for every project of the company. The user names a folder (or a file) with its description once per machine: `systems.py infra-set <path>` — the path stays on this machine in the JDI local state folder (`JDI_HOME`, the machine registry `tools/data/jdi_machine.py`; the old `JDI_CONFIG_DIR` files move there on the first run and stay one release), never in a project. The summary roles read:
1. `systems.py infra-scan` — files new or changed since the last summary; read them (a large folder — in parts).
2. Write the summary — sections `##` in this order: Environments, CI/CD, Registries, Databases, Brokers, Network and access, Deploy standards, Monitoring, Constraints; a section with nothing — «none»; one fact per line; no secrets, tokens, passwords; at most the line limit of `systems.py` (`INFRA_LINES`).
3. `systems.py infra-write <file>` (checks the form, refuses otherwise), then `systems.py infra-seen`. Changed files later — `infra-scan` shows them: the summary again on those.

An organization module may carry the summary for the whole team — slot `org.infra` (`core/modules.md`); it wins over the machine summary; a file still holding template lines («- <…>») is skipped; its form — `systems.py infra-write --check <file>` (writes nothing). Reading — `systems.py infra-show <project root>`: the architect (rollout and operations, the environments a design targets), the security engineer (network zones, secret stores, what is reachable), the analyst (constraints a requirement must respect). No summary — the roles go without it, as before.

## Who asks <a id="ask"></a>

The user gives a file, a folder or text about the project's systems or the company's infrastructure — `/jdi` takes it as this procedure (`role-chain.md#route`), not as a task: the coordinator runs the commands, reads the sources, shows the proposed rows or the summary and writes on «yes».
