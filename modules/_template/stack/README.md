# Stack module template

Stub of a `kind: "stack"` module (`core/modules.md`, «Module»): a language, framework or SDK. Without a module a project works at the "no stack module" level (`core/contract.md`, «No stack module»); create a module when the stack repeats and there is a reference example. `modules/_*` directories are templates, not modules: checks and `slots.py` do not load them.

How to make a module for your stack:

1. `python3 tools/modules/new.py stack <name> --requires <direction>` (an own project module — `--path <folder> --project <root>`), or copy the folder and rename it (`python`, `node`); the same name — in `name`, your description — in `description`, the project sign — in `detect`, the direction — in `requires` (`"requires": ["backend"]`).
2. **Mandatory:** checklist (`checklist`, `checklist.md`) and structure (`structure`, `structure.md`). **For the basic level:** tags (`review.tags`) and reference example (`example`); for the full one — analyzers (`lint`), module self-check (`module.selfcheck`), A/B task (`ab.task`) — `core/modules.md`, «Stack module level». Check commands — `verify.commands`, failure lines — `verify.failures`; project map — `map.build` (part schema — `tools/map/README.md`).
3. In `ab` keep the files that affect code writing (`code`) and review findings (`review`).
4. Put the module into the framework's `modules/` and check: `python3 tools/modules/check.py`; what is left to fill — `python3 tools/modules/ready.py <folder>`.
