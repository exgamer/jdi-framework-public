# Task context from the code

Slot `task.context`: code facts of a technical task («Code» of Context in `tech-task.md` of the `product` direction, or a code section of any task form) — what a developer finds in the code before starting. Facts from the project, not a design: the architect decides how.

1. Build the map: `python3 {DF}/tools/map/map.py build <project>`, then `index` (`tools/map/README.md`).
2. Find the modules the task touches: `map.py show <project> <module>` by the task's nouns (entity, screen, report). Read only the found files' sections.
3. Write in the task's code part, one line each, paths from the project root:
   - Modules: `<path>` — what in it the task changes.
   - Entry points: routes, pages, consumers, commands the task adds or changes (`entries` of the map).
   - Data: tables and fields (`map.py show <project> tables`), events, external calls (`calls`) the task reads or writes.
   - Similar: an existing feature of the same kind to follow (a module, a screen).
   - Contract: an API, event or schema other services or clients use — «changes the contract» when the task changes it.
4. Not found in the code — write «new: <what>», not a guessed path.

- Each line — a fact a developer can open: a path, a route, a table. No estimate of effort here (`Estimate` of the form).
- No personal data and no secrets from the code or config (`core/principles.md#results-masked`).
