# Design patterns: where they fit

Any development. A guide «pattern → where it fits → where not → layer», consistent with `core/decisions.md` (O-25, O-26, O-27) and `../architecture/modularity.md`, «Where interfaces, where scenario». A web client's own patterns (container and presentational components, hooks or composables, providers) — slot `architecture` (`web-layers`); not repeated here.

---

## <a id="why-not"></a>Why business logic gets no own abstractions

- Business scenarios change independently. A shared abstraction over them (a strategy, a builder, a skeleton, an engine with hooks) couples them: one change breaks the others. Repetition is cheaper than the wrong abstraction (O-25). Explicit states and transitions are not such an abstraction — they are the entity's rules (O-26).
- An agent tends to build abstractions early, "for the future". Here an abstraction comes only from a real boundary (storage, external system, platform) or real repeated technical mechanics (O-27), never from a guess.

## <a id="guide"></a>Guide

| Pattern | Fits | Does not fit | Layer |
|---|---|---|---|
| **Adapter / Port** | external systems and the platform: time, ids, files, network (`external-calls.md#adapter`) | wrapping own business code | port — consumer; adapter — edge |
| **Repository** | storage access: build and run a query, map the result | business decisions, calling other services (server — slot `architecture` (`layers`), «Layer rules shared by stacks») | edge (infrastructure) |
| **Factory** | composing dependencies at the composition root; creating an entity with its validation | a factory "for the future" with one product | composition root; entity |
| **Builder** | base technical functionality: a query builder, an HTTP request builder, a message or document builder — a component of the edge or the SDK; test data builders (`testing.md#test-data`) | **forbidden** in business logic: a scenario does not assemble its steps or its entity through an own builder — a constructor or factory with validation creates the entity, the scenario is calls in order; an object a plain constructor makes | edge, SDK; tests |
| **Decorator / Middleware** | cross-cutting concerns around a port: logging, retries, cache, metrics, tracing | business rules | edge, around a port |
| **Strategy** | technical variants behind one port, chosen by config: payment providers, notification channels | **forbidden** for branching business scenarios: each scenario or transition — its own method or Command (O-25) | edge (infrastructure) |
| **State machine** | **required as the form of states** in the entity; a ready engine — only in the cases of `#state-machine` | **forbidden:** an own engine with hooks over business scenarios (`#state-machine`) | entity; client flow; orchestration |
| **Observer / domain events** | reactions of other modules to a fact; on the server — through the outbox (slot `patterns` (`outbox`)) | chaining steps of one scenario: the steps are calls in order | scenario publishes, other modules react |
| **Circuit breaker, bulkhead** | external calls under load (`external-calls.md#resilience`) | calls inside the process | edge |
| **Saga** | a process across services with compensations | inside one service and one transaction — use the transaction | across services |
| **Null Object, Specification** | rarely, with a reason in the code | by default | domain or edge |
| **Singleton, Service Locator** | not used as global state: dependencies only through the composition root (`../architecture/modularity.md#no-global-state`); a singleton lifetime in the DI container for a dependency without request state — allowed | — | — |
| **Template Method / shared scenario skeleton** | not used in business code (O-25); repeated infrastructure handlers — `core/style.md`, «Technical mechanics — as a component» | — | — |

## <a id="state-machine"></a>State machine

- Required: explicit states and allowed transitions in entity or model methods plus a conditional write (O-26). Each transition — its own scenario (Command).
- A ready engine (a library) — by the architect's decision in `design.md`, only for:
  - a workflow configured as data: statuses and transitions are user records (server: slot `architecture` (`entity`), «State transition»);
  - a complex client flow: a multi-step wizard, an upload with retries, a payment screen — many states, guards, parallel branches;
  - a long process across services (orchestration).
- The engine only decides whether a transition is allowed. Side effects stay explicit: a Command on the server, an effect on the client.
- Forbidden: an own engine with hooks (`onEnter`, `onTransition`) over ordinary business scenarios. Why: the business steps hide in hooks and configuration, a config change silently sends a letter or a charge, transactions and outbox do not fit callbacks.
