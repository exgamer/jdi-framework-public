# idea

Code navigation module: roles find declarations, signatures and call forms via the IntelliJ IDEA index (MCP server `idea`) instead of reading files. Slot `nav.code` (`core/modules.md`) — `navigation.md`: IDE availability, startup check and offer to enable, tools per question, what not to do through the IDE. Slot `mcp.servers` — `mcp.json`: the server address for runtimes that install it themselves. Shared parts (when grep, what is always grep, whole file only for the implementation) — core, `approaches/process/code-navigation.md`.

Connected by default (`default: true`): IDEA not open — the role switches to grep itself per `navigation.md`, «IDE mode».

## Setup

In IDEA: **Settings → Tools → MCP Server → Enable MCP Server** (default port `64342`). Keep the project open in IDEA and start the runtime after it. The server name is `idea` in every runtime: tool names are built from it.

| runtime | connect | allow the four read-only tools | check |
|---|---|---|---|
| Claude Code | `claude mcp add --transport http --scope user idea http://127.0.0.1:64342/stream`; remove — `claude mcp remove idea --scope user` | `~/.claude/settings.json`, `permissions.allow`: `mcp__idea__search_symbol`, `mcp__idea__get_symbol_info`, `mcp__idea__search_structural`, `mcp__idea__lint_files`; `jdi-*` agents get only these | `/mcp` — `idea` connected; otherwise reconnect |
| opencode | `install.sh <project>` with `idea` in the project list writes `mcp.idea` (`type: remote`, address from `mcp.json`) into `<project>/.opencode/opencode.json`; uninstall removes it | nothing to add; every agent sees all `idea_*` tools; `jdi-*` agents may call only the four read-only ones — stop `ide-other-tools` (`guard.json`) | `opencode mcp list` — `idea` connected |

Another port — change it in the command (Claude Code) or in `mcp.json` before `install.sh` (opencode). Each agent's result has `navigation: IDE` or `navigation: grep (<reason>)`.
