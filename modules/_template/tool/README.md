# Tool module template

Stub of a `kind: "tool"` module (`core/modules.md`, «Tool module»): a capability any task, direction or module may use — a program and its rules (samples — modules `pdf`, `report`). `modules/_*` directories are templates, not modules: checks and `slots.py` do not load them.

How to make a module for your tool:

1. `python3 tools/modules/new.py tool <name> --title <label>` (or copy the folder and rename it); the template slot `tool.main` becomes `<name>.main` — rename it to what it gives (`pdf.render`, `report.base`).
2. **Mandatory:** at least one declared slot (`declares`, named `<name>.<what>`) filled — the template's `main.md`; its `missing` — what a role does without the module. A program — next to its slot file, with a proof of its checks (a framework module — by the framework's maintenance rules).
3. Connect by a line in the project's `.jdi/modules.json` (the installer — `--extras <name>`) or by `requires` of a module that stands on it.
4. Check: `python3 tools/modules/check.py`, readiness — `python3 tools/modules/ready.py modules/<name>`.
