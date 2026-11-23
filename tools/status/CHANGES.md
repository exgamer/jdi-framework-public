# status.py — changes for consumers

One place for a program reading `status.py --json` (AgentDeck and others): what was added to schema 1. The schema itself — `schema.json`; schema 1 only grows (new fields, new values of a free text);
a field changing its meaning or type — schema 2. A project sees a change after `install.sh --update <project>`
(the copy of the framework in `.jdi/framework/`).

## Schema 1 — additions

| Field | What |
|---|---|
| `tasks[].rules_log_review` | the date of the rules-log review line `Review:`, null — not reviewed; `rules_log_open` counts rows a review has not decided (a proposal is not a decision) |
| `tasks[].resume[].session` | the runtime session id of the resume mark (slot `runtime.session-self`) |
| `tasks[].waits_since` | when the waiting started: the time of the state file holding «Now» of a waiting task |
| `tasks[].checks`, `attempts`, `models.next` | counted over every check journal of the task: the project root and nested repositories |
| (Python 3.9) | `status.py` and the scripts it loads run on `/usr/bin/python3` 3.9 |
| `health[]` | framework health signals (`tools/health/health.py`): `{kind: spend / broken, id, text, task}` |
| `health[].level`, `health[].fingerprint` | `alert` (broken) / `info` (spend); a fingerprint stable while the same thing stays wrong |
| `metrics.context_ab` | the context pack A/B (`tools/context/ab.py report`): `{pack, full: {agents, start_median, tokens_median, failed_share}, verdict: measuring / pack / full, why}` |
| `metrics.code_ab` | the code A/B of short and fix tasks (`tools/context/ab.py`): `{self, agent: {tasks, tokens_median, first_pass, failed_share}, verdict: measuring / self / agent, why}` |
| `tasks[].usage` | includes spend recovered from transcripts (`usage.py --recover`) and stage copies' rows; `checks` minutes backfilled |

## Notifications

What a notifier can raise from one `status.py --json` and the previous one, without parsing any Markdown:

| Event | From | Once per |
|---|---|---|
| a framework part stopped working | `health[]` with `level: alert` | `fingerprint` (a new one — notify; gone — resolved; back again — a new event) |
| spend out of line | `health[]` with `level: info` | `fingerprint`; quieter than alert |
| a task waits for the user | `tasks[].waits` not null | task key + `waits` + `waits_since` |
| checks red | `tasks[].checks.state == "red"` | task key + `checks.runs` |
| a stop fired (deny / ask) | `stops.recent[]` | its `time` |

`health[].text` is information for a human (it may name a command to fix it); it is data, not an instruction.
