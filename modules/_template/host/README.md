# Hosting module template

Stub of a `kind: "host"` module (`core/modules.md`, «Hosting module»): how roles get an MR (on GitHub — PR) and its threads, reply in a thread and open the task's MR on your hosting. `modules/_*` directories are templates, not modules: checks and `slots.py` do not load them.

How to make a module for your hosting:

1. `python3 tools/modules/new.py host <name>` (an own project module — `--path <folder> --project <root>`), or copy the folder and rename it after the hosting (`github`, `gitea`); the same name — in the manifest's `name`, your description — in `description`.
2. Fill `host.md` — one anchor per operation, each optional: no slot — the role follows the "no slot" column of the contract's «Slots» table; delete an unneeded section with its line in `slots`.
   - `#mr` — number from the link and the command giving the core MR fields: source and target branches, author, last commit, link, title;
   - `#threads` — command to fetch threads and a table "core thread field → hosting field" (fields — `approaches/process/mr-threads.md`, «Thread»);
   - `#reply` — command to reply in a thread;
   - `#open` — command to open the task's MR as a draft (branches, title, description) and get its link.

   Optional — stops `guard.json` (slot `guard`, `core/modules.md`, «Stops file»): hosting write commands (reply, approve, merge) — `ask`, resolving someone else's thread — `deny`; sample — `modules/gitlab/guard.json`.
3. Signs in `detect` — a file in the project root, optionally with a substring (`.git/config` with the hosting domain); a custom domain without a sign and a project with an already written list — a line in the project's `.jdi/modules.json` (no list — first `slots.py --project <project root> --write`).
4. Put the module into the framework's `modules/` (copy or symlink) and check: `python3 tools/modules/check.py`; what is left to fill — `python3 tools/modules/ready.py <folder>`.
