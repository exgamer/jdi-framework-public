# Product forms

Slot `product.results`. Result — a file in `docs/tasks/<key>/` named as below; form — by the request. `verify.py` checks every form file present. Section and label names are parsed — do not rename.

| Task file | Template | Content |
|---|---|---|
| `prd.md` | `results/prd.md` | goals, out of scope, stories with priority and acceptance |
| `task.md` | `results/task.md` | story ready for refinement and development (also slot `task.ready`) |
| `tech-task.md` | `results/tech-task.md` | technical task: one performer, one sprint |
| `bug-report.md` | `results/bug-report.md` | bug report for the tracker, severity scale |
| `decomposition.md` | `results/decomposition.md` | epic header → tasks |
| `estimate.md` | `results/estimate.md` | estimate proposal per task |
| `prioritization.md` | `results/prioritization.md` | MoSCoW + capacity |
| `release-notes.md` | `results/release-notes.md` | done tasks, user change, config, migrations, rollback |
| `status.md` | `results/status.md` | done, next, blockers, deviations |
| `meeting.md` | `results/meeting.md` | decisions, task readiness, questions |
| `roadmap.md` | `results/roadmap.md` | stages, goals, periods, dependencies |

- <a id="form-text"></a>A form field — the point, the criterion and a link; per `core/principles.md#brevity`.
- <a id="form-none"></a>A list section may hold one item `- none`.
- <a id="form-size"></a>Size: `<n>d` (days) or `<n>h` (8h = 1d).
- <a id="form-period"></a>Period: `YYYY-MM`, `YYYY-MM-DD`, `YYYY-Qn` or `<start>..<end>`.
- <a id="form-deps"></a>Dependencies: ids from the same table, comma-separated, or `—`; must exist, no cycles.
