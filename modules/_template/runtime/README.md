# Runtime module template

Stub of a `kind: "runtime"` module (`core/modules.md`, «Module»): how core role operations (separate context, background, restart with resume, stops) are done in your runtime. `modules/_*` directories are templates, not modules: checks and `slots.py` do not load them.

How to make a module for your runtime:

1. `python3 tools/modules/new.py runtime <name> --title <label>` (or copy the folder and rename it); the same name — in `name`.
2. **Mandatory:** `runtime.ops` (`ops.md`) — one row per operation; unavailable — the fallback column. **Optional:** `runtime.install` (hooks, stops, role wrappers), `runtime.roles` (folders the runtime reads role copies from), `runtime.context`, `runtime.usage`, `runtime.request`, `runtime.launch` (a session in another folder — `/jdi-parallel`), `runtime.session-state` (is a session alive, busy or waiting in a folder — `/jdi-parallel` `watch` and `restart`), `runtime.session-self` (the calling session — `watch` takes over a watch of a finished session), `mcp.servers` — the slot table in `core/modules.md`; samples — modules `claude-code`, `opencode`.
3. Connect by a line in the project's `.jdi/modules.json`; `default: true` — only for the framework's default runtime.
4. Check: `python3 tools/modules/check.py`, readiness — `python3 tools/modules/ready.py modules/<name>`.
