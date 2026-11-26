# Direction module "product"

Product documents by form: PRD, story, technical task, bug report, decomposition, estimate, prioritization, release, status, meeting, roadmap. `verify.py` checks the form; meaning — the critic and the reviewer.

- Connecting: `{"name": "product", "source": "{DF}/modules/product"}` in the `modules` list of the project's `.jdi/modules.json`, then `install.sh <project>` — installs `jdi-product-writer`.
- Chain (slot `chain`): `analyst` → `jdi-product-writer:program` → `critic:critic` → `review`.
- Forms — slot `product.results`, `results/README.md` (file → template); task readiness form for the core analyst — slot `task.ready` (`results/task.md`). Checklist — `checklist.md`, tags — `review-tags.md`.
- Project backlog — `backlog_source.py` (slot `backlog.source`): `task.md`, `tech-task.md` and `decomposition.md` become backlog rows at the end of the task (`approaches/process/role-chain.md#backlog`).
- Program check — `verify.py <root> <key>`: form — by file name in `docs/tasks/<key>/`; examples — one per form: `examples/prd.md`, `examples/task.md`, `examples/tech-task.md`, `examples/bug-report.md`, `examples/decomposition.md`, `examples/estimate.md`, `examples/prioritization.md`, `examples/release-notes.md`, `examples/status.md`, `examples/meeting.md`, `examples/roadmap.md`; `examples/prd-requirements.md` — task requirements for the threshold check.

| Form | What `verify.py` checks |
|---|---|
| `prd.md` | Problem (evidence, why now), goals with metric/baseline/target/window, guardrails, analytics, UX, NFR, risks, open questions; stories: criteria, MoSCoW, goal; IDs unique; thresholds from the spec or `(proposed)` |
| `task.md` | story: «As … I want … so that …», Requirements, criteria "given / when / then" or "condition → result" and a negative one, Scenario, Business rules, Roles & data, Mockups, Scope in/out, dependencies ready/not ready, Assumptions, Risks, Open questions (to whom, by when), Ready for refinement; missing — "task not ready"; one story, estimate ≤ `Max size`, research — in Dependencies; thresholds as in `prd.md` |
| `tech-task.md` | Context (story or why, code, adjacent), Contract lines when present, What to do, Tester note, Done when, Dependencies (blocked by, blocks); missing — "task not ready" |
| `bug-report.md` | severity from the scale, Description, Environment, Steps, Actual, Expected, Frequency, Source, Attachments; missing — "bug report not ready" |
| `decomposition.md` | epic header (Goal, Requirements, Scope, Affected parts, Success criteria, Dependencies & integrations, Risks; missing — "epic not ready"), result and criterion, size ≤ `Max size` (2d), `user` or `tech/research/refactor: reason`, dependencies without cycles |
| `estimate.md` | scale (`Scale`, default S/M/L/XL), the largest — split; `Estimated by` |
| `prioritization.md` | MoSCoW, `tech` names the risk removed, Must ≤ `Capacity` |
| `release-notes.md` | only done, no dependency on unfinished, user change, Config/Migrations/Rollback |
| `status.md` | Done, Next, Blockers (owner and due date), Deviations |
| `meeting.md` | decisions, tasks ready / not ready + what is missing, questions with an owner |
| `roadmap.md` | goal, period, stage not earlier than its dependency |

Request examples: `/jdi PRD for exporting reports to CSV`, `/jdi write task for CSV export of the monthly report`, `/jdi decompose epic "reports for accounting"`, `/jdi estimate the tasks from decomposition.md`, `/jdi release notes 1.4`.

**Levels.** Tracker tasks are cut by value (vertically: each gives the user a result); `/jdi` agent work — by layers (`plan.md`). Team estimate (story points, sizes) ≠ `/jdi` agent cost (`usage.md`): the team estimates, the model proposes.
