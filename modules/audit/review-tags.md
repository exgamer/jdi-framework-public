# Tag catalog of the "system audit" direction

Tags only the audit gives — git history over the whole repository, the check against the project's decisions and the audit's result; a component's code findings take the tags of its own chain's catalogs.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `code-hotspot` | [WARNING] | A code file changed often and complex at once (churn × complexity in the top decile of the repository's history) — the riskiest place to change: cover with tests and split before new work there | `system-audit.md#hotspots` |
| `single-owner-module` | [INFO] | One author made ≥ 90 % of a module's commits over the history window — knowledge in one head: a second owner, review by others, a module description | `system-audit.md#hotspots` |
| `audit-claim-unsupported` | [ERROR] | A number or a claim of the main part (verdict, risk, light, plan) that no finding, table or script output of the run supports | `checklist.md`, «evidence» |
| `audit-state-unpinned` | [ERROR] | A finding or a diagram without the commit it was checked on, or of a commit other than the pinned one | `checklist.md`, «pinned» |
| `audit-triage-wrong` | [WARNING] | A finding in a bucket its rule does not give, without the coordinator's reason | `checklist.md`, «triage» |
| `decision-violated` | [ERROR] / [WARNING] | The code or its deployment departs from an accepted project decision (ADR): the stack, the deployment unit, the data owner (a DB schema per module), the id type, the integration path — [ERROR] when it breaks a boundary other parts rely on (another stack, a shared schema, a call around the gateway); [WARNING] — a local departure (one module, one table) | `system-audit.md#decisions` |
| `decision-outdated` | [INFO] | The code departs from an accepted decision everywhere in its scope, the same way, and the departing code is newer than the decision: a question to the team — update the record or plan the migration; one part departing while the others follow — `decision-violated` | `system-audit.md#decisions` |
