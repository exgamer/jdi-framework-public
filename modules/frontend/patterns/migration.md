# Moving legacy code to the target structure

A project moving from a flat or legacy layout (`components/`, `utils/`, `store/`) to the target layers (`architecture/layers.md`). Legacy refactor — `approaches/process/legacy-refactor.md`. A tag's finding level — `review-tags.md`.

---

- **New code — only in the target structure.** A legacy folder is touched only when the task concerns that file.
- **A move is a move, not a rewrite:** the file is moved as a step without content changes, import updates — after it; when the project's git flow allows several commits per task — the move in its own commit (history and review stay readable: `git log --follow`).
- **Behavior does not change** during a move; a bug found — a separate task.
- Moved — no copy left in the old place; a re-export shim only while it has consumers, removed in the task that removes the last one.
- An emptied folder is deleted in the same task; empty layers, slices, segments are not created "for growth".
- Dead code (no imports — `knip`, `ts-prune` or the stack's tool) is deleted, not moved.
- Code that belongs to a higher layer by meaning is moved as is with a marker: `// TODO(layers:features): → features/<name>` — not reshaped in the same commit.
- The layer linter is turned on for the target structure from the start; legacy folders are outside its boundaries until moved — shims there hide violations, so a domain task checks and removes its own shim.
