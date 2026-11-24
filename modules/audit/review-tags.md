# Tag catalog of the "system audit" direction

Tags only the audit gives — git history over the whole repository and the audit's result; a component's code findings take the tags of its own chain's catalogs.

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `code-hotspot` | [WARNING] | A code file changed often and complex at once (churn × complexity in the top decile of the repository's history) — the riskiest place to change: cover with tests and split before new work there | `system-audit.md#hotspots` |
| `single-owner-module` | [INFO] | One author made ≥ 90 % of a module's commits over the history window — knowledge in one head: a second owner, review by others, a module description | `system-audit.md#hotspots` |
| `audit-claim-unsupported` | [ERROR] | A number or a claim of the main part (verdict, risk, light, plan) that no finding, table or script output of the run supports | `checklist.md`, «evidence» |
| `audit-state-unpinned` | [ERROR] | A finding or a diagram without the commit it was checked on, or of a commit other than the pinned one | `checklist.md`, «pinned» |
| `audit-triage-wrong` | [WARNING] | A finding in a bucket its rule does not give, without the coordinator's reason | `checklist.md`, «triage» |
