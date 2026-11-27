# System concept

Slot `architecture` (topic `concept`) — the architect's `concept` mode: the step `architect:concept` of slot `chain.system-step` in a chain without `code`, when the analyst wrote `Subject: system` (`approaches/process/role-chain.md#system-step`). Goal — weigh technical options for a future system before a document, analysis or ADR is written on it; not a plan for code.

## `design.md` of the mode

The line `Mode: concept` under the title; the headings — verbatim, in English or their Russian forms (`Режим: concept`, `## Границы и модули` — `tools/lang/terms.py`; other ones are rejected by `result.py`). The first four are mandatory.

- **Boundaries and modules** — what is inside the system and what is outside; modules by business capability (`modularity.md`), who owns each.
- **Entities and ownership** — the key entities, which module is the source of truth for each, who only reads a copy; no columns or types.
- **Contracts** — what the system exchanges with others: sync call or event, direction, who is the consumer, idempotency, versioning, what happens when the other side is down (`contracts.md`).
- **ADR candidates** — each decision that is costly to change later: options with pros and cons, a recommendation; they go into the shared question list of Phase 2. None — the line «none» under the heading.
- **Constraints** — in numbers: volume, peak load, latency, offline work, data retention, regulation.
- **C4 diagrams** — levels 1–2 (context, containers) in Mermaid; only what the text names.
- **Parts** — when `requirements.md` lists Parts or the system falls into pieces each a task by itself: the table, order and what runs at the same time (`{DF}/approaches/process/planning.md`, «Parts»). Phase 7 imports the concept and its parts into the project backlog (`backlog.py import`, slot `backlog.source` — `backlog_source.py` of this module; `approaches/process/role-chain.md#backlog`): a part — a row under the concept, «Needs» — its dependencies.
- **Open questions** — gaps with options and a recommendation. A new service and its template — under «Boundaries and modules» and an ADR candidate, not a separate section.

Not in this mode: `plan.md`, the impact map, a DB schema, files and layers — they come in `feature`. A later `feature` architect of the same system refines this `design.md` in place, not rewrites it; with its `plan.md` the design is checked as a `feature` one.

```markdown
# Design — warehouse-sync

Mode: concept

## Entities and ownership
- Stock balance — owner: warehouse module; the shop reads a copy by the `StockChanged` event, does not write it.
```
