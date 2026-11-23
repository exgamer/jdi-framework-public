# ADR — architecture decision record

A short record of one architecture decision: the context, the decision, the consequences. The rule — `checklist.md#adr`; template — `results/adr.md`.

---

## <a id="when"></a>When to write one

- A decision that is hard to reverse or affects several teams or modules: a database, a protocol, a framework, a boundary between services, a data format, a security model.
- A decision people will ask "why" about later. Why: without the record, the next team repeats the discussion or undoes the decision by accident.
- Not for: a routine choice inside one module, a code style rule (it goes into the linter or the style guide).

## <a id="form"></a>Form

- One decision — one file: `docs/adr/NNNN-<short-title>.md`, numbers in order, never reused.
- Title — the decision as a phrase: "Use PostgreSQL for order storage", not "Database".
- **Status**: proposed, accepted, rejected, deprecated, superseded by ADR-NNNN. Plus the date.
- **Context and problem**, **Decision drivers**: the problem, the forces and constraints (load, team skills, deadlines, cost) — facts with numbers where known.
- **Considered options**: at least two real ones, each with pros and cons. "Do nothing" counts when it is real.
- **Decision outcome**: what is chosen, in active voice: "We use …". One paragraph.
- **Consequences**: what gets easier, what gets harder, new risks, follow-up work. Negative consequences too. **Confirmation**: how adherence is checked.
- Optional: decision makers, links to the discussion, the review date.
- Length — one to two pages. Longer — a design document, and the ADR links to it.
- A ready form — MADR (Markdown Architectural Decision Records): the template in `results/adr.md` follows its sections.

## <a id="life"></a>Life cycle

- An accepted ADR is not rewritten. Why: it records what was known at that time.
- A changed decision — a new ADR. The old one gets status "superseded by ADR-NNNN" and a link; this is the only edit allowed.
- Typos and broken links may be fixed.
- Keep an index: `docs/adr/README.md` — number, title, status — or generate it from the files.
- The ADR is reviewed in an MR like code. The MR that changes the architecture links its ADR.

## <a id="rfc"></a>RFC and design document

A proposal before a large change, discussed before the code. An ADR records the outcome.

- Write one for a change that crosses teams, adds a service or a public API, or costs more than a few weeks.
- Sections: problem and goals, non-goals, proposal, alternatives, risks and rollout, open questions, reviewers and a decision date.
- Review it in an MR or a doc with comments; the deadline and the decider are named. Why: an RFC without a decider never ends.
- The outcome — an ADR per key decision with a link to the RFC; the RFC gets status accepted or rejected and is not rewritten.
