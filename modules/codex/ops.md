# Environment operations: Codex

Use the project skills in `.agents/skills/`. Select `$jdi` or the relevant `$jdi-*` skill.
A command name such as `/jdi-fix` in the workflow refers to its skill.

| operation | in Codex | fallback |
|---|---|---|
| role in a separate context | The PreToolUse hook for `Agent`/`Task`/`spawn_agent` runs the resource check (`tools/machine/machine.py agent`) after the restart check: low disk denies the launch, a load note is added. If delegation is available and authorized, start a fresh agent with the installed `jdi-*` profile. Pass the role brief and its file scope. Use the `jdi-qa-cases` or `jdi-qa-tests` profile for the corresponding QA phase. | Pass the shared role file to an available fresh agent. If delegation is unavailable, run the role by its skill and record that in the report. |
| parallel and in background | Start separate agents for independent plan rows. Collect results by the runtime's agent notification or wait operation. | Run roles in the plan's dependency order. |
| resume an agent with its context | Send a follow-up to the existing agent ID when the runtime supports it. | Start a fresh agent from task artifacts. |
| agent cut off | Codex reports a failed or interrupted agent. Check the answer with `result.py`. | Treat a result missing mandatory parts as incomplete. |
| role on a model from the config | Native JDI model cards with an ID of the form `codex:<model>` set the model on the generated role profile. Run an install update after changing assignments. | Record the actual model when known. |
| session in another folder (`/jdi-parallel`) | Slot `runtime.launch` opens a wrapped Codex session with the stage prompt. Use `--continue` for the last saved thread in the folder. | Start the stage manually with the prompt. |
| session state in a folder (`/jdi-parallel`) | Slot `runtime.session-state` reports whether the wrapper is alive and whether its current turn is active; `hooks.py state <folder> --session <id>` adds `session_alive` (a lease in `.jdi/state/` held by that session, refreshed within 60 min; no leases — unknown). | Use the stage records and the coordinator's manual status. |
| the calling session (`/jdi-parallel`) | Slot `runtime.session-self` reports the current Codex thread ID. | Stop a monitor for a finished session manually. |
| message to another session | None — native agent messages stay in the current session. | Use the decisions file and `parallel.py wait` and `status`. |
| question to the user | Present the questions, options and recommendation in the conversation. | Same. |
| restart with resume | Run the shared context check at workflow boundaries. Above the threshold or after compaction, save the task state and write the ready mark. The Stop hook signals `run.py` to open a fresh thread and submit the saved skill, task key and flags. | Open a fresh thread and start the same skill with its task key. |
| stops before action | The PreToolUse hook applies shared JDI denials to supported tools. It gives a reminder for actions requiring confirmation. | Apply the JDI permission rules and the Codex approval controls. |
| what is running | Report active roles and pending user decisions. The client may show agent activity. | Report the state recorded by the coordinator. |
| role writes its artifact | Use the available edit tool within the role's assigned paths. | Return the artifact text to the coordinator if the runtime refuses the write. |
| broad search without reading files into context | Use a fresh exploration agent when authorized. | Search and read only relevant files in the coordinator context. |
| model speed (slot `runtime.metrics`) | None — no model timing is reported by this module. | Mark unavailable. |
| context size and spend | Slot `runtime.context` reads the current thread's last request usage, window and compaction status from its local transcript. Slot `runtime.usage` records measured local Codex threads and completed JDI roles in the task report and metrics journal. | Use the shared restart counter when the transcript is unavailable. |
| MCP tools | Use the connected MCP tools granted by the client to the session. | Use the project's normal tools. |
| hook | The Codex runtime installs project hooks in `.codex/hooks.json`. Codex loads them after project trust and hook approval. SessionStart also carries the start check after the startup overview (`approaches/process/git.md#start-check`: `sync.py` `start_context`, 3 s; lines only when behind or not checked). | The coordinator applies the workflow checks; the route's first step runs the start check. |
| gates when a role finishes | The SubagentStop hook asks a named JDI role to fix an empty or incomplete summary once. | Run `result.py` and `selfcheck.py gate` in the coordinator before accepting the result. |
| repeated read | None — repeated reads are not blocked by a hook. | Follow the shared context rules. |
| chat warning | SessionStart carries the shared project warning and unfinished task notice. | The coordinator reports the applicable warning in the conversation. |
| long tool output | None — this module does not rewrite tool results. | Use the shared check summaries. |
| scheduled run (weekly statistics) | None — the module does not provision schedules. | Use a schedule the user has authorized. |
| user's browser and desktop (coordinator) | Use the client tools when present and authorized. | Use the project UI check and report what could not be checked. |

Require a fresh reviewer before reporting independent review as complete.
