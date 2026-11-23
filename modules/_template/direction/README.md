# Direction module template

Stub of a `kind: "direction"` module (`core/modules.md`, «Direction module»): what all tasks of one work area share (server, client, market analysis, a book), but not tasks of any area. `modules/_*` directories are templates, not modules: checks and `slots.py` do not load them.

How to make a module for your direction:

1. `python3 tools/modules/new.py direction <name> --title <label>` (an own project module — `--path <folder> --project <root>`), or copy the folder and rename it (`frontend`, `market`); the same name — in `name`, your description — in `description`.
2. **Mandatory:** reviewer checklist (`checklist`, stub `checklist.md`) — what to check in any result of the area; finding tags (`review.tags`, `review-tags.md`). **Optional:** security measures (`security`, `security.md`), own slots — in `declares` (kind, assembly, what is in the slot, what to do without it; name — not a core slot). Example — `area.result`, result forms (`result.md`). Task chain (`chain`: `role` or `role:level` — `program`, `critic`, `none`; no slot — the `/jdi` chain) and own roles (`roles`: `skills/<name>/` with `SKILL.md`, `agents/<name>.md`; a chain role has an agent) — `core/modules.md`, «Direction module»; verification by program — `verify.commands` and failure lines `verify.failures`. **From the core by default** (not repeated): task process, questions in one list, gates, independent check, stops before action, rules evolution.
3. A stack or tool of the area puts the direction in `requires` (`"requires": ["area"]`); an area without a stack is connected by a line in the project's `.jdi/modules.json`.
4. In `ab` keep the files that affect the result (`code`) and check findings (`review`).
5. Put the module into the framework's `modules/` and check: `python3 tools/modules/check.py`; what is left to fill — `python3 tools/modules/ready.py <folder>`.
