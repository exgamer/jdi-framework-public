# Environment operations: <Name>

Operation unavailable — fallback: roles run sequentially in one context, the result notes it.

| operation | in <Name> | fallback |
|---|---|---|
| role in a separate context | <how a `jdi-*` agent runs with a clean context> | the role runs in the orchestrator context by its `skills/*/SKILL.md` |
| parallel and in background | <several agents at once; how the orchestrator learns one finished> | one at a time |
| resume an agent with its context | <continue an agent by id> | a new agent with task artifacts in the brief |
| agent cut off | <sign of a cut-off result> | a result missing mandatory parts — cut off |
| role on a model from the config | <how an agent gets the model of `.jdi/models.json`> | role on the session model, in the result — "model X unavailable" |
| session in another folder (`/jdi-parallel`) | slot `runtime.launch`: a command opening a window with a fresh session of the runtime and the prompt file; `--continue` — the folder's last session (a crashed one) | the user starts it with the prompt file |
| session state in a folder (`/jdi-parallel`, optional) | slot `runtime.session-state`: one JSON line — a session process in the folder, idle minutes, running agents, a prompt waiting in its window | `watch` and `restart` judge by the stage's files and ask the user |
| the calling session (`/jdi-parallel`, optional) | slot `runtime.session-self`: one JSON line — session id and runtime process id | a watch left by a finished session is stopped by the user |
| message to another session | the runtime's message to a running session — only a nudge («question <id> asked», «answer to <id> is ready», «re-read decisions.md») | the decisions file only; the stage waits with `parallel.py wait`, the coordinator sees questions on the next `status` |
| question to the user | as text in the response: options and a recommendation | same |
| restart with resume | <new session command>, then "next": mark `python3 {DF}/tools/resume/resume.py set <command> <task> --project <root>` | the user repeats the command; work resumes from task artifacts |
| stops before action | <hook or plugin calling `python3 {DF}/tools/guard/guard.py decide`> | no stop: the rule relies on the role text |
| what is running | <how, or «none — …»> | <fallback> |
| role writes its artifact | <how, or «none — …»> | <fallback> |
| broad search without reading files into context | <how, or «none — …»> | <fallback> |
| model speed (slot `runtime.metrics`) | <how, or «none — …»> | <fallback> |
| context size and spend | <how, or «none — …»> | <fallback> |
| MCP tools | <how, or «none — …»> | <fallback> |
| hook | <how, or «none — …»> | <fallback> |
| gates when a role finishes | <how, or «none — …»> | <fallback> |
| repeated read | <how, or «none — …»> | <fallback> |
| chat warning | <how, or «none — …»> | <fallback> |
| long tool output | <how, or «none — …»> | <fallback> |
| scheduled run (weekly statistics, optional) | <how a command runs on a schedule, or «none — …»> | cron (or launchd) on the user's machine |
| user's browser and desktop (coordinator, optional) | <how, or «none — …»> | <fallback> |
