---
name: jdi-parallel
description: "JDI several tasks at once: a program of stages with dependencies → after one «yes» a folder per stage (git worktree or a new repository) with JDI and a /jdi session per ready stage; the stages' questions come to this window, status, restart of a crashed session, next stages after a merge. Merging — by the user"
trigger: /jdi-parallel
---

# /jdi-parallel

Coordinator of a program — several `/jdi` tasks at the same time, each in its own copy and session. It does not do the tasks itself and does not merge.

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

```
/jdi-parallel <name> <list of tasks or a roadmap file>   # new program: map → «yes» → start
/jdi-parallel <key>-parts parts of {TASKS}/<key>/design.md  # the parts of a /jdi task chosen as separate sessions
/jdi-parallel <name>                                     # status, decisions, next stages
/jdi-parallel <name> adopt <folders>                     # a program started by hand: register its copies
```

## Step 1 — Context

**Start check** — `{DF}/approaches/process/git.md#start-check`, before anything that gives conclusions; for the whole program, here and on `restart`.

Read `{DF}/approaches/process/parallel.md` in full and follow it; `{DF}/core/principles.md` («Git», «Gaps and disputes»). Mechanics — only `python3 {DF}/tools/parallel/parallel.py <cmd> <name> --project <project root>`: the agent does not edit `decisions.md` by hand, `program.md` — only its stage rows after `new`/`adopt` (below). Slot `runtime.launch` — from the slot table (`python3 {DF}/tools/modules/slots.py --project <project root>`).

Resume mark — `python3 {DF}/tools/resume/resume.py set jdi-parallel <name> --project <project root>`; after a restart — `parallel.py status`, `.jdi/parallel/<name>/coordinator.md`, re-arm `watch`, continue.

## Step 2 — Map (new program)

Copies already started by hand — `parallel.py adopt <name> <folders>` instead of `new`, then «Depends on» and «Ranges» and `check`. Otherwise `parallel.py new` → fill the stage table by `parallel.md`, «Program files» (from «Parts» of a design — one stage per part, `parallel.md`, «Order», item 1) (folder names — next to the main copy, `../<repo>-<stage>`; migration ranges — after the numbers already in the base). `parallel.py check` clean. Then one message to the user: the table, the order of starts, the setup commands (`parallel.py setup <stage>` without `--run`), `At once` and that each stage is a separate session with its own spend → «yes». Everything unclear about the stages — in the same message as questions with a recommendation.

## Step 3 — Start

Per stage of `parallel.py ready`: `setup <stage> --run` → `launch <stage> --run` (exit 3 — give the user the folder and the prompt file) → `mark <stage> running`. Then `parallel.py watch <name>` in the background (`runtime.ops`, «parallel and in background»).

## Step 4 — Watch

`watch` exits on an event or a heartbeat — handle it and re-arm it in the same step (the command ends its line); on every event, user turn and message from a stage — `parallel.py status` first. Open questions — each in full (its file) to the user in one numbered message; the reply — `parallel.py answer <id>` per question verbatim, then notify that stage (`runtime.ops`, «message to another session»). A decision for several stages or «for all» — also `decide` and notify the running stages. A stage's «yes to commit» — on the user's «yes» commit in its folder (`parallel.md`, «Order», item 5). A stage restart (its request, the session gone) — only `restart <stage> --run` (`parallel.md`, «Order», item 4); refused — say why to the user. Machine problems of `watch` — to the user at once. The machine hangs — `pause <stage>` (item 3), paused stages first when `ready` gives room: `restart <stage> --run` (resumes it). Notes of `status` — to the user before the merge. A finished stage — `mark <stage> done`; merging — `parallel.py merge` (`parallel.md`, «Order», item 6): the ready ones and the commands to the user, each merge on its own «yes» → `merge <stage> --run` → `sync` on «yes» → `cleanup <stage> --run` on «yes» → `ready` and Step 3.

Own context — on every event `python3 {DF}/tools/usage/session.py context <project root>` (another session open — `--session <your ID>`); «restart: yes» — write `.jdi/parallel/<name>/coordinator.md` (questions awaiting answers, restarts in progress, merges awaiting «yes», what `watch` is armed with), then restart by `runtime.ops`, «restart with resume».

## Stops

1. The map → «yes» (covers creating the copies, installing and starting the ready stages of this map; a changed map — «yes» again).
2. Every merge, commit and push — a separate «yes» (a stage's commit too, asked here in this window); no Claude signatures or trailers.
3. More sessions at once than `At once` or the machine's room (`ready`) — only on the user's word.

## Result

On each turn, no longer than 12 lines (plus the open questions in full): per stage — status and where it stopped, open questions, what started, check findings, the next step. When all stages are `merged` or `stopped` — clear the mark: `resume.py done jdi-parallel <name>`.
