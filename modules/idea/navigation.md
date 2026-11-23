# Code navigation: IntelliJ IDEA via MCP

IDEA open with the MCP server `idea` — some code questions go through its index, without reading files. Tool names below are bare; in the runtime — with its prefix (`runtime.ops`, "MCP tools": Claude Code `mcp__idea__search_symbol`, opencode `idea_search_symbol`). General rules (what is always grep, a whole file only for the implementation, the line in the result) — core, `{DF}/approaches/process/code-navigation.md`; here — how to work through IDEA.

<a id="mode"></a>
## IDE mode

Each agent decides on its first access to code:

1. Server `idea` tools exist → call `search_symbol` with `projectPath` = the task project root (absolute path).
2. A response came → **IDE mode**.
3. No tools, a connection error, or a response that the project is not open ("Unable to determine the target project" or "`projectPath`=… doesn't correspond to any open project"; the response lists open ones) → **grep mode** until the end of the task. Do not ask again or retry.
4. The IDE mid-task answers with an error or clearly incomplete (did not find a symbol visible in the file) → grep mode until the end of the task.

<a id="startup"></a>
## Startup check and offer to enable

Done by whoever talks to the user: orchestrators `/jdi` and `/jdi-fix` (Phase 0) and code-reading roles run directly: `/jdi-code`, `/jdi-architect`, `/jdi-review`, `/jdi-mr`. Others (`/jdi-analyst`, `/jdi-qa`, `/jdi-security`) do not check at startup: IDE if available, else grep. Subagents do not ask — only choose the mode above.

Check — `search_symbol` with `projectPath` = the project root and any name from the project:

| Result | What to tell the user |
|---|---|
| a response came | one line: `navigation: IDE` |
| no server `idea` tools or a connection error | IDE unavailable, work goes through grep (more file reading). To enable: (1) IDEA → Settings → Tools → MCP Server → Enable MCP Server; (2) connect the server — per runtime, `{DF}/modules/idea/README.md`, «Setup»; (3) restart the runtime session or reconnect `idea` |
| the project is not open: "Unable to determine the target project" or "`projectPath`=… doesn't correspond to any open project" | the project is not open in IDEA (the response lists open ones): open `<project root>` in IDEA, nothing to reconnect |

The offer does not stop work: say it and continue on grep. In `/jdi` — an info line at the start of exploration and in the shared list, not a question; no recheck: enabled midway — agents choose IDE mode themselves (above).

<a id="tools"></a>
## What goes through the IDE

Checked on IDEA 2026.2.3: `search_symbol`, `get_symbol_info` — a PHP project and Go (reference example of module `go`); `search_structural`, `lint_files` — PHP; on a Go project not checked yet, grep mode for that question:

| Question | Tool | Instead of |
|---|---|---|
| Where a type/function/method is declared | `search_symbol` (`q` — name or part; `paths` — narrow) → file and start/end lines of the declaration | grep by name (also catches calls and strings) |
| Signature, what it implements, which exceptions it throws | `get_symbol_info` (`filePath`, `line`, `column` — from `search_symbol`) | reading the whole file |
| Body of one method/type | file read with `offset`/`limit` by lines from `search_symbol` | reading the whole file |
| Calls by code shape without comments and strings (PHP) | `search_structural` (`$s$->create($a$)`, `fileType: PHP`, `directoryToSearch`) | grep for `->create(` |
| Inspection errors and warnings in own files | `lint_files` (`min_severity: WARNING`) | — (an addition to the stack linter, not a replacement) |

The rule "an upper layer reads only interfaces and DTOs of the lower one" (`{DF}/approaches/process/subagent.md`) in IDE mode is `search_symbol` + `get_symbol_info`, without reading implementations.

`analyze_calls` does not work for Go and PHP (Java symbols only): usages — grep (core, «Always grep»). `search_structural` in PHP reduces noise but does not check the receiver type.

<a id="forbidden"></a>
## What not to do through the IDE

Only reading and analysis: `search_symbol`, `get_symbol_info`, `search_structural`, `lint_files`. Other `idea` tools (edits, terminal, runs, DB) bypass the task file list and the stops — denied to `jdi-*` agents by stop `ide-other-tools` (`guard.json`).
