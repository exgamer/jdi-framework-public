# Code navigation: IDE, otherwise grep

Goal — read less code in full. With a navigation module (slot `nav.code`, `core/contract.md`) and the IDE available, some questions are answered via its index without reading files. Otherwise — grep and reading files. Both modes are equal in result: the IDE saves context but cancels no check.

## Choosing the mode

Each agent decides on its first code access:

1. The slot table (from the brief; not in the brief — `python3 {DF}/tools/modules/slots.py --project <project root>`) has `nav.code` → mode by it (`nav.code#mode`): IDE available — **IDE mode**, otherwise **grep mode** until the end of the task. Do not re-ask or retry.
2. No slot → **grep mode**.
3. The IDE errors mid-task or answers clearly incompletely (did not find a symbol visible in the file) → grep mode until the end of the task.
4. In the result, one line: `navigation: IDE` or `navigation: grep (<reason>)`.

Checking IDE access at startup and offering to enable it — `nav.code#startup`: done by whoever talks to the user — the coordinator (`role-chain.md`, "Code navigation") or a role launched directly; not a subagent; it does not stop work. No slot — no check. Which questions go via the IDE and with which tools — `nav.code#tools`. IDE and other MCP server tools — read and analysis only: code edits — `Edit`, commands — `Bash`, DB — `core/principles.md`, "Database actions"; forbidden IDE tools — `nav.code#forbidden`.

**A whole file — only for its implementation.** Where declared, what signature, what it throws, what it implements — the IDE index and reading by lines (`Read` with `offset`/`limit`); the whole file — when the whole logic is needed (a legacy method being moved, editing your own file). The agent's result states the number of files read in full.

## Project map <a id="project-map"></a>

An index of the project's modules built by a script from code: a module per line (purpose, main types, entry points, layers) and a module section on request (files by layer, types and methods, interface implementations, routes → handlers, commands, consumers, migrations, links between modules). `/jdi` builds it once in Phase 0; run separately — `index` builds it itself. No `map.build` slot — no map, work as before (Grep/Read). A web client — its modules too (the frontend direction's part: FSD slices or a framework's domain folders, routes, stores, outbound calls).

```
python3 {DF}/tools/map/map.py index <project root>                 # index, up to 60 lines
python3 {DF}/tools/map/map.py show <project root> <module|file>     # section, up to 150 lines
python3 {DF}/tools/map/map.py show <project root> tables|env        # tables with columns (migrations), env variable names
python3 {DF}/tools/map/map.py show <project root> calls             # outbound HTTP calls: method, path, address variable, credentials sent
python3 {DF}/tools/map/system.py build --repo ID=PATH …             # several repositories of one system: calls → services, auth on edges
python3 {DF}/tools/c4/c4.py c2 .jdi/system/system.json               # C4 containers in Mermaid; c3 <project root> — components
```

- **Analyst** — the index: where similar functionality is. **Architect** — the index and sections of affected modules: impact candidates (`impact-analysis.md`, "How to collect"). **Security engineer** in `audit` — the index for the perimeter. **Developer** — the section of their module when the brief's file list is not enough. **Reviewer** — sections for checks beyond the diff.
- The map is a hint: re-read what it finds in the file before concluding. Out of date — the script rebuilds it. String links and all usages are invisible to the map — grep them, as before (below).

## Always grep

- **Who calls a method / all usages of a symbol.** Usages are found by grep on the name and FQCN/interface, as in `impact-analysis.md`: the IDE index does not find them for Go and PHP (`nav.code#tools`).
- **String links** — no index sees them: DI bindings (`definitions.php`, `*_factory.go`), route and permission names, event/queue names, enum and status literals, cache keys, columns in raw SQL, config (`impact-analysis.md`, "Implicit").
- SDK references — grep, as before (slot `sdk.reference`; `skills/jdi-code`, Step "What the SDK already has").

## Large output <a id="large-output"></a>

A long log or a search over the whole project — the squeeze script first (`{DF}/tools/guard/squeeze.py`; Bash output — by the runtime hook); still large — a helper agent only on `python3 {DF}/tools/models/models.py delegate --role <role> --tokens <N> --project <project root>` → `delegate <model>`, `self` — yourself (`models.md#helper`).
