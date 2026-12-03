#!/usr/bin/env python3
"""Several tasks at once — the program files and their mechanics (`approaches/process/parallel.md`).

Every subcommand: `parallel.py <cmd> <name> [--project <main copy root>]` (default — the current folder); files —
`workdir.parallel_dir(<project>, <name>)` — `program.md` and `decisions.md`.

  new <name>                       — both files from the template (existing ones are kept)
  check <name>                     — the table: stage names (a branch and a task key), unique, kinds, dependencies
                                     known, not stopped, without a cycle, folders unique, ranges not overlapping
                                     (migrations — between worktree stages, `port N` / `ports A–B` — all); started
                                     worktree stages: new numbered migration files (since `Base`; dated names skipped)
                                     outside the stage's range or with a number another stage took. Notes (not
                                     findings, exit unchanged; since each stage's fork from Base): a file changed by two
                                     started stages, one declaration name added by two stages in one directory (one
                                     package), a schema object (CHECK/constraint, enum type) changed by migrations of
                                     two stages — extend by union
  ready <name>                     — planned stages whose dependencies are met (`x` — merged, `x:done` — done or merged),
                                     paused ones with met dependencies first (resume: `resume`; one still stopping — its task changed within 5
                                     min — counts as running), within `At once` minus running ones and within the machine's free room: a new stage
                                     needs `DF_STAGE_CPUS` (2) cores free of the load average and `DF_STAGE_MEM_GB` (2)
                                     of available memory; a busy machine — fewer or none, with the reason
                                     (`DF_MACHINE=cores,available GB,load` overrides the measurement); in the order of
                                     an optional `Priority` column (a number, lower first; empty — after, in table order),
                                     else the table's; a `held` stage — never (the user holds it back: `mark … planned`
                                     releases it), its dependents are no `check` finding
  setup <name> <stage> [--run] [--no-install] [--create-db]
                                   — commands creating the stage copy: a worktree on branch `<Branch prefix><stage>`
                                     from `Base` or a new repository; the main copy's `.jdi/{modules,settings,models}.json`
                                     copied where absent (never overwritten); the framework installed from the clone
                                     named in `.jdi/framework/VERSION` (`install.sh --update`; no clone — refused, exit
                                     1); the runtime's local files (slot `runtime.local`: permissions) copied where
                                     absent; dependencies installed (slot `verify.install`, all tracked files on stdin,
                                     under `nice`; `DF_INSTALL_CMD` — tests); a worktree stage — its own test DB (slot
                                     `verify.test-db`: the copy's test env file with a DB name of the stage, the create
                                     command printed; `DF_TEST_DB_CMD` — tests); --create-db — also creates it (a DB
                                     action: on the user's «yes»; an existing copy — only this step). A non-empty folder
                                     that is not this stage's copy — refused. --run also writes the program's last
                                     `start-check:` decision (decisions file) into the stage's `answers.md` — the stage stops
                                     on the start check only when the base moved again. Without --run — printed only
  prompt <name> <stage> [--restart]
                                   — the stage prompt file `<folder>/.jdi/state/parallel-prompt.md` (task, the program's
                                     decisions file, ranges, branch; first line `/jdi <task>`, then the blocks
                                     `User (verbatim, source)` and `Coordinator (constraints)`); prints its path. --restart — `parallel-restart.md`:
                                     the same prompt for a fresh session that continues the task from its artifacts
                                     (restart over the context threshold; a crashed session — `runtime.launch --continue`)
  launch <name> <stage> [--restart | --continue] [--run]
                                   — the stage session through the slot `runtime.launch`: the prompt file written first
                                     (`prompt`; --restart — `prompt --restart`; --continue — the folder's last session, no
                                     file); refused while the slot `runtime.session-state` says a session is alive in the
                                     folder (one session per folder) or a launch of the last 5 min has not shown up yet;
                                     --run — opens it and writes `sessions/<stage>.json` (time, mode); without --run — the
                                     command printed. `DF_LAUNCH_CMD` (tests) replaces the slot command (`<folder>`,
                                     `<prompt file>` substituted). No slot — exit 3, the folder and the file for the user
  restart-request <name> <stage> --reason context|crash
                                   — context under a self-restarting runtime (env `JDI_RUN_SIGNAL`: Claude Code under
                                     `run.py`) — the stage restarts itself: the restart prompt, `restart-ready.json` and the
                                     agent stop in its folder, its end-of-turn hook clears the context; no coordinator step.
                                     Otherwise the stage asks the coordinator for a restart: `restart/<stage>.json` (reason, time,
                                     its «Now» line), and `<folder>/.jdi/state/restart-requested.json` — the stage's
                                     pre-action hook launches no agent (`tools/usage/session.py restart_stop`); shown by
                                     `status` (with its age) and `watch`; both cleared once `launch --run` (or `restart
                                     --run`) opened the session, or by `mark <stage> running` after a start by hand; the
                                     hook ignores a request older than the session's start
  restart <name> <stage> [--reason context|crash] [--old-closed] [--run]
                                   — a safe restart: the old session must be stopped. Slot `runtime.session-state` is never
                                     overridden: alive — refused (busy — with why; idle — until the user closes that
                                     window), busy without a process — refused; no slot — the stage's files unchanged 3
                                     min and `--old-closed` on the user's word. A launch of the last 5 min not shown up —
                                     refused. Method by the request's reason (a different --reason — refused), else
                                     --reason: context — a fresh session (`launch --restart`), crash — `launch --continue`;
                                     a paused stage — resumed (status, a «resume» row) and a fresh session; --run —
                                     launched, the request cleared
  watch <name> [--interval S] [--max-wait M]
                                   — the coordinator's watcher, run in the background, one per program (a second — exit
                                     2): polls the program files every S seconds (30), machine, session and room checks
                                     every 5 min; exits 0 with the events (one line each, ending with the command to
                                     re-arm it) or 3 after M minutes (55) with «heartbeat». Events: a new open question
                                     (unanswered — again every `question_min` (30) min: an event read past is not lost); a
                                     stage's program or task status changed; a restart request; a running stage unchanged
                                     over `stale_min` (45) min (not one waiting for a decision); its session process gone
                                     (with a restart request — «closed for a restart»); a stage waiting in its window;
                                     free disk under `disk_gb` (15); `docker info` failing (docker installed); a command of
                                     `checks` failing (shell commands that must exit 0, a DB: `pg_isready -h H -p P`;
                                     printed with secrets masked); a machine check-run slot (`selfcheck.py`, ~/.cache/jdi)
                                     held over `lock_min` (60) min; the load average over `load_x` (2) × the cores
                                     for `load_min` (10) min — with the stage to pause (farthest from the finish: the
                                     least «Now» phase (`step <role>` — its phase), then the least share of plan rows
                                     done; a tie — the later in program order; progress unknown — never offered first; `DF_MACHINE` overrides the measurement); room for a stage (`ready` non-empty on two checks in a
                                     row; a stage once until its status changes — a load wobble repeats nothing); a
                                     build cache of the stacks (slot `machine.cache`, measured hourly) over `cache_gb`
                                     (30) GB — its clean command offered on the user's «yes», never run (`DF_CACHE` —
                                     tests). Settings — `parallel_watch` of the main copy's `.jdi/settings.json`; the
                                     thresholds `disk_gb`, `load_x`, `cache_gb` — `machine` (`disk_warn_gb`, `load_warn_x`,
                                     `cache_gb`), the old `parallel_watch` keys still read (`machine.thresholds`).
                                     Events also go to `events.jsonl` (time, kind, text; last 200 — `tools/status/status.py`).
                                     State — `watch.json`: a restarted watch repeats nothing (a stale stage — once until its status,
                                     files or questions change) unless the coordinator session changed (slot
                                     `runtime.session-self`): open questions, restart requests and stages waiting in their
                                     window — told again; a watch left by a finished coordinator session (slot
                                     `runtime.session-self`: another session in the same runtime process, or its runtime
                                     ended) is stopped and its lock taken over, else refused; the first run reports
                                     standing conditions and takes the baseline of changes. Commits, merges and launches
                                     nothing. Tests: `DF_SESSION_STATE` (JSON stage → state, `none` — no slot), `DF_DOCKER`
                                     (up|down|none), `DF_DISK_GB`, `DF_LOCK_DIR`
  mark <name> <stage> <status>     — planned | held | running | paused | done | merged | stopped
  pause <name> <stage>             — a running stage: status paused and a decisions row for it «pause» (the stage stops
                                     at its next boundary: «Now», its own containers and runs stopped, turn ended); the
                                     check-run locks its copy holds now (run lock, machine slot of `selfcheck.py`) — named
                                     with the pid: freed only when that run ends (`status` repeats it while paused)
  resume <name> <stage>            — a paused stage: status running and a row «resume» (the latest row wins); then the
                                     coordinator starts it: `launch --restart`
  merge <name> [<stage>] [--run] [--undo | --recheck]
                                   — the integrator. No stage: done worktree stages ready to merge, in dependency
                                     order. A stage: refused unless done, its dependencies merged, its copy committed
                                     (clean, commits of its own) and the main copy clean on Base; prints the merge and
                                     the check; --run (on the user's «yes» to this merge): `git merge --no-ff`, a
                                     conflict — aborted with the files; then the dependencies the merge changed installed
                                     (slot `verify.install`; failed — «not run», no check on stale ones), the full check
                                     on Base (`selfcheck.py --full`; `DF_MERGE_CHECK` — another command; red with the load average over 3×
                                     the cores — the failed files once more alone, green — «flaky under load» in the
                                     output and the row); subject «Merge <stage>: <result.md heading or the task's first
                                     sentence>»; green — status merged, a row of
                                     `merges.jsonl`; red or not run — not merged, the merge commit stays local (not
                                     pushed): fix on top or `--undo --run` (`reset --keep` to the pre-merge commit, only while the
                                     merge is HEAD, the tree clean and the commit on no remote); while such a merge is
                                     in the base the next merge waits; after a fix on top `--recheck --run` — the full
                                     check again, green — merged; the stage branch got commits during the check —
                                     «branch has N new commits — merge again», stays done; another stage's copy
                                     running a full check now — a warning: merge it first
  cleanup <name> <stage> [--run]   — a merged worktree stage: its uncommitted task folder `<stage>` copied into the main
                                     copy (a differing file there — refused), ignored `.env*` backed up into
                                     `.jdi/backup/<name>-<stage>/` (700), the copy's data journals (`merge_on_cleanup`
                                     of tools/data/registry.json: metrics — the spend of a stage, fired stops) appended
                                     to the main copy's, `git worktree remove --force`; the branch
                                     stays. Refused while a session is alive or recently active in the copy, HEAD is on no
                                     branch, or the copy has uncommitted changes or files that would be lost (anything but
                                     its artifacts, `.env*`, dependency folders, rebuilt outputs — `__pycache__`,
                                     `.pytest_cache`, `.DS_Store` and slot `structure.rebuildable` (`dist`), the framework
                                     and runtime role copies, settings equal to the main copy's, `.jdi/.gitignore` with the
                                     main copy's lines in any order) — listed. Without --run — the steps printed
  sync <name> [--run]              — started stages behind Base: an idle one (done) — `git merge Base` in its
                                     copy (--run; a conflict — aborted with the files), a running or paused one — a
                                     decisions row «sync <stage>» (it merges Base itself at its next boundary)
  adopt <name> <folder>... [--stage S]
                                   — a program started by hand: rows for existing folders (kind — a worktree by its
                                     `.git` file, else repo; stage — the folder's unfinished task in the task folders, or
                                     --stage for one folder; status — from its journal: done, merged when the branch is
                                     in Base with commits of its own and a clean tree, else running); program files written when absent; folders already in the
                                     table skipped; a worktree on a branch other than `<Branch prefix><stage>` — a line
                                     «Branch of <stage>: <branch>» (merge and setup take it). Depends on and Ranges stay
                                     «—»: fill them, then `check`
  decide <name> "<text>" [--stages all|a,b] [--who user]
                                   — a row of decisions.md (date today)
  ask <name> <stage> "<question>" [--file F]
                                   — a stage's question to the user through the coordinator: `questions/<stage>-<n>.md`
                                     (the whole Phase 2 list is one question); prints its id
  answer <name> <id> "<text>" [--file F]
                                   — the user's answer, verbatim (the coordinator writes it)
  answer … [--who user|stage]      — the answer goes to its own file `<id>.answer.md` whole (os.replace), with the
                                     source; a question answered in the stage window — the stage closes it with --who stage
  wait <name> <id> [--minutes N]   — the stage waits: polls every 10 s up to N minutes (default 1.5 — under a runtime's
                                     default command timeout); answered — prints the answer, exit 0; not yet — exit 3,
                                     run again
  status <name>                    — (spend: the runtime's slot `runtime.spend-window` — all sessions of this machine in
                                     the last `spend_window.hours` (5) of `.jdi/settings.json`; over `spend_window.limit`
                                     or 80 % of it — a warning to pause stages; no slot — no line)
  status <name>                    — «checks slow down» of the main copy (testing.md#check-budget) at the end;
  status <name>                    — open questions first (id, stage, first line), restart requests, then per stage: program status, the task status and «where» from its artifacts
                                     (`tools/journal/journal.py`), minutes since the last change, check findings; a
                                     running stage — its context (slot `runtime.context` with --project <its folder>;
                                     `DF_CONTEXT` — tests: JSON stage → {tokens, window}, `none`): «context: NK of WK»,
                                     at 80 % of the restart threshold (`tools/usage/session.py`) — «near the threshold»;
                                     its session (slot `runtime.session-state`): alive, idle, waiting in its window
Output is bounded. Exit: 0; 1 — findings (check) or a refused action; 2 — no program or wrong arguments; 3 — wait:
no answer yet, watch: heartbeat, launch: not opened.
"""
from __future__ import annotations

import argparse
import fcntl
import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "journal"))
import journal  # noqa: E402

sys.path.insert(0, str(DF / "tools" / "modules"))
from workdir import journal_row, journal_text, state_path, state_paths  # noqa: E402 — state files, journal rows without machine paths
import workdir  # noqa: E402 — the place of task and program folders

sys.path.insert(0, str(DF / "tools" / "machine"))
import lock as machine_lock  # noqa: E402 — the machine queue's owner: lock folder, holders, owner lines
import machine as machine_facts  # noqa: E402 — the machine's facts and thresholds
sys.path.insert(0, str(DF / "tools" / "usage"))

HEADER = ["Stage", "Task", "Folder", "Kind", "Depends on", "Ranges", "Status"]
KINDS = ("worktree", "repo")
STATUSES = ("planned", "held", "running", "paused", "done", "merged", "stopped")
PRIORITY = "Priority"  # an optional 8th column: a number, lower — offered first by `ready` (empty — after the numbered)
STARTED = ("running", "paused", "done")
OWN_DIRS = (*workdir.task_prefixes(), workdir.LEGACY_PARALLEL + "/", workdir.PARALLEL_REL + "/", ".jdi/")  # task and program folders (new and old), the framework copy; runtime folders — runtime_dirs


def stage_dir(root: Path, stage: str) -> Path:
    """A stage's task folder in a copy (`workdir.task_dir`); a copy not yet moved — its old-layout folder."""
    new = workdir.task_dir(root, stage)
    old = Path(root) / workdir.LEGACY_TASKS / stage
    return old if not new.exists() and old.is_dir() else new


def runtime_dirs(root: Path) -> tuple[str, ...]:
    """Top folders of the copy's runtime roles (slot `runtime.roles` of its modules): installed per copy, never shared."""
    out = set()
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from manifest import list_rows, read  # noqa: PLC0415 — the module list's and manifests' owner
    mods = list_rows(root)
    if not mods:
        return ()
    for m in mods:
        src = str(m.get("source", "")).replace("{DF}", str(root / ".jdi" / "framework"))
        man = read(src)
        for v in (man.get("slots", {}) or {}).get("runtime.roles", []) or []:
            out.add(Path(v).parts[0] + "/")
    return tuple(sorted(out))


def own(f: str, extra: tuple[str, ...] = ()) -> bool:
    return f.startswith(OWN_DIRS + extra) or bool(SKIP_DIRS & set(Path(f).parts))
SCHEMA_RE = re.compile(r"\b(?:CONSTRAINT|ALTER\s+TYPE|CREATE\s+TYPE)\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?"
                       r"(?:\"?\w+\"?\.)?\"?(\w+)", re.I)
# a top-level declaration keyword of common languages, a method receiver skipped: names of one package collide
DECL_RE = re.compile(r"^(?:export\s+)?(?:func|type|const|var|class|interface|enum|def|function|struct|trait)\s+"
                     r"([A-Za-z_]\w*)", re.M)
MERGES, EVENTS = "merges.jsonl", "events.jsonl"  # a program's journals — this module is their owner (tools/data/registry.json)
SETTINGS = tuple(n for n, s in json.loads((DF / "tools" / "data" / "registry.json").read_text(encoding="utf-8"))["files"].items()
                 if s.get("same_in_copies"))  # settings a stage copy may hold equal to the main copy's (cleanup)
RANGE_RE = re.compile(r"migrations\s+(\d+)\s*[–-]\s*(\d+)", re.I)
PORT_RE = re.compile(r"\bports?\s+(\d+)(?:\s*[–-]\s*(\d+))?", re.I)
MIGRATION_RE = re.compile(r"(?:^|/)migrations?/(?:.*/)?(\d{3,})_[^/]*$")
TIMESTAMP_RE = re.compile(r"(?:^|/)\d{4}_?\d{2}_?\d{2}_?\d{6}_[^/]*$")  # Laravel, goose -s off: dated, not numbered
REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SKIP_DIRS = {".jdi", "vendor", "node_modules", ".git"}
SHOW = 10


def cores_load() -> tuple[int, float]:
    """(cores, 1-minute load average) from `machine.facts`."""
    f = machine_facts.facts([])
    return f["cores"], f["load"] or 0.0


def machine_room() -> tuple[int, str]:
    """How many more stages this machine takes now (running sessions are already in its load and memory) and why."""
    (cores, load), mem = cores_load(), machine_facts.mem_gb()
    try:
        cpu, gb = float(os.environ.get("DF_STAGE_CPUS") or 2), float(os.environ.get("DF_STAGE_MEM_GB") or 2)
    except ValueError:
        cpu, gb = 2.0, 2.0
    by_cpu = int(max(0.0, cores - load) // cpu)
    by_mem = int(mem // gb) if mem is not None else by_cpu
    room = min(by_cpu, by_mem)
    mem_s = f"{mem:.1f} GB available" if mem is not None else "memory unknown"
    return room, f"machine: {cores} cores, load {load:.1f}, {mem_s} — room for {room} more stage(s) " \
                 f"({cpu:g} cores and {gb:g} GB each; DF_STAGE_CPUS, DF_STAGE_MEM_GB)"

TEMPLATE = """# Program — {name}

Base: main
At once: 3

| Stage | Task | Folder | Kind | Depends on | Ranges | Status |
|---|---|---|---|---|---|---|
"""
DECISIONS = """# Decisions — {name}

Decisions of the user for several stages or for all (`approaches/process/parallel.md`, «Program files»). Every stage
session re-reads this file at each phase boundary and after a restart.

| Date | Decision | Stages | Who |
|---|---|---|---|
"""


def paths(project: Path, name: str) -> tuple[Path, Path]:
    d = pdir(project, name)
    return d / "program.md", d / "decisions.md"


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def load(project: Path, name: str) -> dict:
    prog, _ = paths(project, name)
    if not prog.is_file():
        old = project / workdir.LEGACY_PARALLEL / name / "program.md"
        sys.exit(f"no program {prog} — `parallel.py new {name}`" + (f"; the old layout has it in {workdir.LEGACY_PARALLEL}/ — "
                                                                    f"move it: install.sh --update {project}" if old.is_file() else ""))
    text = prog.read_text(encoding="utf-8")
    base = re.search(r"^Base:\s*(\S+)", text, re.M)
    once = re.search(r"^At once:\s*(\d+)", text, re.M)
    prefix = re.search(r"^Branch prefix:\s*(\S+)", text, re.M)
    branches = dict(re.findall(r"^Branch of (\S+):\s*(\S+)", text, re.M))  # a stage on its own branch (`adopt`)
    stages, header, prio = [], None, False
    for i, line in enumerate(text.splitlines()):
        if not line.lstrip().startswith("|"):
            if header is not None and stages:
                break  # the stage table ended; later tables are not stages
            continue
        c = cells(line)
        if header is None:
            if c[:len(HEADER)] == HEADER:
                header, prio = i, len(c) > len(HEADER) and c[len(HEADER)] == PRIORITY
            continue
        if set("".join(c)) <= set("-: "):
            continue
        c += [""] * (len(HEADER) - len(c))
        deps = [d.strip() for d in c[4].split(",") if d.strip() and d.strip() not in ("—", "-")]
        p = c[len(HEADER)] if prio and len(c) > len(HEADER) else ""
        stages.append({"stage": c[0], "task": c[1], "folder": c[2], "kind": c[3], "deps": deps, "ranges": c[5],
                       "status": c[6] or "planned", "line": i, "priority": int(p) if p.isdigit() else None})
    if header is None:
        sys.exit(f"{prog}: no stage table with columns {' | '.join(HEADER)}")
    return {"path": prog, "text": text, "header": header, "base": base.group(1) if base else "main",
            "once": int(once.group(1)) if once else 3, "prefix": prefix.group(1) if prefix else "", "branches": branches, "stages": stages}


def branch(prog: dict, s: dict) -> str:
    """Branch of a worktree stage: a «Branch of <stage>:» line (a stage adopted on its own branch), else `Branch prefix:`
    of the program (the organization's naming, slot `org.git`) + stage."""
    return prog.get("branches", {}).get(s["stage"]) or prog.get("prefix", "") + s["stage"]


def folder(project: Path, s: dict) -> Path:
    return (project / s["folder"]).resolve()


def migr_range(s: dict):
    m = RANGE_RE.search(s["ranges"])
    return (int(m.group(1)), int(m.group(2))) if m else None


def new_migrations(project: Path, s: dict, base: str) -> list[tuple[str, int]]:
    """Numbered migration files a worktree stage added since the base (tracked and new); dated names (a timestamp
    prefix) do not collide — not counted."""
    root = folder(project, s)
    if not root.is_dir() or s["kind"] != "worktree":
        return []  # a repository stage has its own numbering
    out = subprocess.run(["git", "diff", "--name-only", "--diff-filter=A", fork(root, base)], cwd=root,
                         capture_output=True, text=True).stdout.splitlines()
    out += subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=root, capture_output=True,
                          text=True).stdout.splitlines()
    found = []
    for f in sorted(set(out)):
        m = MIGRATION_RE.search(f)
        if m and not TIMESTAMP_RE.search(f) and not SKIP_DIRS & set(Path(f).parts):
            found.append((f, int(m.group(1))))
    return found


def findings(project: Path, prog: dict) -> list[str]:
    out, st = [], prog["stages"]
    names = [s["stage"] for s in st]
    for n in sorted({n for n in names if names.count(n) > 1}):
        out.append(f"stage {n}: twice in the table")
    folders = [str(folder(project, s)) for s in st]
    for f in sorted({f for f in folders if folders.count(f) > 1}):
        out.append(f"folder {f}: two stages")
    by = {s["stage"]: s for s in st}
    for s in st:
        if s["kind"] not in KINDS:
            out.append(f"stage {s['stage']}: kind «{s['kind']}» — {' or '.join(KINDS)}")
        if s["status"] not in STATUSES:
            out.append(f"stage {s['stage']}: status «{s['status']}» — {', '.join(STATUSES)}")
        if s["stage"] == prog["path"].parent.name:
            out.append(f"stage {s['stage']}: the same name as the program — rename the stage")
        if not REF_RE.match(s["stage"]):
            out.append(f"stage «{s['stage']}»: letters, digits, «.», «_», «-» only — it is the task key and the branch")
        for d in s["deps"]:
            if d.split(":")[0] not in by:
                out.append(f"stage {s['stage']}: depends on unknown «{d}»")
            elif by[d.split(":")[0]]["status"] == "stopped" and s["status"] == "planned":
                out.append(f"stage {s['stage']}: depends on stopped «{d}» — never ready; change the map")
    seen, path = set(), []

    def cycle(n):
        if n in path:
            return path[path.index(n):] + [n]
        if n in seen or n not in by:
            return None
        seen.add(n)
        path.append(n)
        for d in by[n]["deps"]:
            c = cycle(d.split(":")[0])
            if c:
                return c
        path.pop()
        return None
    for n in by:
        c = cycle(n)
        if c:
            out.append("dependency cycle: " + " → ".join(c))
            break
    wt = [(s, migr_range(s)) for s in st if s["kind"] == "worktree" and migr_range(s)]
    for i, (a, ra) in enumerate(wt):
        if ra[0] > ra[1]:
            out.append(f"stage {a['stage']}: migrations range {ra[0]}–{ra[1]} reversed")
        for b, rb in wt[i + 1:]:
            if ra[0] <= rb[1] and rb[0] <= ra[1]:
                out.append(f"migrations ranges overlap: {a['stage']} {ra[0]}–{ra[1]} and {b['stage']} {rb[0]}–{rb[1]}")
    ports = {}
    for s in st:
        for a_, b_ in PORT_RE.findall(s["ranges"]):
            for p in range(int(a_), int(b_ or a_) + 1):
                if p in ports and ports[p] != s["stage"]:
                    out.append(f"port {p}: stages {ports[p]} and {s['stage']}")
                    break
                ports.setdefault(p, s["stage"])
    taken = {}
    for s in st:
        if s["status"] == "planned":
            continue
        r = migr_range(s)
        for f, num in new_migrations(project, s, prog["base"]):
            if r and not r[0] <= num <= r[1]:
                out.append(f"stage {s['stage']}: {f} — number {num} outside its range {r[0]}–{r[1]}")
            if num in taken and taken[num] != s["stage"]:
                out.append(f"migration number {num}: stages {taken[num]} and {s['stage']}")
            taken.setdefault(num, s["stage"])
    return out


def fork(root: Path, base: str) -> str:
    """The commit the copy's branch left the base at: later merges into the base are not the stage's changes."""
    r = subprocess.run(["git", "merge-base", base, "HEAD"], cwd=root, capture_output=True, text=True)
    return r.stdout.strip() or base


def changed(project: Path, s: dict, base: str) -> tuple[list[str], list[str], dict[str, set[str]]]:
    """(changed, added) files of a started worktree stage since its fork from the base (tracked and new; framework, runtime
    and task files out) and the declarations it added per directory."""
    root = folder(project, s)
    if not root.is_dir() or s["kind"] != "worktree" or s["status"] not in STARTED:
        return [], [], {}
    git = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True, text=True).stdout  # noqa: E731
    at, extra = fork(root, base), runtime_dirs(root)
    new = git("ls-files", "--others", "--exclude-standard").splitlines()
    keep = lambda fs: sorted({f for f in fs if f and not own(f, extra)})  # noqa: E731
    ch = keep(git("diff", "--name-only", at).splitlines() + new)
    add = keep(git("diff", "--name-only", "--diff-filter=A", at).splitlines() + new)
    decl: dict[str, set[str]] = {}
    added, cur = {}, None
    for ln in git("diff", "-U0", "--no-color", at, "--", *ch).splitlines() if ch else []:
        if ln.startswith("+++ "):
            cur = ln[6:] if ln.startswith("+++ b/") else None
        elif cur and ln.startswith("+") and not ln.startswith("+++"):
            added.setdefault(cur, []).append(ln[1:])
    for f in new:
        if f in ch and (root / f).is_file():
            added[f] = (root / f).read_text(encoding="utf-8", errors="replace").splitlines()
    for f, lines in added.items():
        if MIGRATION_RE.search(f) or TIMESTAMP_RE.search(f):
            continue
        for name in DECL_RE.findall("\n".join(lines)):
            decl.setdefault(str(Path(f).parent), set()).add(name)
    return ch, add, decl


def notes(project: Path, prog: dict) -> list[str]:
    """Overlaps of started worktree stages that merge into conflicts or silent loss — warnings, not findings."""
    files, names, objs = {}, {}, {}
    for s in prog["stages"]:
        ch, add, decl = changed(project, s, prog["base"])
        for d, ns in decl.items():
            for n in ns:
                names.setdefault((d, n), set()).add(s["stage"])
        for f in ch:
            if f not in add:
                files.setdefault(f, []).append(s["stage"])
        for f in add:
            if MIGRATION_RE.search(f) or TIMESTAMP_RE.search(f):
                text = (folder(project, s) / f).read_text(encoding="utf-8", errors="replace") \
                    if (folder(project, s) / f).is_file() else ""
                for o in sorted({m.lower() for m in SCHEMA_RE.findall(text)}):
                    objs.setdefault(o, []).append(s["stage"])
    out = [f"file {f}: changed by {', '.join(sorted(set(st)))} — merge conflict ahead; agree who owns it (decisions.md)"
           for f, st in sorted(files.items()) if len(set(st)) > 1]
    out += [f"schema object {o}: changed by migrations of {', '.join(sorted(set(st)))} — extend the list by union "
            "(current ∪ own), down removes only own (parallel.md, «Stage session»)" for o, st in sorted(objs.items())
            if len(set(st)) > 1]
    out += [f"declaration {n} in {d}: added by {', '.join(sorted(st))} — one package: the names collide on merge; "
            "a shared one — one place in the base, otherwise names with the stage" for (d, n), st in sorted(names.items())
            if len(st) > 1]
    return out


STOPPING_MIN = 5  # a paused stage whose task changed this recently is still on its way to the boundary


def ready(prog: dict, project: Path | None = None) -> tuple[list[dict], str]:
    """Startable stages and the machine line; fewer than dependencies allow — the line says the machine is the limit.
    A paused stage still working towards its boundary (task changed within STOPPING_MIN minutes) counts as running."""
    st = {s["stage"]: s for s in prog["stages"]}
    stopping = {s["stage"] for s in prog["stages"] if s["status"] == "paused" and project is not None
                and (age := task_state(project, s)[2]) is not None and age < STOPPING_MIN}
    running = sum(s["status"] == "running" or s["stage"] in stopping for s in prog["stages"])
    out = []
    for s in sorted(prog["stages"], key=lambda x: (x.get("priority") is None, x.get("priority") or 0)):  # stable: table order
        ok = True
        for d in s["deps"]:
            n, _, need = d.partition(":")
            have = st.get(n, {}).get("status")
            ok &= have == "merged" or (need == "done" and have == "done")
        if s["status"] == "paused" and s["stage"] not in stopping:
            if ok:  # the same dependency rule as a planned stage
                out.insert(sum(x["status"] == "paused" for x in out), s)  # paused first: they already hold a copy and a task
            continue
        if s["status"] != "planned":
            continue  # a stopping paused stage — not offered yet; a held one — by the user's decision
        if ok:
            out.append(s)
    room, line = machine_room()
    cap = min(max(0, prog["once"] - running), room)
    if len(out) > cap and room < prog["once"] - running:
        line += f"; held back by the machine: {', '.join(x['stage'] for x in out[cap:])} — start them when load drops"
    return out[:cap], line


def setup_commands(project: Path, prog: dict, s: dict, install: bool) -> list[list[str]]:
    dst = folder(project, s)
    cmds = []
    if s["kind"] == "worktree":
        b = branch(prog, s)
        has = subprocess.run(["git", "rev-parse", "--verify", "-q", f"refs/heads/{b}"], cwd=project,
                             capture_output=True).returncode == 0
        cmds.append(["git", "-C", str(project), "worktree", "add", str(dst)] + ([b] if has else ["-b", b, prog["base"]]))
    else:
        cmds += [["mkdir", "-p", str(dst)], ["git", "-C", str(dst), "init", "-q"]]
    have = [f for f in SETTINGS if (project / ".jdi" / f).is_file() and not (dst / ".jdi" / f).exists()]  # never overwrite
    if have:
        cmds.append(["mkdir", "-p", str(dst / ".jdi")])
        cmds += [["cp", str(project / ".jdi" / f), str(dst / ".jdi" / f)] for f in have]
    for f in slot_cmds(project, "runtime.local"):  # the runtime's local files (permissions): before its install merges in
        if (project / f).is_file() and not (dst / f).exists():
            cmds += [["mkdir", "-p", str((dst / f).parent)], ["cp", str(project / f), str(dst / f)]]
    if install:
        try:
            clone = json.loads((project / ".jdi" / "framework" / "VERSION").read_text(encoding="utf-8")).get("clone")
        except (OSError, ValueError):
            clone = None
        script = Path(clone) / "install.sh" if clone else DF / "install.sh"
        if not script.is_file():
            raise FileNotFoundError(f"framework clone not found ({clone or 'no VERSION'}) — install it yourself: "
                                    f"install.sh {dst}, then setup again with --no-install")
        cmds.append([str(script), "--update", str(dst)])
    return cmds


def test_db(project: Path, prog: dict, s: dict, run: bool, create: bool) -> int:
    """Slot `verify.test-db` for a worktree stage: its own test DB in its copy's test env file (stages never share one);
    printed, run with `run`; `create` — also creates it (a DB action: the user's «yes» to that command)."""
    own = os.environ.get("DF_TEST_DB_CMD")  # tests
    if own:
        import session  # noqa: PLC0415 — tools/usage: placeholder filling
        own = session.fill(own, project)
    cmds = [own] if own else module_cmds(project, "verify.test-db")[-1:]  # replace: the most specific module's
    if s["kind"] != "worktree" or not cmds:
        return 0
    c = cmds[0].replace("<folder>", shlex.quote(str(folder(project, s)))).replace("<stage>", shlex.quote(s["stage"]))
    c += " --create" if create else ""
    print(f"$ {c}  # the stage's own test DB")
    if not run:
        return 0
    r = subprocess.run(["sh", "-c", c], capture_output=True, text=True, timeout=120)
    for x in (r.stdout + r.stderr).strip().splitlines()[-SHOW:]:
        print(f"  {x[:300]}")
    if not create and r.returncode == 0:
        print(f"  creating it is a DB action: on the user's «yes» — `parallel.py setup {prog['path'].parent.name} "
              f"{s['stage']} --create-db --run`")
    return 1 if r.returncode else 0


PROMPT_USER, PROMPT_COORD = "User (verbatim, source)", "Coordinator (constraints)"  # blocks of the stage prompt, in this order


def prompt_text(project: Path, prog: dict, s: dict) -> str:
    _, dec = paths(project, prog["path"].parent.name)
    where = f"branch `{branch(prog, s)}` from `{prog['base']}`" if s["kind"] == "worktree" else "its own repository"
    return (f"/jdi {s['task']}\n\n"
            f"## {PROMPT_USER}\n\n"
            f"{s['task']}\n\n"
            f"Source: the Task cell of stage `{s['stage']}` in `{prog['path']}`.\n\n"
            f"## {PROMPT_COORD}\n\n"
            f"Task key: {s['stage']}.\n"
            f"Parallel program: {dec}\n"
            f"Numbered resources of this stage: {s['ranges'] or 'none'}.\n"
            f"Coordinator: the session in {project} — every question to the user goes there: write the message to a "
            f"file, `python3 .jdi/framework/tools/parallel/parallel.py ask {prog['path'].parent.name} {s['stage']} "
            f"--file <message file> --project {project}`, then `parallel.py wait {prog['path'].parent.name} <id> "
            f"--project {project}` again while it exits 3.\n"
            f"Work on {where}; no merge into the base. Stage session rules — `.jdi/framework/approaches/process/"
            "parallel.md`, «Stage session».\n")


RESTART = ("Restart in a fresh session: this task has already started — continue it from its artifacts (the «Now» line "
           "of `{tasks}/{key}/plan.md` or `state.md`, `answers.md`, plan statuses), do not start over and do not ask "
           "again what `answers.md` and the decisions file already answer; the latest «pause»/«resume» row of the "
           "decisions file for this stage wins.\n\n")


def questions(project: Path, name: str) -> Path:
    return pdir(project, name) / "questions"


def q_parts(path: Path) -> tuple[str, str]:
    """(question, answer): the question file, the answer — its own file `<id>.answer.md`, written whole (os.replace)."""
    q = path.read_text(encoding="utf-8").split("\n## Question\n", 1)[-1].strip()
    ans = path.with_name(path.stem + ".answer.md")
    return q, ans.read_text(encoding="utf-8").strip() if ans.is_file() else ""


def open_questions(project: Path, name: str) -> list[tuple[str, str, str]]:
    d = questions(project, name)
    out = []
    for f in sorted((x for x in d.glob("*.md") if not x.name.endswith(".answer.md")), key=lambda p: p.stat().st_mtime) \
            if d.is_dir() else []:
        q, a = q_parts(f)
        if not a:
            stage = re.search(r"^Stage: (\S+)", f.read_text(encoding="utf-8"), re.M)
            out.append((f.stem, stage.group(1) if stage else "?", (q.splitlines() or [""])[0][:150]))
    return out


def text_arg(a, usage: str) -> str:
    if a.file:
        return Path(a.file).read_text(encoding="utf-8").strip()
    if len(a.args) < 2 or not a.args[-1].strip():
        sys.exit(usage)
    return a.args[-1].strip()


def write_table(prog: dict, s: dict, status: str):
    lines = prog["text"].splitlines()
    c = cells(lines[s["line"]])
    c += [""] * (len(HEADER) - len(c))
    c[6] = status
    lines[s["line"]] = "| " + " | ".join(c) + " |"
    prog["path"].write_text("\n".join(lines) + "\n", encoding="utf-8")


def stage(prog: dict, name: str) -> dict:
    for s in prog["stages"]:
        if s["stage"] == name:
            return s
    sys.exit(f"no stage «{name}» in {prog['path']}")


def spend_line(project: Path) -> str | None:
    """Spend of the runtime's sessions on this machine in the window, against the limit of the settings."""
    try:
        import session  # noqa: PLC0415 — tools/usage: the runtime slot commands
        cmds = session.runtime_cmds(project, "runtime.spend-window")
    except Exception:  # noqa: BLE001 — no module list or manifests: no line
        return None
    if not cmds:
        return None
    conf = setting(project, "spend_window")
    hours, limit = conf.get("hours") or 5, conf.get("limit")
    cmd = os.environ.get("DF_SPEND_CMD") or session.fill(cmds[0], project).replace("<hours>", str(hours))  # override — tests
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (subprocess.SubprocessError, ValueError, IndexError):
        return f"spend: not measured ({cmd.split()[1] if len(cmd.split()) > 1 else cmd})"
    top = ", ".join(t["project"] for t in d.get("top", []))
    line = (f"spend, last {hours:g} h on this machine: {d['cost'] / 1e6:.0f}M units, {d['tokens'] / 1e6:.0f}M tokens, "
            f"{d['sessions']} sessions" + (f" (most: {top})" if top else "") + " — other devices are not counted")
    if not limit:
        return line + "; no limit (`spend_window.limit` of .jdi/settings.json)"
    share = d["cost"] / limit
    if share >= 1:
        return line + f"; OVER the limit {limit / 1e6:.0f}M — pause the least urgent stages (`pause`)"
    if share >= 0.8:
        return line + f"; {share:.0%} of the limit {limit / 1e6:.0f}M — do not start new stages"
    return line + f"; {share:.0%} of the limit"


def task_state(project: Path, s: dict) -> tuple[str, str, int | None]:
    root = folder(project, s)
    if not root.is_dir():
        return "no folder", "", None
    for t in journal.collect(root):
        if t["key"] == s["stage"]:
            return t["status"], t["where"], int((time.time() - t["mtime"]) // 60)
    return "no task folder yet", "", None


def step_phase() -> dict:
    """«Now: step <role>» of a chain without architect → its phase: the role table (`tools/metrics/roles.py`), the design
    roles of the modules (slot `design.roles`) — the design phase."""
    sys.path.insert(0, str(DF / "tools" / "metrics"))
    import roles  # noqa: PLC0415 — the role table (tools/metrics/roles.py)
    sys.path.insert(0, str(DF / "tools" / "modules"))
    import manifest  # noqa: PLC0415 — the one manifest reader
    design = {re.sub(r"^jdi-", "", r) for _, _, v in manifest.fillers(manifest.manifests(tolerant=True), "design.roles")
              for r in (v if isinstance(v, list) else [])}
    return {**dict.fromkeys(design, roles.DESIGN_PHASE), **roles.PHASE}


def progress(project: Path, s: dict) -> tuple[float | None, float, str]:
    """How far a stage's task is: (its «Now» place as a share of the final phase — `result.md` — 1, no «Now» — 0, a form
    not understood or a plan that does not parse — None: unknown; the share of its plan rows done or deferred; a label)."""
    d = stage_dir(folder(project, s), s["stage"])
    if (d / "result.md").is_file():
        return 1.0, 1.0, "result written"
    phase, label = 0.0, "no «Now»"
    for name in journal.STATE_FILES:
        try:
            now = journal.now_line((d / name).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if now is None:
            continue
        label = now[0] if isinstance(now, tuple) else "«Now» off-format"
        n = re.search(r"\d", label) if isinstance(now, tuple) else None
        step = re.sub(r"^jdi-|:.*$", "", label.split(None, 1)[-1].lower()) if isinstance(now, tuple) and not n else ""
        phase = (1.0 if label == "done" else int(n.group()) / (5 if name == "bug.md" else 8) if n
                 else phases[step] / 8 if step in (phases := step_phase()) else None)
        break
    share, rows = 0.0, ""
    try:
        sys.path.insert(0, str(DF / "tools" / "plan"))
        import plan  # noqa: PLC0415 — the plan table's owner
        st = [t[-1] for t in plan.parse((d / "plan.md").read_text(encoding="utf-8", errors="replace"), full=True)]
        done = sum(plan.starts(x, "plan.status.done") or plan.starts(x, "plan.status.deferred") for x in st)
        share, rows = (done / len(st), f", plan {done}/{len(st)}") if st else (0.0, "")
    except FileNotFoundError:
        pass
    except Exception:  # noqa: BLE001 — any broken plan: progress unknown, the watch goes on
        phase, rows = None, ", plan unreadable"
    return phase, share, label + rows + ("" if phase is not None else " — progress unknown")


def add_decision(dec: Path, name: str, text: str, stages: str, who: str):
    text = text.replace("|", "/").replace("\n", " ").strip()
    if not dec.is_file():
        dec.write_text(DECISIONS.format(name=name), encoding="utf-8")
    with dec.open("a", encoding="utf-8") as f:
        f.write(f"| {date.today().isoformat()} | {text} | {stages} | {who} |\n")


def seed_start_check(dec: Path, dst: Path, stage_name: str) -> str:
    """The program's last `start-check:` decision (`tools/git/sync.py`, the one reader and writer of the record) into the new
    stage's `answers.md`: the stage stops on the start check only when the base moved again. Returns the record line or ''."""
    sys.path.insert(0, str(DF / "tools" / "git"))
    from sync import read_records, write_record  # noqa: PLC0415
    try:
        recs = read_records(dec.read_text(encoding="utf-8"))
    except OSError:
        return ""
    if not recs:
        return ""
    choice, ref, sha = recs[-1]
    answers = stage_dir(dst, stage_name) / "answers.md"
    try:
        if any(r[2] == sha for r in read_records(answers.read_text(encoding="utf-8"))):
            return ""
    except OSError:
        pass
    return write_record(answers, stage_name, choice, ref, sha)


def git_(d: Path, *a: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *a], cwd=d, capture_output=True, text=True)


def dirty(d: Path) -> list[str]:
    """Uncommitted paths of a copy, task artifacts and framework files out (they are never committed), untracked rebuilt
    outputs too (`__pycache__`, slot `structure.rebuildable`)."""
    extra, globs = runtime_dirs(d), rebuilt_globs(d)
    return [ln[3:] for ln in git_(d, "status", "--porcelain", "--untracked-files=all").stdout.splitlines()
            if not own(ln[3:].strip('"'), extra) and not (ln[:2] == "??" and rebuilt(ln[3:].strip('"'), globs, d))]


def rebuilt_globs(root: Path) -> tuple[str, ...]:
    return (*REBUILT, *module_cmds(root, "structure.rebuildable"))


def rebuilt(rel: str, globs: tuple[str, ...], root: Path | None = None) -> bool:
    """A path under a rebuilt output: a part matches a glob and, with `root`, that folder has no tracked file in git (a
    committed `dist/` or a source folder named like an output — real work, not junk)."""
    parts = Path(rel).parts
    for i, x in enumerate(parts):
        if any(fnmatch.fnmatchcase(x, g) for g in globs):
            if root is None or i == len(parts) - 1:
                return True  # a file named like an output (`x.tsbuildinfo`, `.DS_Store`)
            prefix = "/".join(parts[:i + 1])
            r = subprocess.run(["git", "ls-files", "--", prefix], cwd=root, capture_output=True, text=True)
            return r.returncode == 0 and not r.stdout.strip()
    return False


def merge_rows(prog: dict) -> list[dict]:
    log = prog["path"].parent / MERGES
    return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()] if log.is_file() else []


def pending_red(project: Path, prog: dict) -> dict | None:
    """The latest merge whose check was not green, not undone and still in the base: the next merge waits for it."""
    rows = merge_rows(prog)
    undone = {r.get("undone") for r in rows}
    for r in reversed(rows):
        if r.get("merge") and r.get("check") != "green" and r["merge"] not in undone and not r.get("rechecked") \
                and git_(project, "merge-base", "--is-ancestor", r["merge"], "HEAD").returncode == 0:
            return r
        if r.get("merge") and r.get("check") == "green":
            return None
        if r.get("rechecked"):
            undone.add(r["rechecked"])
    return None


def deps_merged(prog: dict, s: dict) -> list[str]:
    st = {x["stage"]: x for x in prog["stages"]}
    out = []
    for d in s["deps"]:
        n, _, need = d.partition(":")
        have = st.get(n, {}).get("status")
        if not (have == "merged" or (need == "done" and have in ("done", "merged"))):
            out.append(f"{d} ({have})")
    return out


def merge_blockers(project: Path, prog: dict, s: dict) -> list[str]:
    root, out = folder(project, s), []
    if s["kind"] != "worktree":
        return ["a repository stage — nothing to merge into the base: `mark merged` once it is published"]
    if s["status"] != "done":
        out.append(f"status {s['status']} — merge takes a done stage")
    if deps_merged(prog, s):
        out.append("dependencies not merged: " + ", ".join(deps_merged(prog, s)))
    if not root.is_dir():
        return out + ["no copy folder"]
    if dirty(root):
        out.append("the stage copy has uncommitted changes: " + ", ".join(dirty(root)[:SHOW]))
    br = git_(root, "branch", "--show-current").stdout.strip()
    if br != branch(prog, s):
        out.append(f"the stage copy is on «{br or 'detached HEAD'}», not on its branch «{branch(prog, s)}»")
    elif git_(root, "rev-list", "--count", f"{fork(root, prog['base'])}..HEAD").stdout.strip() in ("", "0"):
        if any(r["stage"] == s["stage"] and r.get("merge") for r in merge_rows(prog)):
            out.append("already in the base — `merge <stage> --recheck --run` (the full check again, green — merged)")
        else:
            out.append("the stage branch has no commits of its own — commit the stage first («Order», item 5)")
    out += base_blockers(project, prog)
    return out


def base_blockers(project: Path, prog: dict) -> list[str]:
    out = []
    cur = git_(project, "branch", "--show-current").stdout.strip()
    if cur != prog["base"]:
        out.append(f"the main copy is on «{cur or 'detached HEAD'}», not on the Base branch «{prog['base']}» "
                   "(Base for merging — a branch name)")
    if dirty(project):
        out.append("the main copy has uncommitted changes: " + ", ".join(dirty(project)[:SHOW]))
    for f, what in (("MERGE_HEAD", "a merge"), ("rebase-merge", "a rebase"), ("rebase-apply", "a rebase"),
                    ("CHERRY_PICK_HEAD", "a cherry-pick")):
        if Path(project, git_(project, "rev-parse", "--git-path", f).stdout.strip()).exists():
            out.append(f"{what} is in progress in the main copy")
    red = pending_red(project, prog)
    if red:
        out.append(f"the merge of {red['stage']} is in the base with a {red['check']} check — fix it and "
                   f"`merge {red['stage']} --recheck --run`, or `merge {red['stage']} --undo --run`")
    return out


def check_cmd(project: Path, pre: str, name: str) -> list[str]:
    own_cmd = os.environ.get("DF_MERGE_CHECK")
    if own_cmd:
        return ["sh", "-c", own_cmd]
    sc = project / ".jdi" / "framework" / "tools" / "selfcheck" / "selfcheck.py"
    sc = sc if sc.is_file() else DF / "tools" / "selfcheck" / "selfcheck.py"
    return [sys.executable, str(sc), str(project), "--task", f"parallel-{name}", "--base", pre, "--full"]


INSTALL_SEC = 1800  # one dependency install at most


def install_deps(root: Path, files: list[str] | None, run: bool) -> str | None:
    """Slot `verify.install` of the copy's modules (`DF_INSTALL_CMD` — tests), each with the changed files on stdin, under
    `nice` like the stage sessions; printed, run with `run`. None — installed or nothing to do; else — what failed."""
    own = os.environ.get("DF_INSTALL_CMD")
    for c in [own] if own else module_cmds(root, "verify.install"):
        print(f"$ {c}  # dependencies: stdin — the changed files")
        if not run:
            continue
        try:
            r = subprocess.run(["nice", "-n", "10", "sh", "-c", c], cwd=root, input="".join(f + "\n" for f in files or []),
                               capture_output=True, text=True, timeout=INSTALL_SEC)
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"`{c}`: {e}"
        for x in (r.stdout + r.stderr).strip().splitlines()[-SHOW:]:
            print(f"  {x[:200]}")
        if r.returncode:
            return f"`{c}` exit {r.returncode}"
    return None


def checked_after_install(project: Path, pre: str, cmd: list[str]) -> tuple[str, list[str]]:
    """The full check on the base after installing the dependencies the change since `pre` brought; the install failed —
    «not run» (the check would build on stale dependencies)."""
    files = git_(project, "diff", "--name-only", pre, "HEAD").stdout.splitlines()
    why = install_deps(project, files, True)
    if why:
        return "not run", [f"dependencies not installed: {why} — install them, then `merge <stage> --recheck --run`"]
    return run_check(cmd, project)


def merge(project: Path, prog: dict, a) -> int:
    name = prog["path"].parent.name
    log = prog["path"].parent / MERGES
    if not a.args:
        order = [s for s in prog["stages"] if s["status"] == "done"]
        ok = [s for s in order if not merge_blockers(project, prog, s)]
        print(f"ready to merge: {', '.join(s['stage'] for s in ok) or 'none'}")
        for s in order:
            if s not in ok:
                print(f"  {s['stage']}: " + "; ".join(merge_blockers(project, prog, s))[:300])
        return 0
    s = stage(prog, a.args[0])
    if a.undo:
        row = next((r for r in reversed(merge_rows(prog)) if r["stage"] == s["stage"] and r.get("merge")), None)
        head = git_(project, "rev-parse", "HEAD").stdout.strip()
        cur = git_(project, "branch", "--show-current").stdout.strip()
        why = ("no recorded merge of this stage" if not row else
               f"the main copy is on «{cur}», not on Base «{prog['base']}»" if cur != prog["base"] else
               "the merge is no longer HEAD of the main copy" if head != row["merge"] else
               "the main copy has uncommitted changes" if dirty(project) else
               "the merge commit is on a remote — revert it instead" if git_(project, "branch", "-r", "--contains",
                                                                             row["merge"]).stdout.strip() else "")
        if why:
            print(f"undo refused: {why}")
            return 1
        print(f"$ git reset --keep {row['pre']}")
        if not a.run:
            print("printed only — `--run` after the user's «yes»")
            return 0
        r = git_(project, "reset", "--keep", row["pre"])  # local edits to files the merge did not touch stay; else refused
        if r.returncode:
            print(f"undo refused by git (local edits in files of the merge): {(r.stderr or r.stdout).strip()[-300:]}")
            return 1
        if s["status"] == "merged":
            write_table(load(project, name), stage(load(project, name), s["stage"]), "done")
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(journal_row(project, {"stage": s["stage"], "undone": row["merge"], "date": date.today().isoformat()})) + "\n")
        print(f"{s['stage']}: merge undone, the base is back at {row['pre'][:10]}; status done")
        return 0
    if a.recheck:
        return recheck(project, prog, s, a, log)
    bl = merge_blockers(project, prog, s)
    if bl:
        print(f"merge {s['stage']} refused:" + "".join(f"\n  {x}" for x in bl))
        return 1
    for o in full_checks_running(project, prog, s):
        print(f"warning: {o} is running a full check now — merging {s['stage']} first makes {o} merge the base and "
              f"check again; merge {o} first if it is about to finish")
    br = branch(prog, s)
    pre = git_(project, "rev-parse", "HEAD").stdout.strip()
    msg = f"Merge {s['stage']}: {merge_title(project, prog, s)}"
    cmds = [["git", "-C", str(project), "merge", "--no-ff", br, "-m", msg], check_cmd(project, pre, name)]
    print("$ " + " ".join(shlex.quote(x) for x in cmds[0]))
    install_deps(project, None, False)
    print("$ " + " ".join(shlex.quote(x) for x in cmds[1]))
    if not a.run:
        print("printed only — `--run` after the user's «yes» to this merge")
        return 0
    tip = git_(project, "rev-parse", br).stdout.strip()  # the stage tip merged: new commits during the check — merge again
    r = git_(project, "merge", "--no-ff", br, "-m", msg)
    if r.returncode:
        files = git_(project, "diff", "--name-only", "--diff-filter=U").stdout.split()
        if not files:
            print(f"merge failed, not a conflict — the base unchanged: {(r.stderr or r.stdout).strip()[-400:]}")
            return 1
        git_(project, "merge", "--abort")
        print(f"conflict — merge aborted, the base unchanged; files: {', '.join(files[:SHOW])}\n"
              f"next: `parallel.py sync {name}` brings the base into the stage, it resolves there, then merge again")
        return 1
    head = git_(project, "rev-parse", "HEAD").stdout.strip()
    verdict, tail = checked_after_install(project, pre, cmds[1])
    flaky = []
    if verdict == "red" and not os.environ.get("DF_MERGE_CHECK"):
        verdict, tail, flaky = rerun_under_load(project, pre, name, verdict, tail)
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(journal_row(project, {"stage": s["stage"], "pre": pre, "merge": head, "check": verdict,
                                                 **({"flaky": flaky} if flaky else {}), "date": date.today().isoformat()})) + "\n")
    if flaky:
        print(f"flaky under load: {', '.join(flaky[:SHOW])} — red in the full check on a loaded machine, green when rerun "
              "alone; into the report as «flaky under load», the cause is hunted like a bug (testing.md, flaky test)")
    print(f"merged {br} into {prog['base']} ({head[:10]}); full check: {verdict}" + "".join(f"\n  {x[:200]}" for x in tail))
    if verdict != "green":
        print(f"{s['stage']} stays done: the merge commit is local, not pushed; the next merge waits for it. Fix on top "
              f"of the base (a fresh stage session or `/jdi-fix`), then `parallel.py merge {name} {s['stage']} --recheck "
              f"--run`; or `--undo --run` on the user's «yes»")
        return 1
    late = git_(project, "rev-list", "--count", f"{tip}..{br}").stdout.strip()
    if late not in ("", "0"):
        print(f"{s['stage']}: branch has {late} new commit{'s' * (late != '1')} since the merge — merge again "
              f"(`parallel.py merge {name} {s['stage']} --run`); the stage stays done")
        return 1
    fresh = load(project, name)
    write_table(fresh, stage(fresh, s["stage"]), "merged")
    print(f"{s['stage']}: merged. next: `parallel.py sync {name}` (the started stages take the base), `ready`; "
          f"`parallel.py cleanup {name} {s['stage']}` removes its copy")
    return 0


def merge_title(project: Path, prog: dict, s: dict) -> str:
    """Short merge-commit subject: the first heading of the stage's `result.md`, else the first sentence of its task,
    at most 72 characters (the map's task text runs to hundreds with paths)."""
    results = [r for p in workdir.task_prefixes() for r in folder(project, s).glob(f"{p}*/result.md")] if s.get("folder") else []
    for res in sorted(results, key=lambda x: -x.stat().st_mtime):
        head = next((ln.lstrip("# ").strip() for ln in res.read_text(encoding="utf-8").splitlines() if ln.startswith("#")), "")
        if head:
            return head[:72]
    first = re.split(r"(?<=[.;!?])\s|\s[—–]\s|\n", s.get("task", "").strip(), maxsplit=1)[0].strip()
    return first if len(first) <= 72 else first[:71].rsplit(" ", 1)[0] + "…"


LOAD_RERUN = 3  # load average over this many times the cores — a red full check is rerun on the failed files only


def rerun_under_load(project: Path, pre: str, name: str, verdict: str, tail: list[str], runner=None):
    """A red merge check on a loaded machine (timeouts of web tests under load): the failed files alone once more; green —
    («green», tail, the files) to report as flaky under load; otherwise the verdict as it was. Only when every new failure
    names an existing file."""
    cores, load = cores_load()
    sys.path.insert(0, str(DF / "tools" / "journal"))
    import journal as checks  # noqa: PLC0415 — the check journal's owner
    jr = checks.check_path(workdir.task_dir(project, f"parallel-{name}"))
    if load <= LOAD_RERUN * cores or not jr.is_file():
        return verdict, tail, []
    try:
        new = json.loads(jr.read_text(encoding="utf-8").splitlines()[-1]).get("new", [])
    except (ValueError, IndexError):
        return verdict, tail, []
    tokens = [re.sub(r":\d+(:\d+)?:?$", "", x.split(": ", 1)[-1].split(" ")[0].removeprefix("./")) for x in new]
    if not tokens or not all((project / f).is_file() for f in tokens):
        return verdict, tail, []
    files = sorted(set(tokens))
    cmd = check_cmd(project, pre, name)[:-1] + ["--files", *files]
    print(f"red on a loaded machine (load {load:g}, {cores} cores) — the failed files once more: {', '.join(files[:SHOW])}")
    v, t = (runner or run_check)(cmd, project)
    return (v, t, files) if v == "green" else (verdict, tail, [])


def run_check(cmd: list[str], project: Path) -> tuple[str, list[str]]:
    """green / red / not run: exit 1 with a Python error (`sys.exit("…")`, a traceback) — the check did not run."""
    c = subprocess.run(cmd, cwd=project, capture_output=True, text=True)
    out = (c.stdout + c.stderr).strip()
    crashed = c.returncode == 1 and ("Traceback (most recent call last)" in out or not c.stdout.strip())
    verdict = "green" if c.returncode == 0 else "red" if c.returncode == 1 and not crashed else "not run"
    return verdict, out.splitlines()[-8:]


def recheck(project: Path, prog: dict, s: dict, a, log: Path) -> int:
    """After «fix on top»: the stage's merge is in the base — the full check again; green — merged."""
    name = prog["path"].parent.name
    row = next((r for r in reversed(merge_rows(prog)) if r["stage"] == s["stage"] and r.get("merge")), None)
    if not row or git_(project, "merge-base", "--is-ancestor", row["merge"], "HEAD").returncode:
        print(f"recheck refused: no merge of {s['stage']} in the base")
        return 1
    bl = [b for b in base_blockers(project, prog) if not b.startswith(f"the merge of {s['stage']} ")]
    if bl:
        print("recheck refused:" + "".join(f"\n  {x}" for x in bl))
        return 1
    cmd = check_cmd(project, row["pre"], name)
    install_deps(project, None, False)
    print("$ " + " ".join(shlex.quote(x) for x in cmd))
    if not a.run:
        print("printed only — `--run`")
        return 0
    verdict, tail = checked_after_install(project, row["pre"], cmd)
    print(f"full check: {verdict}" + "".join(f"\n  {x[:200]}" for x in tail))
    if verdict != "green":
        return 1
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(journal_row(project, {"stage": s["stage"], "rechecked": row["merge"], "check": "green",
                                                 "date": date.today().isoformat()})) + "\n")
    fresh = load(project, name)
    write_table(fresh, stage(fresh, s["stage"]), "merged")
    print(f"{s['stage']}: merged; `parallel.py cleanup {name} {s['stage']}` removes its copy")
    return 0


def sync(project: Path, prog: dict, a, dec: Path) -> int:
    name, code = prog["path"].parent.name, 0
    for s in prog["stages"]:
        root = folder(project, s)
        if s["kind"] != "worktree" or s["status"] not in STARTED or not root.is_dir():
            continue
        behind = git_(root, "rev-list", "--count", f"HEAD..{prog['base']}").stdout.strip()
        if behind in ("", "0"):
            continue
        if s["status"] in ("running", "paused"):
            print(f"{s['stage']}: {s['status']}, {behind} commit(s) behind — a decisions row «sync», it merges at its "
                  "next boundary (a paused one — after «resume»)")
            if a.run:
                add_decision(dec, name, f"sync {s['stage']}: the base moved — at your next boundary `git merge "
                             f"{prog['base']}`, resolve conflicts in your files (another stage's code — ask), rerun "
                             "your gates", s["stage"], "coordinator")
            continue
        print(f"{s['stage']}: {s['status']}, {behind} commit(s) behind — $ git -C {shlex.quote(str(root))} merge --no-edit {prog['base']}")
        if not a.run:
            continue
        if dirty(root):
            print("  refused: uncommitted changes in the copy")
            code = 1
            continue
        r = git_(root, "merge", "--no-edit", prog["base"])
        if r.returncode:
            files = git_(root, "diff", "--name-only", "--diff-filter=U").stdout.split()
            git_(root, "merge", "--abort")
            print(f"  conflict — aborted; files: {', '.join(files[:SHOW]) or '?'} — the stage resolves them in a session")
            code = 1
        else:
            print("  merged")
    if not a.run:
        print("printed only — `--run` after the user's «yes»")
    return code


def merged(project: Path, root: Path, base: str) -> bool:
    """The copy's branch is in the base and has work of its own: a clean tree and commits after its fork point (a done
    stage not yet committed has its tip at the fork point — not merged)."""
    git = lambda d, *a: subprocess.run(["git", *a], cwd=d, capture_output=True, text=True)  # noqa: E731
    br = git(root, "branch", "--show-current").stdout.strip()
    if not br or git(root, "status", "--porcelain").stdout.strip():
        return False
    if git(project, "merge-base", "--is-ancestor", br, base).returncode:
        return False
    point = git(project, "merge-base", "--fork-point", base, br).stdout.strip()
    return bool(point) and point != git(project, "rev-parse", br).stdout.strip()


def adopt(project: Path, a) -> int:
    """Rows for folders of a program started by hand (see the docstring)."""
    if not a.args or (a.stage and len(a.args) != 1):
        sys.exit("adopt <name> <folder>... [--stage S — one folder]")
    prog_path, dec_path = paths(project, a.name)
    prog_path.parent.mkdir(parents=True, exist_ok=True)
    for p, t in ((prog_path, TEMPLATE), (dec_path, DECISIONS)):
        if not p.exists():
            p.write_text(t.format(name=a.name), encoding="utf-8")
    prog = load(project, a.name)
    have = {str(folder(project, s)) for s in prog["stages"]}
    names = {s["stage"] for s in prog["stages"]}
    rows, heads, code = [], [], 0
    for arg in a.args:
        root = (project / arg).resolve() if not Path(arg).is_absolute() else Path(arg).resolve()
        rel = os.path.relpath(root, project)
        if not root.is_dir():
            print(f"{rel}: no folder — skipped")
            code = 1
            continue
        if str(root) in have:
            print(f"{rel}: already in the table — skipped")
            continue
        kind = "worktree" if (root / ".git").is_file() else "repo"
        tasks = [t for t in journal.collect(root) if t["status"] != journal.NO_STATUS]
        if a.stage:
            t = next((t for t in tasks if t["key"] == a.stage), {"key": a.stage, "status": ""})
        else:
            open_ = [t for t in tasks if t["status"] != journal.DONE]
            if len(open_) > 1:
                print(f"{rel}: several unfinished tasks ({', '.join(t['key'] for t in open_[:SHOW])}) — --stage")
                code = 1
                continue
            t = (open_ or sorted(tasks, key=lambda x: -x["mtime"]) or [None])[0]
            if t is None:
                print(f"{rel}: no task in {workdir.TASKS_REL} — --stage")
                code = 1
                continue
        key = t["key"]
        if key in names or not REF_RE.match(key):
            print(f"{rel}: stage «{key}» {'already in the table' if key in names else 'not a valid name'} — --stage")
            code = 1
            continue
        status = "running"
        if t["status"] == journal.DONE:
            status = "done"
            if kind == "worktree" and merged(project, root, prog["base"]):
                status = "merged"
        req = stage_dir(root, key) / "requirements.md"
        head = re.search(r"^#\s+(.+)$", req.read_text(encoding="utf-8"), re.M) if req.is_file() else None
        task = (head.group(1) if head else key).replace("|", "/").strip()[:120]
        rows.append(f"| {key} | {task} | {rel} | {kind} | — | — | {status} |")
        names.add(key)
        br = git_(root, "branch", "--show-current").stdout.strip() if kind == "worktree" else ""
        if br and br != prog["prefix"] + key:
            heads.append(f"Branch of {key}: {br}")
        print(f"{rel}: stage {key} ({kind}, {status})")
    if rows:
        lines = prog["text"].splitlines()
        at = max([s["line"] for s in prog["stages"]] or [prog["header"] + 1])  # after the last row or the separator
        lines = lines[:at + 1] + rows + lines[at + 1:]
        if heads:  # after the program's header lines, before the table: `merge` and `setup` take these branches
            top = [i for i, x in enumerate(lines[:prog["header"]]) if re.match(r"(?:Base|At once|Branch prefix|Branch of \S+):", x)]
            lines[(top[-1] + 1 if top else 1):(top[-1] + 1 if top else 1)] = heads
            print("branches: " + "; ".join(heads))
        prog["path"].write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{prog_path}: {len(rows)} row(s) added — fill «Depends on» and «Ranges», then `parallel.py check`")
    return code


REINSTALL = (".jdi/framework/", ".jdi/tmp/", ".jdi/state/", ".jdi/map/", ".jdi/intro-shown")  # reinstalled or rebuilt, not lost
REBUILT = ("__pycache__", "*.pyc", ".pytest_cache", ".DS_Store")  # interpreter, test runner and OS leftovers anywhere; a stack's — slot `structure.rebuildable`
LINE_SETS = (".jdi/.gitignore",)  # written by install.sh in each copy: the same lines in any order — not lost


def lines_set(p: Path) -> set[str]:
    return {x.strip() for x in p.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()}
MERGED = tuple(f".jdi/{n}" for n, s in json.loads((DF / "tools" / "data" / "registry.json").read_text(encoding="utf-8"))["files"].items()
               if s.get("merge_on_cleanup"))  # the copy's data journals: their rows go into the main copy's (cleanup step 2)


def merge_journal(src: Path, dst: Path) -> int:
    """Rows of the copy's journal missing from the main copy's one — appended (a row compared as a whole). Returns the count."""
    have = set(dst.read_text(encoding="utf-8", errors="replace").splitlines()) if dst.is_file() else set()
    new = [x for x in src.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip() and x not in have]
    if new:
        dst.parent.mkdir(parents=True, exist_ok=True)
        lead = "\n" if dst.is_file() and dst.stat().st_size and not dst.read_bytes().endswith(b"\n") else ""
        with dst.open("a", encoding="utf-8") as f:
            f.write(lead + "".join(x + "\n" for x in new))
    return len(new)


def leftovers(project: Path, root: Path, s: dict) -> list[str]:
    """Untracked and ignored paths of a stage copy that `worktree remove` would lose: all but its own task artifacts,
    `.env*` (backed up), dependency folders, the framework copy and runtime role copies, settings equal to the main copy's,
    `.jdi/.gitignore` whose lines the main copy's has (any order)."""
    keep = (*(f"{p}{s['stage']}/" for p in workdir.task_prefixes()), *REINSTALL, *MERGED, *runtime_dirs(root))
    globs = rebuilt_globs(root)

    def lost(rel: str) -> bool:
        if rel.startswith(keep) or Path(rel).name.startswith(".env") or {"node_modules", "vendor", ".git"} & set(Path(rel).parts) \
                or rebuilt(rel, globs, root):
            return False
        if rel.startswith(".jdi/") and Path(rel).name in SETTINGS and (project / rel).is_file():
            return (project / rel).read_bytes() != (root / rel).read_bytes()
        if rel in LINE_SETS and (project / rel).is_file():
            return not lines_set(root / rel) <= lines_set(project / rel)  # a line the main copy lacks — lost
        return True
    out = []
    for ln in git_(root, "status", "--porcelain", "--untracked-files=all", "--ignored").stdout.splitlines():
        if ln[:2] not in ("??", "!!"):
            continue
        rel = ln[3:].strip('"')
        if not rel.endswith("/"):
            out += [rel] if lost(rel) else []
            continue
        for d, dirs, names in os.walk(root / rel):  # an ignored folder shown whole: what inside is not reinstallable
            drel = os.path.relpath(d, root).replace(os.sep, "/") + "/"
            dirs[:] = [x for x in dirs if lost(drel + x + "/")]
            out += [drel + n for n in names if lost(drel + n)]
    return sorted(set(out))


def cleanup(project: Path, prog: dict, s: dict, run: bool) -> int:
    """A merged worktree stage: its task artifacts into the main copy, ignored `.env*` backed up, the worktree removed."""
    name, root = prog["path"].parent.name, folder(project, s)
    why = ("not a worktree stage — its own repository stays" if s["kind"] != "worktree" else
           f"status {s['status']} — cleanup takes a merged stage" if s["status"] != "merged" else
           "no copy folder — already removed" if not root.is_dir() else "")
    if not why:
        st = session_state(project, s)
        age = files_age(project, s) if st is None else None
        left = leftovers(project, root, s)
        why = ("a session is alive or working in the copy — wait until it ends and its window is closed"
               if st and (st.get("alive") or st.get("busy")) else
               f"no session state and its files changed {age} min ago — a session may still work" if age is not None
               and age < BUSY_MIN else
               "uncommitted changes: " + ", ".join(dirty(root)[:SHOW]) if dirty(root) else
               "HEAD is on no branch — its commits would be lost" if not git_(root, "for-each-ref", "--contains", "HEAD",
                                                                           "refs/heads").stdout.strip() else
               "files that would be lost (not this stage's artifacts, .env or reinstallable): " + ", ".join(left[:SHOW])
               + (f" … {len(left) - SHOW} more" if len(left) > SHOW else "") if left else "")
    if why:
        print(f"cleanup {s['stage']} refused: {why}")
        return 1
    try:
        src, dst = stage_dir(root, s["stage"]), workdir.task_dir(project, s["stage"])
    except ValueError as e:
        print(f"cleanup {s['stage']} refused: {e}")
        return 1
    files, links = [], []  # regular files only: a link (to a file outside the copy) is never followed or copied
    for d, dirs, names in os.walk(src) if src.is_dir() and not src.is_symlink() else []:
        links += [Path(d) / x for x in [*dirs, *names] if (Path(d) / x).is_symlink()]
        dirs[:] = [x for x in dirs if not (Path(d) / x).is_symlink()]
        files += [Path(d) / x for x in names if not (Path(d) / x).is_symlink()]
    for lk in links:
        print(f"skipped link {lk.relative_to(src)} — not copied")
    clash = [str(f.relative_to(src)) for f in files
             if (dst / f.relative_to(src)).is_file() and (dst / f.relative_to(src)).read_bytes() != f.read_bytes()]
    if clash:
        print(f"cleanup {s['stage']} refused: {dst} has different files: {', '.join(clash[:SHOW])} — compare them first")
        return 1
    env = [x for x in git_(root, "ls-files", "--others", "--ignored", "--exclude-standard").stdout.splitlines()
           if Path(x).name.startswith(".env")]
    bak = project / ".jdi" / "backup" / f"{name}-{s['stage']}"
    print(f"1. copy {len(files)} file(s) of {src.relative_to(root).as_posix()}/ into {workdir.TASKS_REL}/{s['stage']}/ of the main "
          f"copy (same ones skipped)")
    journals = [j for j in MERGED if (root / j).is_file()]
    print(f"2. back up {len(env)} ignored .env file(s) into {bak} (mode 700)" if env else "2. no ignored .env files")
    print("   rows of " + ", ".join(journals) + " — into the main copy's (missing ones appended)" if journals else
          "   no data journals in the copy")
    print(f"3. $ git -C {shlex.quote(str(project))} worktree remove --force {shlex.quote(str(root))} — the branch "
          f"{branch(prog, s)} stays")
    if not run:
        print("printed only — `--run` on the user's «yes»")
        return 0
    for f in files:
        (dst / f.relative_to(src)).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst / f.relative_to(src))
    for x in env:
        (bak / x).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / x, bak / x)
    for d in [bak, *(q for q in bak.rglob("*") if q.is_dir())] if env else []:
        d.chmod(0o700)
    for j in journals:
        print(f"{j}: {merge_journal(root / j, project / j)} row(s) into the main copy")
    r = git_(project, "worktree", "remove", "--force", str(root))
    if r.returncode:
        print(f"worktree not removed (artifacts copied): {(r.stderr or r.stdout).strip()[-300:]}")
        return 1
    print(f"{s['stage']}: copy removed; artifacts in {dst}" + (f", .env in {bak}" if env else ""))
    return 0


BUSY_MIN = 3  # the stage's session or its files changed this recently — the old session is still working
LAUNCH_GRACE_MIN = 5  # a launch this recent whose session has not shown up yet — its window may still be opening
HEAVY_SEC = 300  # watch: session and machine checks this often; the program files — every --interval
WATCH = {"stale_min": 45, "lock_min": 60, "load_min": 10, "question_min": 30, "checks": [],  # `parallel_watch` of .jdi/settings.json
         "disk_gb": machine_facts.DEFAULTS["disk_warn_gb"], "load_x": machine_facts.DEFAULTS["load_warn_x"],
         "cache_gb": machine_facts.DEFAULTS["cache_gb"]}  # these three — section `machine` (`watch` reads `thresholds`)
CACHE_SEC = 3600  # watch: build cache sizes this often (`du` of a large cache takes a while)
SECRET_KEYS = {"password", "pass", "pwd", "passwd", "secret", "token", "sslpassword"}


def pdir(project: Path, name: str) -> Path:
    """The program folder (`workdir.parallel_dir`) of the main copy; a bad name — exit with the reason."""
    try:
        return workdir.parallel_dir(project, name)
    except ValueError as e:
        sys.exit(str(e))


STOP_NAME = "restart-requested.json"  # `.jdi/state/` of the stage folder: its pre-action hook launches no agent


def clear_request(project: Path, name: str, s: dict):
    (pdir(project, name) / "restart" / f"{s['stage']}.json").unlink(missing_ok=True)
    for q in state_paths(folder(project, s), STOP_NAME):
        q.unlink(missing_ok=True)


def merges_rows(program_dir: Path) -> list[dict]:
    """Rows of a program's `merges.jsonl` (merge verdicts)."""
    return [r for r in (json_lines(program_dir / MERGES)) if isinstance(r, dict)]


def events_rows(program_dir: Path) -> list[dict]:
    """Rows of a program's `events.jsonl` (stage events)."""
    return [r for r in (json_lines(program_dir / EVENTS)) if isinstance(r, dict)]


def json_lines(path: Path) -> list:
    out = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def setting(project: Path, key: str) -> dict:
    sys.path.insert(0, str(DF / "tools" / "modules"))
    import settings  # noqa: PLC0415 — `.jdi/settings.json`'s owner
    return settings.section(project, key)


def slot_cmds(project: Path, slot: str) -> list[str]:
    """Commands of a slot of the project's runtime module (none — the runtime does not do it)."""
    try:
        import session  # noqa: PLC0415 — tools/usage: the runtime slot commands
        return session.runtime_cmds(project, slot)
    except Exception:  # noqa: BLE001 — no module list or manifests: no slot
        return []


def module_cmds(root: Path, slot: str) -> list[str]:
    """Commands (or markers) of a slot over every module of the copy and its chain, placeholders of the project filled."""
    try:
        sys.path.insert(0, str(DF / "tools" / "modules"))
        from manifest import project_slot  # noqa: PLC0415 — the module list's owner
        import session  # noqa: PLC0415 — tools/usage: placeholder filling
        return [session.fill(c, root) for c in project_slot(root, slot)]
    except Exception:  # noqa: BLE001 — no module list or manifests: no slot
        return []


def last_json(cmd: str, timeout: int = 60):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (subprocess.SubprocessError, ValueError, IndexError):
        return None
    return d if isinstance(d, dict) else None


def session_state(project: Path, s: dict) -> dict | None:
    """The slot `runtime.session-state` for the stage folder: {alive, pids, idle_min, busy, agents_running,
    waiting_permission, pending_tool, pending_id}; no slot or it failed — None (judge by the files, ask the user)."""
    fake = os.environ.get("DF_SESSION_STATE")  # tests: JSON {stage: state}; `none` — no slot
    if fake is not None:
        return None if fake == "none" else (json.loads(fake) or {}).get(s["stage"])
    cmds = slot_cmds(project, "runtime.session-state")
    if not cmds:
        return None
    import session  # noqa: PLC0415
    return last_json(session.fill(cmds[0], project).replace("<folder>", shlex.quote(str(folder(project, s)))))


def session_line(st: dict) -> str:
    if not st.get("alive"):
        return "session: no process in the folder"
    idle = st.get("idle_min")
    line = "session: alive" + (f", idle {idle:g} min" if isinstance(idle, (int, float)) else "")
    line += f", agents running {st['agents_running']}" if st.get("agents_running") else ""
    if st.get("waiting_permission"):
        line += f"; WAITING in its window ({st.get('pending_tool') or '?'}: a permission prompt or a question) — tell the user"
    return line


def context_line(project: Path, s: dict) -> str | None:
    """Context of the stage's session (slot `runtime.context` with --project <its folder>) against the restart threshold
    of `tools/usage/session.py`; no slot — None."""
    import session  # noqa: PLC0415
    root = folder(project, s)
    fake = os.environ.get("DF_CONTEXT")  # tests: JSON {stage: {tokens, window}}; `none` — no slot
    if fake is not None:
        if fake == "none":
            return None
        d = (json.loads(fake) or {}).get(s["stage"])
    else:
        cmds = slot_cmds(project, "runtime.context")
        if not cmds:
            return None
        d = last_json(session.fill(cmds[0], root))
    if not isinstance(d, dict) or not isinstance(d.get("tokens"), int):
        return "context: not measured"
    window = d.get("window") or session.session_window(root)
    limit = min(session.LIMIT, int(window * session.SHARE)) if window else session.LIMIT
    line = f"context: {d['tokens'] // 1000}K" + (f" of {window // 1000}K" if window else "")
    if d["tokens"] > limit or d.get("compacted"):
        return line + f" — over the restart threshold {limit // 1000}K: the stage restarts at its boundary"
    if d["tokens"] >= 0.8 * limit:
        return line + f" — near the threshold {limit // 1000}K: tell the stage to reach a boundary"
    return line


def restart_marks(project: Path, name: str) -> list[dict]:
    d = pdir(project, name) / "restart"
    out = []
    for f in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return out


def age_min(iso: str | None) -> int | None:
    try:
        return int((time.time() - datetime.fromisoformat(str(iso)).timestamp()) // 60)
    except ValueError:
        return None


def write_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def files_age(project: Path, s: dict) -> int | None:
    """Minutes since the stage's task files or uncommitted files changed (no session state: is the old one working?)."""
    root = folder(project, s)
    if not root.is_dir():
        return None
    paths = [p for p in stage_dir(root, s["stage"]).rglob("*")]
    paths += [root / ln[3:].strip('"') for ln in git_(root, "status", "--porcelain", "--untracked-files=all")
              .stdout.splitlines()]
    times = []
    for p in paths:
        try:
            times.append(p.stat().st_mtime)
        except OSError:
            continue
    return int((time.time() - max(times)) // 60) if times else None


def write_prompt(project: Path, prog: dict, s: dict, restart: bool) -> Path:
    p = state_path(folder(project, s), "parallel-restart.md" if restart else "parallel-prompt.md", write=True)
    text = prompt_text(project, prog, s)
    if restart:  # the command line stays first: a runtime reads a leading slash command only there
        first, _, rest = text.partition("\n\n")
        text = f"{first}\n\n{RESTART.format(key=s['stage'], tasks=workdir.TASKS_REL)}{rest}"
    p.write_text(text, encoding="utf-8")
    return p


def self_restart(project: Path, prog: dict, s: dict, req: dict, name: str) -> int:
    """A stage under a self-restarting runtime (env JDI_RUN_SIGNAL — Claude Code under `run.py`): the restart prompt and the
    restart-ready mark in its folder — its end-of-turn hook clears the context and types the line; no coordinator step."""
    p = write_prompt(project, prog, s, True)
    rel = p.relative_to(folder(project, s)).as_posix()
    nxt = f"/jdi {s['stage']} Read {rel} in full first — it is the whole request of this restarted program stage."
    write_json(state_path(folder(project, s), STOP_NAME, write=True), {**req, "program": name, "project": str(project), "self": True})
    write_json(state_path(folder(project, s), "restart-ready.json", write=True),
               {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "next": nxt})
    print(f"{s['stage']}: restarts itself (context) — end the turn now: no new agents; the session clears its context and "
          "continues from «Now» with the restart prompt; the coordinator does nothing")
    return 0


def just_launched(project: Path, name: str, s: dict, st: dict | None) -> str | None:
    """A launch recorded within LAUNCH_GRACE_MIN whose session has not shown up since (no process, no newer transcript):
    a second one now would make two sessions in one folder."""
    try:
        rec = json.loads((pdir(project, name) / "sessions" / f"{s['stage']}.json").read_text(encoding="utf-8"))
        at = datetime.fromisoformat(rec["time"]).timestamp()
    except (OSError, ValueError, KeyError, TypeError):
        return None
    ago = (time.time() - at) / 60
    if ago >= LAUNCH_GRACE_MIN:
        return None
    if st and (st.get("alive") or (isinstance(st.get("idle_min"), (int, float)) and st["idle_min"] < ago)):
        return None  # it showed up: the alive/busy rules decide
    return (f"launched {ago:.0f} min ago ({rec.get('mode')}) and its session has not shown up yet — its window may still "
            f"be opening; wait {LAUNCH_GRACE_MIN} min or ask the user")


def launch(project: Path, prog: dict, s: dict, mode: str, run: bool, check_alive: bool = True) -> int:
    """mode: fresh | restart (the restart prompt) | continue (the folder's last session)."""
    name = prog["path"].parent.name
    root = folder(project, s)
    if not root.is_dir():
        print(f"{s['folder']}: no folder — `parallel.py setup {name} {s['stage']} --run` first")
        return 1
    if check_alive:
        st = session_state(project, s)
        if st and st.get("alive"):
            print(f"launch {s['stage']} refused: a session is alive in {root} (pids {st.get('pids')}, idle "
                  f"{st.get('idle_min')} min) — one session per folder; to replace it — `parallel.py restart {name} "
                  f"{s['stage']}`")
            return 1
        why = just_launched(project, name, s, st)
        if why:
            print(f"launch {s['stage']} refused: {why}")
            return 1
    pf = None if mode == "continue" else write_prompt(project, prog, s, mode == "restart")
    tmpl = os.environ.get("DF_LAUNCH_CMD")  # tests: instead of the slot command
    if not tmpl:
        cmds = slot_cmds(project, "runtime.launch")
        if not cmds:
            print(f"no runtime.launch slot — the user starts a session in {root}" +
                  (f" with the prompt file {pf}" if pf else " and continues its last session («continue»)") +
                  f"; then `parallel.py mark {name} {s['stage']} running` (clears its restart request)")
            return 3
        import session  # noqa: PLC0415
        tmpl = session.fill(cmds[0], project)
    cmd = tmpl.replace("<folder>", shlex.quote(str(root))).replace("<prompt file>", shlex.quote(str(pf)) if pf else
                                                                    "--continue")
    print(f"$ {cmd}")
    if not run:
        print("printed only — `--run` opens the session (the command gets `JDI_PARALLEL_LAUNCH=1`: the launcher refuses a "
              "copy of this repository without it)")
        return 0
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, env={**os.environ, "JDI_PARALLEL_LAUNCH": "1"})
    out = (r.stdout + r.stderr).strip()
    if r.returncode:
        print(f"not opened (exit {r.returncode}): {out[-400:]}")
        if r.returncode == 3:
            print(f"launch exited 3 — start it by hand, then `parallel.py mark {name} {s['stage']} running` (clears its "
                  "restart request)")
        return 3 if r.returncode == 3 else 1
    write_json(pdir(project, name) / "sessions" / f"{s['stage']}.json",
               {"stage": s["stage"], "time": datetime.now().isoformat(timespec="seconds"), "mode": mode})
    clear_request(project, name, s)  # opened: the new session may launch agents
    print(f"{s['stage']}: session opened ({mode})" + (f"; next: `parallel.py mark {name} {s['stage']} running`"
                                                      if s["status"] == "planned" else ""))
    return 0


def restart(project: Path, prog: dict, s: dict, a, dec: Path) -> int:
    """A safe restart: what the slot sees is never overridden; `--old-closed` — only without the slot."""
    name = prog["path"].parent.name
    mark = pdir(project, name) / "restart" / f"{s['stage']}.json"
    try:
        req = json.loads(mark.read_text(encoding="utf-8")) if mark.is_file() else {}
    except (OSError, ValueError):
        req = {}
    if req.get("reason") and a.reason and a.reason != req["reason"]:
        print(f"restart {s['stage']} refused: the stage's request says «{req['reason']}» — drop --reason {a.reason}")
        return 1
    paused = s["status"] == "paused"
    reason = req.get("reason") or a.reason or ("resume" if paused else None)
    if reason not in ("context", "crash", "resume"):
        print(f"restart {s['stage']} refused: no restart request of the stage — `--reason context|crash`")
        return 1
    st = session_state(project, s)
    if st is None:
        age = files_age(project, s)
        if age is not None and age < BUSY_MIN:
            print(f"restart {s['stage']} refused: no session state (slot `runtime.session-state`) and its files changed "
                  f"{age} min ago — the old session may still work; wait")
            return 1
        if not a.old_closed:
            print(f"restart {s['stage']} refused: the old session cannot be seen (no slot `runtime.session-state`) — ask "
                  f"the user to close the stage's window, then `restart {name} {s['stage']} --old-closed` on their word")
            return 1
    else:
        n = st.get("agents_running") or 0
        if st.get("alive") and st.get("busy"):
            print(f"restart {s['stage']} refused: the old session is working (idle {st.get('idle_min')} min"
                  + (f", agents running {n}" if n else "") + ") — wait until it reaches a boundary and ends its turn")
            return 1
        if st.get("alive"):
            print(f"restart {s['stage']} refused: the old session is idle ({st.get('idle_min')} min) but still open (pids "
                  f"{st.get('pids')}) — tell the user to close that window, then `restart` again")
            return 1
        if st.get("busy"):
            print(f"restart {s['stage']} refused: no process seen, but its transcripts changed {st.get('idle_min')} min "
                  "ago" + (f", agents running {n}" if n else "") + " — a session may still work; wait")
            return 1
    why = just_launched(project, name, s, st)
    if why:
        print(f"restart {s['stage']} refused: {why}")
        return 1
    mode = "continue" if reason == "crash" else "restart"
    print(f"{s['stage']}: restart by {reason} — " + ("the crashed session continued" if mode == "continue" else
                                                     "a fresh session with the restart prompt")
          + ("; paused — resumed first (status running, a decisions row «resume»)" if paused else ""))
    if paused and a.run:
        write_table(prog, s, "running")
        add_decision(dec, name, f"resume {s['stage']}: the pause is over — continue from «Now»", s["stage"], a.who)
    code = launch(project, prog, s, mode, a.run, check_alive=False)
    if code == 0 and a.run:
        clear_request(project, name, s)
    return code


def docker_state() -> str | None:
    fake = os.environ.get("DF_DOCKER")
    if fake:
        return None if fake == "none" else fake
    if not shutil.which("docker"):
        return None
    try:
        r = subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return "down"
    return "up" if r.returncode == 0 else "down"


def mask_url(url: str) -> str:
    """A URL without secrets: the userinfo password (it may hold «@») and secret query values."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit  # noqa: PLC0415
    try:
        p = urlsplit(url)
    except ValueError:
        return "<url>"
    host = p.netloc
    if "@" in host:
        user, _, hostport = host.rpartition("@")
        host = (user.split(":", 1)[0] + ":***" if ":" in user else user) + "@" + hostport
    q = urlencode([(k, "***" if k.lower() in SECRET_KEYS else v) for k, v in parse_qsl(p.query, keep_blank_values=True)],
                  safe="*")
    return urlunsplit((p.scheme, host, p.path, q, p.fragment))


def mask(cmd: str) -> str:
    """A command line fit to print: URLs masked, `key=value` secrets (a DSN `password=…`, env `PGPASSWORD=…`) hidden."""
    cmd = re.sub(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s'\"]+", lambda m: mask_url(m.group(0)), cmd)
    keys = "|".join(SECRET_KEYS)
    return re.sub(rf"(?i)\b(\w*(?:{keys}))=(?!\*\*\*)(\S+)", r"\1=***", cmd)


def checks_failing(cmds: list[str]) -> list[str]:
    """`parallel_watch.checks` of the settings — shell commands that must exit 0 (a DB: `pg_isready -h … -p … -t 5`, the
    password in its env file, never in the command); failing ones, masked."""
    out = []
    for c in cmds:
        try:
            ok = subprocess.run(c, shell=True, capture_output=True, timeout=30).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        if not ok:
            out.append(mask(c))
    return out


def disk_free(paths: list[Path]) -> dict[str, float]:
    """Free GB per file system of the copies (each once) — measured by `machine.facts`."""
    seen, roots = set(), []
    for p in paths:
        try:
            dev = os.stat(p).st_dev
        except OSError:
            continue
        if dev not in seen:
            seen.add(dev)
            roots.append(p)
    return machine_facts.facts(roots)["disk"]


def held_locks() -> list[str]:
    """Machine check-run slots held now (`lock.holders`), as `<path>#<pid> <since>` — the owner (pid and start) tells a
    fresh run that took the slot between two polls from one long hold."""
    return [f"{machine_lock.lock_dir() / h['slot']}#{h['pid']} {h['since']}" for h in machine_lock.holders()]


def run_lock_owner(root: Path) -> str | None:
    """The owner line of the project run lock of `selfcheck.py` for the copy `root` held now; free — None."""
    return machine_lock.owner_of(machine_lock.project_lock(root))


def stage_holds(project: Path, s: dict) -> list[str]:
    """Check-run locks a stage's copy holds now: its project run lock of `selfcheck.py` and the machine slots of that run
    (the same pid, or the copy named in the holder's line) with the task — a paused stage keeps them until that run ends."""
    root = folder(project, s)
    owner = run_lock_owner(root)
    if owner is None:
        return []
    if not owner.split():  # held, the owner line not written yet (or unreadable)
        return ["a check-run lock of its copy (owner not written yet)"]
    pid, *rest = owner.split()
    mode = rest[1] if len(rest) > 1 else "check"
    ago = f", {int((time.time() - int(rest[0])) / 60)} min" if rest and rest[0].isdigit() else ""
    mine = [h for h in machine_lock.holders() if str(h["pid"]) == pid or h.get("copy") == str(root)]
    return [f"run lock of its copy (pid {pid}, {mode}{ago})"] + \
        [f"machine slot {h['slot']} (pid {h['pid']}" + (f", task {h['task']}" if h.get("task") else "") +
         (f", copy {h['copy']}" if h.get("copy") else "") + ")" for h in mine]


def holds_line(holds: list[str]) -> str:
    pid = re.search(r"pid (\d+)", holds[0])
    return ("holds " + "; ".join(holds) + " — the pause frees them only when that run ends (the stage stops it at its "
            f"boundary); to free them now — `kill {pid.group(1) if pid else '<pid>'}` on the user's word")


def full_checks_running(project: Path, prog: dict, s: dict) -> list[str]:
    """Other stages whose copy runs a full check now (the project lock of `selfcheck.py` with a `+full` mode): merging
    another stage first makes them merge the base and check again."""
    out = []
    for o in prog["stages"]:
        root = folder(project, o)
        if o is s or o["status"] not in STARTED or not root.is_dir():
            continue
        owner = run_lock_owner(root)
        if owner and "+full" in owner:
            out.append(o["stage"])
    return out


def slow_check_lines(project: Path) -> list[str]:
    """«checks slow down» of the main copy (`selfcheck.py slow`, testing.md#check-budget) — after merges the base's full
    check time and its trend."""
    sc = project / ".jdi" / "framework" / "tools" / "selfcheck" / "selfcheck.py"
    sc = sc if sc.is_file() else DF / "tools" / "selfcheck" / "selfcheck.py"
    try:
        r = subprocess.run([sys.executable, str(sc), "slow", str(project)], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [x for x in r.stdout.splitlines() if x.startswith("checks slow down")]


def cache_sizes(project: Path, conf: dict) -> list[dict]:
    """Build caches of the project's stacks (slot `machine.cache`: `{"path", "clean"}`) over `cache_gb`: [{path, clean, gb}].
    `DF_CACHE` (tests) — JSON list of {path, clean, gb}."""
    fake = os.environ.get("DF_CACHE")
    if fake is not None:
        rows = json.loads(fake)
    else:
        rows = []
        for c in module_cmds(project, "machine.cache"):
            d = last_json(c, timeout=30)
            if not d or not d.get("path") or not Path(d["path"]).is_dir():
                continue
            try:
                r = subprocess.run(["du", "-sk", d["path"]], capture_output=True, text=True, timeout=120)
                rows.append({**d, "gb": int(r.stdout.split()[0]) / 2**20})
            except (OSError, subprocess.SubprocessError, ValueError, IndexError):
                continue
    return [r for r in rows if r.get("gb", 0) > float(conf.get("cache_gb", WATCH["cache_gb"]))]


def watch_facts(project: Path, name: str, heavy: bool, conf: dict, caches: bool = False) -> dict:
    prog = load(project, name)
    f = {"questions": {q: f"{st}: {first}" for q, st, first in open_questions(project, name)},
         "status": {}, "age": {}, "running": [], "waiting_task": [],
         "restarts": {f"{r.get('stage')}@{r.get('time')}": r for r in restart_marks(project, name)}}
    for s in prog["stages"]:
        task, _, age = task_state(project, s) if s["status"] in STARTED else ("—", "", None)
        f["status"][s["stage"]] = f"{s['status']}|{task}"
        if s["status"] == "running":
            f["running"].append(s["stage"])
            f["age"][s["stage"]] = age
            if task.startswith("Waiting for decision"):
                f["waiting_task"].append(s["stage"])  # waits for the user, not stuck
    if heavy:
        stages = {s["stage"]: s for s in prog["stages"]}
        f["ready"] = [x["stage"] for x in ready(prog, project)[0]]
        f["session"] = {n: session_state(project, stages[n]) for n in f["running"]}
        f["progress"] = {n: progress(project, stages[n]) for n in f["running"]}
        roots = [project] + [folder(project, s) for s in prog["stages"] if s["status"] in STARTED]
        f["disk"] = disk_free(roots)
        f["docker"] = docker_state()
        f["checks"] = checks_failing([str(c) for c in conf.get("checks") or []])
        f["locks"] = held_locks()
        f["load"] = cores_load()
        if caches:
            f["caches"] = cache_sizes(project, conf)
    return f


def watch_step(name: str, st: dict, f: dict, conf: dict, now: float, sess: dict) -> list[tuple[str, str]]:
    """Events (kind, text) of this poll against the state (changed in place): each transition is reported once."""
    ev = []
    newq = [q for q in f["questions"] if q not in st.get("questions", [])]
    told_q = {q: t for q, t in st.get("questions_told", {}).items() if q in f["questions"]}
    again = conf.get("question_min", WATCH["question_min"]) * 60
    for q, text in f["questions"].items():
        if q in newq:
            ev.append(("question", f"question {q} ({text[:150]}) — show it to the user in full (`status`)"))
            told_q[q] = now
        elif now - told_q.setdefault(q, now) >= again:  # an event read past or lost: reminded while unanswered
            ev.append(("question", f"question {q} still unanswered {int((now - told_q[q]) / 60)} min after it was reported "
                                   f"({text[:120]}) — show it to the user in full (`status`)"))
            told_q[q] = now
    st["questions"], st["questions_told"] = sorted(f["questions"]), told_q
    prev = st.get("status", {})
    for n, cur in f["status"].items():
        if n in prev and prev[n] != cur:
            (p1, t1), (p2, t2) = prev[n].split("|", 1), cur.split("|", 1)
            what = [f"program {p1} → {p2}"] if p1 != p2 else []
            what += [f"task {t1} → {t2}"] if t1 != t2 else []
            ev.append(("status", f"{n}: " + "; ".join(what)))
    st["status"] = f["status"]
    reqs = {r.get("stage"): r.get("reason") for r in f["restarts"].values()}
    for k, r in f["restarts"].items():
        if k not in st.get("restarts", []):
            ev.append(("restart", f"{r.get('stage')} asks a restart ({r.get('reason')}) — `parallel.py restart {name} "
                                  f"{r.get('stage')}`"))
    st["restarts"] = sorted(f["restarts"])
    heavy = "session" in f
    if heavy:
        if now - st.get("heavy_at", now) > 2 * HEAVY_SEC:  # a long gap: earlier observations no longer continuous
            st["locks"], st["ready_last"], st["load_since"] = {}, [], None
        st["heavy_at"] = now
        sess.clear()
        sess.update({n: (x, now) for n, x in f["session"].items() if x})
    stale = {}
    for n in f["running"]:
        if n in f["waiting_task"]:
            continue
        ages = [f["age"].get(n)]
        if n in sess and isinstance(sess[n][0].get("idle_min"), (int, float)):
            ages.append(sess[n][0]["idle_min"] + (now - sess[n][1]) / 60)
        ages = [x for x in ages if x is not None]
        if ages and min(ages) >= conf["stale_min"]:
            stale[n] = int(min(ages))
    told = st.get("stale_told", {})  # stage → its status when reported: once until the status, its files or a question change
    for n in list(told):
        age = f["age"].get(n)
        if told[n] != f["status"].get(n) or (age is not None and age < conf["stale_min"]) \
                or any(f["questions"][q].split(":", 1)[0] == n for q in newq):
            del told[n]
    for n, age in stale.items():
        if n not in told:
            ev.append(("stale", f"{n}: no change for {age} min while running — look at its window (`status`)"))
            told[n] = f["status"][n]
    st["stale_told"] = told
    if not heavy:
        return ev
    gone = sorted(n for n, x in f["session"].items() if x and not x.get("alive"))
    for n in gone:
        if n in st.get("gone", []):
            continue
        if n in reqs:
            ev.append(("gone", f"{n}: the stage closed for a restart ({reqs[n]}) — `parallel.py restart {name} {n}`"))
        else:
            ev.append(("gone", f"{n}: its session process is gone while running — crashed or closed: `parallel.py "
                               f"restart {name} {n} --reason crash`"))
    st["gone"] = gone
    waiting = {f"{n}:{x.get('pending_id') or x.get('pending_tool')}": (n, x.get("pending_tool"))
               for n, x in f["session"].items() if x and x.get("alive") and x.get("waiting_permission")}
    for k, (n, tool) in waiting.items():
        if k not in st.get("waiting", []):
            ev.append(("waiting", f"{n}: waits in its own window ({tool}: a permission prompt or a question) — tell the "
                                  "user which window"))
    st["waiting"] = sorted(waiting)
    low = {p: gb for p, gb in f["disk"].items() if gb < conf["disk_gb"]}
    for p, gb in low.items():
        if p not in st.get("disk_low", []):
            ev.append(("machine", f"machine: {gb:.1f} GB free on the disk of {p} (under {conf['disk_gb']:g}) — tell the "
                                  "user: builds and containers fail when it fills"))
    st["disk_low"] = sorted(low)
    if f["docker"] == "down" and not st.get("docker_down"):
        ev.append(("machine", "machine: docker does not answer (`docker info`) — tell the user; stages with containers stop"))
    st["docker_down"] = f["docker"] == "down"
    for c in f["checks"]:
        if c not in st.get("checks_failing", []):
            ev.append(("machine", f"machine: check `{c}` fails (`parallel_watch.checks`) — tell the user"))
    st["checks_failing"] = f["checks"]
    first = {p: t for p, t in st.get("locks", {}).items() if p in f["locks"]}
    first.update({p: now for p in f["locks"] if p not in first})
    over = sorted(p for p, t in first.items() if now - t >= conf["lock_min"] * 60)
    for p in over:
        if p not in st.get("lock_over", []):
            ev.append(("machine", f"machine: check-run slot {Path(p.split('#', 1)[0]).name} held over {conf['lock_min']:g} min — a hung "
                                  "check run? tell the user"))
    st["locks"], st["lock_over"] = first, over
    cores, load = f.get("load", (0, 0.0))
    if cores and load > conf["load_x"] * cores:  # overloaded: once per episode, after load_min minutes in a row
        since = st.get("load_since") or now
        st["load_since"] = since
        if now - since >= conf["load_min"] * 60 and not st.get("load_told"):
            pr = f.get("progress") or {}  # the least done: pausing it loses the least; a tie — the later in program order
            key = lambda n: (pr[n][0] is None, pr[n][0] or 0.0, pr[n][1]) if n in pr else (True, 0.0, 0.0)  # noqa: E731
            far = min(reversed(f["running"]), key=key) if f["running"] else None  # unknown progress — never before a known one
            where = f" ({pr[far][2]})" if far in pr else ""
            ev.append(("machine", f"machine: load average {load:.0f} over {conf['load_x']:g}× the {cores} cores for "
                                  f"{int((now - since) / 60)} min — tests and builds of the stages crowd each other out; "
                                  + (f"offer the user to pause the stage farthest from the finish{where}: `parallel.py pause "
                                     f"{name} {far}` (`resume` when the load drops)" if far else "tell the user")))
            st["load_told"] = True
    else:
        st["load_since"], st["load_told"] = None, False
    both = sorted(set(f["ready"]) & set(st.get("ready_last", [])))  # ready on two heavy polls in a row: not a flap
    waiting = {n for n, v in f["status"].items() if v.split("|", 1)[0] in ("planned", "paused")}
    told = [n for n in st.get("room_told", []) if n in waiting]  # once per stage until its status changes: load wobbles
    if [n for n in both if n not in told]:  # make ready empty and full again — the same stages are not offered twice
        ev.append(("room", f"room for a stage: {', '.join(both)} — `parallel.py ready {name}`, then `launch`"))
        told += [n for n in both if n not in told]
    st["room_told"], st["ready_last"] = sorted(told), f["ready"]
    st.pop("room", None)
    for c in f.get("caches") or []:  # a build cache over the threshold: once until it drops under it
        if c["path"] not in st.get("cache_over", []):
            ev.append(("machine", f"machine: build cache {c['path']} holds {c['gb']:.0f} GB (over {conf['cache_gb']:g}) — "
                                  f"offer the user to empty it: `{c['clean']}` on the user's «yes» (rebuilt on the next "
                                  "runs; never cleaned by itself)"))
    if "caches" in f:
        st["cache_over"] = sorted(c["path"] for c in f["caches"])
    return ev


def session_self(project: Path) -> dict | None:
    """The slot `runtime.session-self`: the calling session {session, runtime_pid}; no slot — None (pid liveness only)."""
    fake = os.environ.get("DF_SESSION_SELF")  # tests: JSON; `none` — no slot
    if fake is not None:
        return None if fake == "none" else json.loads(fake)
    cmds = slot_cmds(project, "runtime.session-self")
    if not cmds:
        return None
    import session  # noqa: PLC0415
    return last_json(session.fill(cmds[0], project), timeout=20)


def pid_alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
    except (ProcessLookupError, ValueError, TypeError, OverflowError):
        return False
    except PermissionError:
        return True
    return True


def holder_gone(holder: dict, me: dict | None) -> str | None:
    """Why the session that started the running watch is over (a coordinator restarted with /clear, or its runtime
    ended) — None when it may be alive or cannot be told: then the lock is never taken."""
    hs, ms = holder.get("session"), (me or {}).get("session")
    if not hs or not ms or hs == ms:
        return None
    hr = holder.get("runtime_pid")
    if hr and hr == me.get("runtime_pid"):
        return f"its session {str(hs)[:8]} was replaced in this runtime process (cleared or restarted)"
    if hr and not pid_alive(hr):
        return f"its runtime process {hr} ended"
    return None


def watch_lock(project: Path, name: str, path: Path):
    """The program's watch lock (one watch per program), or None after printing why not. A watch left by a finished
    coordinator session is stopped and the lock taken over."""
    lock = open(path.with_name("watch.lock"), "a+")  # noqa: SIM115 — held for the whole run
    me, took = session_self(project), None
    for attempt in range(2):
        try:
            if attempt:  # after stopping the orphan: its lock is released when it exits
                end = time.time() + 5
                while True:
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if time.time() > end:
                            raise
                        time.sleep(0.1)
            else:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            lock.seek(0)
            raw = lock.read().strip()
            try:
                holder = json.loads(raw) if raw.startswith("{") else {"pid": int(raw)}
            except ValueError:
                holder = {}
            pid = holder.get("pid") or "?"
            why = holder_gone(holder, me) if attempt == 0 else None
            args = subprocess.run(["ps", "-o", "args=", "-p", str(pid)], capture_output=True, text=True).stdout
            if not why or "parallel.py" not in args or f" watch {name}" not in args:
                print(f"another watch is running (pid {pid}) — one per program" + (
                    "; its session may be alive — stop it there, or `kill` it on the user's word" if holder.get("session")
                    else ""))
                return None
            os.kill(int(pid), 15)  # the orphan of a finished session: its events would go to a dead context
            took = f"took over the watch of pid {pid}: {why}"
    if took:
        print(took)
    lock.seek(0)
    lock.truncate()
    lock.write(json.dumps({"pid": os.getpid(), **{k: (me or {}).get(k) for k in ("session", "runtime_pid")},
                           "time": datetime.now().isoformat(timespec="seconds")}))
    lock.flush()
    return lock


EVENTS_KEEP = 200  # lines of `events.jsonl` kept; trimmed to them at twice as many


def keep_events(path: Path, ev: list[tuple[str, str]]):
    """`watch` events — one line each in `events.jsonl` of the program folder (time, kind, text): read by
    `tools/status/status.py`; never raises."""
    try:
        t = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with path.open("a", encoding="utf-8") as f:
            for kind, text in ev:
                f.write(json.dumps({"time": t, "kind": kind, "text": journal_text(path.parents[3], text)}, ensure_ascii=False) + "\n")
        lines = path.read_text(encoding="utf-8").splitlines()
        if len(lines) > 2 * EVENTS_KEEP:
            path.write_text("\n".join(lines[-EVENTS_KEEP:]) + "\n", encoding="utf-8")
    except OSError:
        pass


def watch(project: Path, name: str, a) -> int:
    load(project, name)  # no program — exit 2 before the loop
    thr = machine_facts.thresholds(project)  # section `machine`, then the old `parallel_watch` keys, then defaults
    conf = {**WATCH, **setting(project, "parallel_watch"), "disk_gb": thr["disk_warn_gb"], "load_x": thr["load_warn_x"],
            "cache_gb": thr["cache_gb"]}
    path = pdir(project, name) / "watch.json"
    lock = watch_lock(project, name, path)
    if lock is None:
        return 2
    try:
        st = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = None
    first = st is None
    st = st or {}
    me = (session_self(project) or {}).get("session")
    if me and st.get("coordinator") and st["coordinator"] != me:  # a new coordinator session: what the old one was
        for k in ("questions", "questions_told", "waiting", "restarts"):  # told is not in its context — told again
            st.pop(k, None)
    st["coordinator"] = me or st.get("coordinator")
    again = f"python3 {Path(__file__).resolve()} watch {name} --project {project}" + \
        (f" --interval {a.interval:g}" if a.interval != 30 else "") + (f" --max-wait {a.max_wait:g}" if a.max_wait != 55 else "")
    end, heavy_at, sess = time.time() + a.max_wait * 60, 0.0, {}
    while True:
        now = time.time()
        heavy = now >= heavy_at
        if heavy:
            heavy_at = now + HEAVY_SEC
        due = heavy and now - st.get("cache_at", 0) >= CACHE_SEC
        if due:
            st["cache_at"] = now
        ev = watch_step(name, st, watch_facts(project, name, heavy, conf, due), conf, now, sess)
        if first:  # the first run: changes need a baseline; standing conditions are reported at once
            ev, first = [e for e in ev if e[0] not in ("status", "stale", "room")], False
        write_json(path, st)
        if ev:
            keep_events(pdir(project, name) / EVENTS, ev)
            shown = [t for _, t in ev[:SHOW * 2]]
            if len(ev) > len(shown):
                shown.append(f"… {len(ev) - len(shown)} more — `parallel.py status {name}`")
            for e in shown:
                print(f"event: {e}; re-arm: `{again}`")
            return 0
        if time.time() >= end:
            print(f"heartbeat: no events in {a.max_wait:g} min; re-arm: `{again}`")
            return 3
        time.sleep(max(0.05, min(a.interval, end - time.time())))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["new", "check", "ready", "setup", "prompt", "mark", "decide", "ask", "answer", "wait", "status",
                                       "pause", "resume", "adopt", "merge", "sync", "launch", "restart", "restart-request",
                                       "watch", "cleanup"])
    ap.add_argument("name")
    ap.add_argument("args", nargs="*")
    ap.add_argument("--project", default=".")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--no-install", action="store_true")
    ap.add_argument("--create-db", action="store_true")
    ap.add_argument("--stages", default="all")
    ap.add_argument("--who", default="user")
    ap.add_argument("--file")
    ap.add_argument("--restart", action="store_true")
    ap.add_argument("--continue", dest="cont", action="store_true")
    ap.add_argument("--reason", choices=("context", "crash"))
    ap.add_argument("--old-closed", action="store_true")
    ap.add_argument("--interval", type=float, default=30)
    ap.add_argument("--max-wait", type=float, default=55)
    ap.add_argument("--stage")
    ap.add_argument("--undo", action="store_true")
    ap.add_argument("--recheck", action="store_true")
    ap.add_argument("--minutes", type=float, default=1.5)  # under the runtime's default command timeout
    a = ap.parse_args()
    project = Path(a.project).resolve()
    prog_path, dec_path = paths(project, a.name)

    if a.cmd == "new":
        prog_path.parent.mkdir(parents=True, exist_ok=True)
        for p, t in ((prog_path, TEMPLATE), (dec_path, DECISIONS)):
            print(f"{p}: {'kept' if p.exists() else 'written'}")
            if not p.exists():
                p.write_text(t.format(name=a.name), encoding="utf-8")
        return 0
    if a.cmd == "adopt":
        return adopt(project, a)
    prog = load(project, a.name)

    if a.cmd == "check":
        f = findings(project, prog)
        print(f"program {a.name}: stages {len(prog['stages'])}, base {prog['base']}, at once {prog['once']}; findings: {len(f)}")
        for x in f[:SHOW * 3]:
            print(f"  {x}")
        nt = notes(project, prog)
        if nt:
            print(f"notes: {len(nt)}" + (f" (first {SHOW})" if len(nt) > SHOW else ""))
        for x in nt[:SHOW]:
            print(f"  note: {x}")
        return 1 if f else 0
    if a.cmd in ("pause", "resume"):
        if len(a.args) != 1:
            sys.exit(f"{a.cmd} <name> <stage>")
        s = stage(prog, a.args[0])
        need = "running" if a.cmd == "pause" else "paused"
        if s["status"] != need:
            print(f"{s['stage']}: {s['status']} — {a.cmd} takes a {need} stage")
            return 1
        write_table(prog, s, "paused" if a.cmd == "pause" else "running")
        text = (f"pause {s['stage']}: at the next boundary (phase, wave, review round) write «Now», stop this stage's "
                "own containers and check runs, end the turn without waiting; wait for a «resume» row"
                if a.cmd == "pause" else f"resume {s['stage']}: the pause is over — continue from «Now»")
        add_decision(dec_path, a.name, text, s["stage"], a.who)
        print(f"{s['stage']}: {s['status']} → {'paused' if a.cmd == 'pause' else 'running'}; decisions row added")
        if a.cmd == "pause":
            holds = stage_holds(project, s)
            print(f"{s['stage']}: " + (holds_line(holds) if holds else "holds no check-run lock or machine slot now"))
        print("next: notify the stage (runtime.ops, «message to another session»); the window may be closed once it "
              "reports paused" if a.cmd == "pause" else
              f"next: `parallel.py launch {a.name} {s['stage']} --restart --run` (a fresh session continuing from «Now»; "
              "`restart` in one step — when its old window may still be open)")
        return 0
    if a.cmd == "merge":
        return merge(project, prog, a)
    if a.cmd == "watch":
        return watch(project, a.name, a)
    if a.cmd == "cleanup":
        if len(a.args) != 1:
            sys.exit("cleanup <name> <stage>")
        return cleanup(project, prog, stage(prog, a.args[0]), a.run)
    if a.cmd in ("launch", "restart", "restart-request"):
        if len(a.args) != 1:
            sys.exit(f"{a.cmd} <name> <stage>")
        s = stage(prog, a.args[0])
        if a.cmd == "launch":
            if a.restart and a.cont:
                sys.exit("launch: --restart or --continue, not both")
            return launch(project, prog, s, "restart" if a.restart else "continue" if a.cont else "fresh", a.run)
        if a.cmd == "restart":
            return restart(project, prog, s, a, dec_path)
        if not a.reason:
            sys.exit("restart-request <name> <stage> --reason context|crash")
        _, where, _ = task_state(project, s)
        req = {"stage": s["stage"], "reason": a.reason, "time": datetime.now().isoformat(timespec="seconds"), "now": where}
        if a.reason == "context" and os.environ.get("JDI_RUN_SIGNAL") and folder(project, s).is_dir():
            return self_restart(project, prog, s, req, a.name)
        write_json(pdir(project, a.name) / "restart" / f"{s['stage']}.json", req)
        if folder(project, s).is_dir():
            write_json(state_path(folder(project, s), STOP_NAME, write=True), {**req, "program": a.name, "project": str(project)})
        print(f"{s['stage']}: restart request ({a.reason}) written — end the turn now: no new agents (the stage's "
              "pre-action hook denies them); the coordinator restarts the session")
        return 0
    if a.cmd == "sync":
        return sync(project, prog, a, dec_path)
    if a.cmd == "ready":
        r, line = ready(prog, project)
        print(f"ready: {len(r)}" + "".join(f"\n  {s['stage']} — {s['task']} ({s['folder']})"
                                            + (f" — paused: `restart {s['stage']} --run` (resumes it)"
                                               if s["status"] == "paused" else "") for s in r))
        print(line)
        return 0
    if a.cmd == "setup":
        if len(a.args) != 1:
            sys.exit("setup <name> <stage>")
        s = stage(prog, a.args[0])
        dst = folder(project, s)
        if dst.exists() and any(dst.iterdir()):
            if stage_dir(dst, s["stage"]).is_dir() or (dst / ".git").is_file():  # this stage's copy (worktree: .git file)
                print(f"{s['folder']}: the stage copy already exists — not created again")
                return test_db(project, prog, s, a.run, True) if a.create_db else 0
            print(f"{s['folder']}: a non-empty folder that is not this stage's copy — refused; pick another folder in the map")
            return 1
        try:
            cmds = setup_commands(project, prog, s, not a.no_install)
        except FileNotFoundError as e:
            print(f"setup refused: {e}")
            return 1
        for c in cmds:
            print("$ " + " ".join(shlex.quote(x) for x in c))
            if a.run:
                r = subprocess.run(c, capture_output=True, text=True)
                if r.returncode:
                    print(f"  failed (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-400:]}")
                    return 1
        if a.run and dst.is_dir():
            seeded = seed_start_check(dec_path, dst, s["stage"])
            if seeded:
                print(f"  start-check of the program written to the stage's answers.md: {seeded.lstrip('- ')}")
        tracked = git_(dst, "ls-files").stdout.splitlines() if a.run and dst.is_dir() else []
        why = install_deps(dst if a.run else project, tracked, a.run)  # a new copy: every lock file is new to it
        if why:
            print(f"  dependencies not installed: {why} — install them in {dst} before the stage runs its checks")
        code = test_db(project, prog, s, a.run, a.create_db)
        print("done" if a.run else "printed only — `--run` after the user's «yes» to the map")
        return 1 if why or code else 0
    if a.cmd == "prompt":
        if len(a.args) != 1:
            sys.exit("prompt <name> <stage>")
        s = stage(prog, a.args[0])
        if not folder(project, s).is_dir():
            sys.exit(f"{s['folder']}: no folder — `parallel.py setup {a.name} {s['stage']} --run` first")
        print(write_prompt(project, prog, s, a.restart))
        return 0
    if a.cmd == "mark":
        if len(a.args) != 2 or a.args[1] not in STATUSES:
            sys.exit(f"mark <name> <stage> <{'|'.join(STATUSES)}>")
        s = stage(prog, a.args[0])
        write_table(prog, s, a.args[1])
        print(f"{s['stage']}: {s['status']} → {a.args[1]}")
        req = pdir(project, a.name) / "restart" / f"{s['stage']}.json"
        if a.args[1] == "running" and (req.is_file() or any(q.is_file() for q in state_paths(folder(project, s), STOP_NAME))):  # started by hand
            clear_request(project, a.name, s)
            print(f"{s['stage']}: restart request cleared")
        return 0
    if a.cmd == "decide":
        if len(a.args) != 1 or not a.args[0].strip():
            sys.exit('decide <name> "<text>"')
        add_decision(dec_path, a.name, a.args[0], a.stages, a.who)
        print(f"{dec_path}: row added ({a.stages})")
        return 0
    if a.cmd == "ask":
        if not a.args:
            sys.exit('ask <name> <stage> "<question>"')
        s = stage(prog, a.args[0])
        text = text_arg(a, 'ask <name> <stage> "<question>"')
        d = questions(project, a.name)
        d.mkdir(parents=True, exist_ok=True)
        n = 1 + max([int(m.group(1)) for f in d.glob(f"{s['stage']}-*.md")
                     if (m := re.fullmatch(rf"{re.escape(s['stage'])}-(\d+)", f.stem))] or [0])
        body = f"Stage: {s['stage']}\nAsked: {date.today().isoformat()}\n\n## Question\n{text}\n"
        while True:  # O_EXCL: two asks at once never share a number
            qid = f"{s['stage']}-{n}"
            try:
                fd = os.open(d / f"{qid}.md", os.O_WRONLY | os.O_CREAT | os.O_EXCL)
            except FileExistsError:
                n += 1
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(f"# {qid}\n\n{body}")
            break
        print(qid)
        return 0
    if a.cmd in ("answer", "wait"):
        if not a.args:
            sys.exit(f"{a.cmd} <name> <id>")
        f = questions(project, a.name) / f"{a.args[0]}.md"
        if not f.is_file():
            sys.exit(f"no question {a.args[0]} — open ones: `parallel.py status {a.name}`")
        if a.cmd == "answer":
            text = text_arg(a, 'answer <name> <id> "<text>"')
            if q_parts(f)[1]:
                print(f"{a.args[0]}: already answered — not changed")
                return 1
            tmp = f.with_name(f".{f.stem}.answer.tmp")
            tmp.write_text(f"{text}\n\n(source: {a.who}, {date.today().isoformat()})\n", encoding="utf-8")
            os.replace(tmp, f.with_name(f.stem + ".answer.md"))  # whole or nothing: a waiting stage never reads half
            print(f"{a.args[0]}: answered")
            return 0
        end = time.time() + a.minutes * 60
        while True:
            _, ans = q_parts(f)
            if ans:
                print(f"answer to {a.args[0]} (verbatim):\n{ans}")
                return 0
            if time.time() >= end:
                print(f"{a.args[0]}: no answer yet — run wait again")
                return 3
            time.sleep(min(10, max(0.2, end - time.time())))
    # status
    f = findings(project, prog)
    print(f"program {a.name}: base {prog['base']}, at once {prog['once']}")
    oq = open_questions(project, a.name)
    if oq:
        print(f"open questions: {len(oq)} — answer: `parallel.py answer {a.name} <id> \"<text>\"`")
        for qid, st, first in oq[:SHOW]:
            print(f"  {qid} ({st}): {first}")
    rq = restart_marks(project, a.name)
    if rq:
        print(f"restart requests: {len(rq)} — `parallel.py restart {a.name} <stage>` (the old session stopped first)")
        for x in rq[:SHOW]:
            ago = age_min(x.get("time"))
            print((f"  {x.get('stage')}: {x.get('reason')}, {x.get('time')}" + (f" ({ago} min ago)" if ago is not None else "")
                   + (f"; Now: {x['now']}" if x.get("now") else ""))[:250])
    for s in prog["stages"]:
        line = f"  {s['stage']} [{s['status']}]"
        if s["status"] in STARTED:
            st, where, age = task_state(project, s)
            line += f" — {st}" + (f": {where}" if where else "") + (f"; {age} min since the last change" if age is not None else "")
        print(line[:300])
        holds = stage_holds(project, s) if s["status"] == "paused" else []
        if holds:
            print(f"    {holds_line(holds)}"[:400])
        if s["status"] == "running":
            ctx, ses = context_line(project, s), session_state(project, s)
            for x in (ctx, session_line(ses) if ses else None):
                if x:
                    print(f"    {x}"[:300])
    r, line = ready(prog, project)
    print(f"ready to start: {', '.join(s['stage'] for s in r) or 'none'}")
    print(line)
    sp = spend_line(project)
    if sp:
        print(sp)
    for x in slow_check_lines(project):
        print(x)
    if f:
        print(f"check findings: {len(f)}" + "".join(f"\n  {x}" for x in f[:SHOW]))
    nt = notes(project, prog)
    if nt:
        print(f"notes: {len(nt)}" + "".join(f"\n  {x}" for x in nt[:SHOW]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
