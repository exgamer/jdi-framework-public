# Systems map and company infrastructure

What the project talks to and what the company runs on — kept between tasks, so the analyst, the architect and the impact map start from what is known instead of finding it again. Two layers, one module: `python3 {DF}/tools/systems/systems.py` (commands and columns — its header) is the only writer; roles and hands do not edit the files.

## Systems map of the project <a id="map"></a>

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

## Company infrastructure <a id="infra"></a>

Environments, CI/CD, registries, databases, brokers, networks, deploy standards, monitoring — the same for every project of the company. The user names a folder (or a file) with its description once per machine: `systems.py infra-set <path>` — the path stays on this machine (`JDI_CONFIG_DIR`), never in a project. The summary roles read:
1. `systems.py infra-scan` — files new or changed since the last summary; read them (a large folder — in parts).
2. Write the summary — sections `##` in this order: Environments, CI/CD, Registries, Databases, Brokers, Network and access, Deploy standards, Monitoring, Constraints; a section with nothing — «none»; one fact per line; no secrets, tokens, passwords; at most the line limit of `systems.py` (`INFRA_LINES`).
3. `systems.py infra-write <file>` (checks the form, refuses otherwise), then `systems.py infra-seen`. Changed files later — `infra-scan` shows them: the summary again on those.

An organization module may carry the summary for the whole team — slot `org.infra` (`core/modules.md`); it wins over the machine summary; a file still holding template lines («- <…>») is skipped; its form — `systems.py infra-write --check <file>` (writes nothing). Reading — `systems.py infra-show <project root>`: the architect (rollout and operations, the environments a design targets), the security engineer (network zones, secret stores, what is reachable), the analyst (constraints a requirement must respect). No summary — the roles go without it, as before.

## Who asks <a id="ask"></a>

The user gives a file, a folder or text about the project's systems or the company's infrastructure — `/jdi` takes it as this procedure (`role-chain.md#route`), not as a task: the coordinator runs the commands, reads the sources, shows the proposed rows or the summary and writes on «yes».
