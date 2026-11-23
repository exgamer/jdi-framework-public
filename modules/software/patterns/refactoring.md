# Everyday refactoring

Small structure changes inside a task, any development. A large legacy rewrite or a move between stacks — a task mode with its own process: `approaches/process/legacy-refactor.md`, `approaches/process/stack-migration.md`. Scope of a task — `core/principles.md`, «Change only what the task requires».

---

## <a id="pin-first"></a>Pin the behaviour first

- Before a refactor, a test pins the current behaviour of the code you change: its result for the main path and the error branches. No such test — write it first and see it pass on the old code. Why: without it "nothing changed" is a guess.
- A refactor changes no test assertion. An assertion that has to change — that is a behaviour change, not a refactor.

## <a id="separate"></a>Refactor and behaviour change apart

- A refactor and a behaviour change are separate tasks or at least separate commits: first make the change easy, then make the change. Why: a reviewer checks "same behaviour" and "right new behaviour" in different ways.
- Small steps: rename, extract, move, inline — one at a time, build and tests green after each.

## <a id="scope"></a>Boy-scout rule — inside the task's changed code only

- Clean up only code the task already changes (the changed function or block in the task's files), and only the smell that blocks or hurts the change. The rest of the file and code outside the task's files are not changed (`core/principles.md`, «Change only what the task requires»; `scope-creep`).
- A smell found outside the task — a line in the result, or a `rules-log.md` row when it is about a rule (`core/rules-evolution.md`, «Task deviation log»). Code without tests outside the task — only that note, no refactor.

## <a id="smells"></a>Smells worth a step

| Smell | Step |
|---|---|
| **Long function** (limit — `core/style.md`, «Code form») | extract named steps; early exit instead of nesting |
| **Large class or file** (same place) | split by responsibility: one reason to change per unit |
| **Duplicated technical mechanics** (parsing, mapping, retries, formatting) | one helper or component (`core/style.md`, «Repeated handling — one helper», «Technical mechanics — as a component») |
| **Flag argument** (`save(x, true)`) | two functions with clear names, or an enum |
| **Primitive obsession** (money as float, ids and statuses as bare strings) | a value object or an enum (`core/style.md`, «Domain values») |
| **Message chain** (`a.b().c().d()`) | ask the nearest object; pass what is needed as an argument |
| **Dead code** found nearby | named in the result, deleted only by a task after a usage search (`core/principles.md`, «Change only what the task requires») |

- Repetition of business scenarios is not a smell: similar scenarios stay separate (`core/style.md`, «Code form», O-25).
- No new abstraction "for the future" during a refactor (slot `architecture` (`modularity`), «Where interfaces, where scenario»).
