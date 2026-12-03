#!/usr/bin/env python3
"""Session context and task spend through the runtime slots (core/modules.md, «Slots»; `approaches/process/role-chain.md`,
«Session restart»): the core does not know how a runtime keeps its sessions.

  session.py context <project root> [--session ID] [--task KEY]
      --task — also a spend line: the task's spend so far (the `runtime.usage` command with `--total`, nothing written)
        against the upper token estimate of similar tasks (the `estimate:` line of the plan header, else
        `tools/metrics/estimate.py` by its task kind and size): `spend: <N>K tok — similar tasks up to <U>K (…)`; above
        2 × <U> — `— over 2× the similar tasks: tell the user …`; no slot, no estimate — said so.
      — the `runtime.context` slot command (stdout — one JSON line `{"tokens", "window", …}`; `--session ID` is appended);
        window unknown — the card window of the session model (`.jdi/models.json`, mode single). One line:
        `context: <N>K of <W>K tokens — restart: yes|no (<reason>)`. Threshold — min(250K, 70% of the window);
        `compacted: true` or `empty: true` (the last answer was reasoning only) — restart. No slot or the command
        failed — restart by counter: every N boundaries (each call is one boundary; `.jdi/session.json`, reset on «restart: yes» and at a fresh session start — the runtime's start hook, `resume.py hook`): N = 6; session model window under 128K — 3,
        under 32K — 1. On «restart: yes» — each task of the resume mark (`.jdi/resume.json`) whose state files
        (`plan.md`, `state.md`, `bug.md`: the «Now» line) are older than its last `checks.jsonl` row: a second line
        `update «Now» before restart: <key> (<file>)`.
  session.py spend <project root> --task KEY [--task-kind KIND] [--size S] [--route R] [--outcome O]
      — the `runtime.usage` slot command (`<key>` substituted, `--task-kind`, `--size` appended): writes
        `{TASKS}/<key>/usage.md` and metrics journal rows; no slot or the command failed — «spend not measured».
        Then one line into the shared task statistics (`tools/metrics/stats.py`; route — default by `plan.md`/`state.md`
        and the `chain` slot, outcome — default `done`; no journal task row — from the artifacts, tokens n/a) and one
        `stats: …` line always; no folder set or not writable — nothing written.
  session.py restart-stop <project root> --tokens N [--compacted]
      — for a runtime's pre-action hook before launching a role (`restart_stop`): a framework command running (resume mark)
        and the orchestrator context over min(250K, 70% of the window) or compacted, or a parallel stage that asked a
        restart (`.jdi/state/restart-requested.json`, `parallel.py restart-request`) — the deny reason on stdout, exit 1;
        else nothing, exit 0. The reason names the next step: a stage copy (`.jdi/state/parallel-prompt.md`) —
        `parallel.py restart-request`; under a self-restarting runtime (env JDI_RUN_SIGNAL) — `resume.py ready`; else
        «/clear» by the user. A runtime module calls it from its pre-action hook (`runtime.ops`, «restart with resume»).
  library `compact_stop` — for a runtime's pre-action hook on any action of a session compacted while a framework command
        ran (none started since; no resume mark needed): only reading, editing the task records (`{TASKS}/<key>/*.md`,
        `*.md` of the program folder `workdir.parallel_dir`, `maintain/backlog.md`, `rules-log.md`) and one call of the framework's `resume.py`,
        `session.py`, `result.py`, `journal.py`, `selfcheck.py gate`, `parallel.py restart-request|mark|status` — else the deny
        reason.
Exit code: 0 (a failing slot is not an error: the fallback is printed); restart-stop — 1 when the launch must wait.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.insert(0, str(DF / "tools" / "models"))
sys.path.insert(0, str(DF / "tools" / "metrics"))
sys.path.insert(0, str(DF / "tools" / "data"))
from jdi_logs import task_feedback  # noqa: E402
from manifest import ROOT, manifests, project_modules  # noqa: E402
from terms import forms  # noqa: E402
from workdir import PARALLEL_REL, TASKS_REL, check_key, state_path, task_dir, work_path  # noqa: E402
from stats import share  # noqa: E402

LIMIT = 250_000  # context above it — each step re-reads too much
SHARE = 0.7  # of the window: approaching the limit
STEPS = ((32_000, 1), (128_000, 3))  # counter fallback: window below → restart every N boundaries; else DEFAULT_STEPS
DEFAULT_STEPS = 6
STATE = "session.json"


def runtime_cmds(project: Path, slot: str) -> list[str]:
    """Slot commands of the project runtime module (list; no list — the default one)."""
    allm = manifests()
    names, _ = project_modules(project, allm)
    rts = [n for n in names if allm.get(n, {}).get("kind") == "runtime"] or \
        [n for n, m in allm.items() if m.get("kind") == "runtime" and m.get("default")]
    if len(rts) > 1:
        for name in rts:
            for cmd in allm[name].get("slots", {}).get("runtime.session-self", [])[:1]:
                try:
                    result = subprocess.run(["sh", "-c", fill(cmd, project)], capture_output=True, text=True, timeout=5)
                    identity = json.loads(result.stdout)
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    continue
                if result.returncode == 0 and isinstance(identity, dict) and identity.get("session"):
                    return allm[name].get("slots", {}).get(slot, [])
    return allm[rts[0]].get("slots", {}).get(slot, []) if rts else []


def fill(cmd: str, project: Path, key: str = "") -> str:
    cmd = cmd.split("  #")[0].strip().replace("{DF}", shlex.quote(str(ROOT)))
    for f in forms("placeholder.project"):
        cmd = cmd.replace(f, shlex.quote(str(project)))
    for f in forms("placeholder.key"):
        cmd = cmd.replace(f, shlex.quote(key))
    return cmd


def session_window(project: Path):
    """Window of the session model: the card of `default` (`approaches/process/models.md`, «Compact orchestrator»), else None."""
    try:
        from models import Models
        m = Models(project)
        cfg = m.config or {}
        card = m.card(cfg.get("default")) if isinstance(cfg.get("default"), str) else None
        return (card or {}).get("context_tokens")
    except Exception:  # noqa: BLE001 — no config or a broken one: window unknown
        return None


def steps_for(window) -> int:
    for below, n in STEPS:
        if window and window < below:
            return n
    return DEFAULT_STEPS


def counter(project: Path, window, why: str) -> str:
    path = work_path(project, STATE)
    try:
        n = int(json.loads(path.read_text(encoding="utf-8")).get("steps", 0)) + 1
    except (OSError, ValueError, AttributeError):
        n = 1
    every = steps_for(window)
    restart = n >= every
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"steps": 0 if restart else n}) + "\n", encoding="utf-8")
    return (f"context: not measured ({why}) — boundary {n} of {every} — restart: {'yes' if restart else 'no'}"
            f"{' (counter)' if restart else ''}")


def restart_stop(project: Path, tokens, compacted, here=None, started=None, info=None, window=None, restart_hint=None) -> str | None:
    """Runtime-neutral restart stop before a role launch (`role-chain.md`, «Session restart»): a framework command is running
    (a resume mark) and the orchestrator's context is over the threshold (min(LIMIT, SHARE of the window)) or the session
    was compacted — the reason to deny the launch, else None. `tokens`, `compacted` — callables of the runtime (read only
    when a mark exists); `here(commands)` — whether this session runs one of them (a runtime that can tell; otherwise any
    session of the project with a mark). The rule alone was not followed on long sessions; a runtime calls this from its
    pre-action hook. `info` — a dict the reason's id goes into (`restart-requested`, `restart-compacted`,
    `restart-context` with `context_k`, `limit_k`) for the runtime's stops journal.
    `JDI_NO_RESTART_STOP=1` — off."""
    info = {} if info is None else info
    if os.environ.get("JDI_NO_RESTART_STOP"):
        return None
    mark = state_path(project, "restart-requested.json")  # `parallel.py restart-request` of this stage
    if mark.is_file():
        try:
            req = json.loads(mark.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            req = {}
        at = started() if started else None  # a session started after the request — the restart already happened
        if not (at and at > mark.stat().st_mtime):
            info["id"] = "restart-requested"
            clear = (f"`python3 .jdi/framework/tools/parallel/parallel.py mark {req.get('program', '<program>')} "
                     f"{req.get('stage', '<stage>')} running --project {req.get('project', '<main copy>')}`")
            return ("JDI: this stage asked the coordinator for a restart (`parallel.py restart-request`) — launch no agent: "
                    "write the «Now» line and end the turn now; the coordinator restarts the session. Already restarted "
                    f"and this is the new session — clear the request: {clear}.")
    sys.path.insert(0, str(DF / "tools" / "resume"))
    from resume import load
    marks = load(project)
    if not marks or (here is not None and not here([m["command"] for m in marks])):
        return None  # no framework command running — or running in another session of this project
    if compacted():
        why = "this session was compacted: the framework rules are held as a retelling"
        info["id"] = "restart-compacted"
    else:
        window = window or session_window(project)
        limit = min(LIMIT, int(window * SHARE)) if window else LIMIT
        n = tokens()
        if not n or n <= limit:
            return None
        why = f"context {n // 1000}K tokens > {limit // 1000}K: every step re-reads it in full"
        info.update(id="restart-context", context_k=n // 1000, limit_k=limit // 1000)
    cmds = ", ".join(f"/{m['command']} {m['task']}" for m in marks)
    head = (f"JDI: restart before the next role — {why}. Launch no agent: wait for the running ones, record their results, "
            f"write the «Now» line, keep the resume mark ({cmds}) — role-chain.md, «Session restart», steps 1–3; then ")
    tail = " No framework command is running here (a stale mark) — `resume.py done <command> <task>`."
    st = stage_of(project)
    if st:  # a program stage: the request restarts it (itself under the wrapper, else by the coordinator) — never /clear
        return head + (f"`python3 .jdi/framework/tools/parallel/parallel.py restart-request {st[0]} {st[1]} --reason context "
                       f"--project {shlex.quote(st[2])}` and end the turn at once (parallel.md, «Stage session»)." + tail)
    if os.environ.get("JDI_RUN_SIGNAL"):  # a self-restarting runtime: the ready mark, the end-of-turn hook does the rest
        m = marks[0]
        return head + (f"`python3 .jdi/framework/tools/resume/resume.py ready {m['command']} {m['task']} --project "
                       f"{shlex.quote(str(project))}` and end the turn at once (role-chain.md#self-restart)." + tail)
    hint = restart_hint or "ask the user to type /clear and «next» (the new session resumes from the task files)."
    return head + "step 4: " + hint + tail


def framework_commands() -> tuple[str, ...]:
    """Framework commands whose rules a compaction turns into a retelling: the resume-mark coordinators and the reviews."""
    sys.path.insert(0, str(DF / "tools" / "resume"))
    from resume import COMMANDS
    return COMMANDS + ("jdi-review", "jdi-security")


# after compaction — only what the restart steps need (`role-chain.md`, «Session restart», steps 1–4): the task records
# (the «Now» line, answers, role results and statuses — task artifacts, not code), the resume, context, stage-restart,
# role-result and journal scripts
NOW_FILES = re.compile(rf"(^|/)(maintain/backlog\.md|rules-log\.md|{re.escape(TASKS_REL)}/[^/]+/[^/]+\.md"
                       rf"|{re.escape(PARALLEL_REL)}/[^/]+/[^/]+\.md)$")
RESTART_SCRIPTS = {"tools/resume/resume.py": None, "tools/usage/session.py": None,
                   "tools/parallel/parallel.py": ("restart-request", "mark", "status"), "tools/guard/result.py": None,
                   "tools/journal/journal.py": None, "tools/selfcheck/selfcheck.py": ("gate",)}  # None — any subcommand
CD_PREFIX = re.compile(r"^\s*cd\s+(\"[^\"]*\"|'[^']*'|[^\s;&|]+)\s*&&\s*")


def framework_script(path: str) -> str | None:
    """The restart script a path names: relative from the framework root, through the project's `.jdi/framework`, or this
    framework's own file — not a file of that name elsewhere."""
    for s in RESTART_SCRIPTS:
        fw = ".jdi/framework/" + s
        if path in (s, "./" + s, fw, "./" + fw) or path.endswith("/" + fw) or path == "$CLAUDE_PROJECT_DIR/" + fw:
            return s
        try:
            if Path(path).expanduser().resolve() == (DF / s).resolve():
                return s
        except (OSError, ValueError):
            continue
    return None


def restart_command(cmd: str) -> bool:
    """One call of a restart script (an optional leading `cd <dir> &&`, a trailing `2>&1`), nothing chained after it, no
    command substitution anywhere."""
    cmd = re.sub(r"\s*2>&1\s*$", "", cmd)
    if re.search(r"[`\n<>()]|\$\(", cmd):  # substitution, process substitution, redirection — anywhere, the cd target too
        return False
    rest = CD_PREFIX.sub("", cmd, count=1).strip()
    if re.search(r"[;&|]", rest):
        return False
    try:
        words = shlex.split(rest)
    except ValueError:
        return False
    if len(words) < 2 or not re.fullmatch(r"python3?", words[0]):
        return False
    script = framework_script(words[1])
    subs = RESTART_SCRIPTS.get(script) if script else ()
    return script is not None and (subs is None or (len(words) > 2 and words[2] in subs))


def compact_stop(commands, kind: str, target) -> str | None:
    """Runtime-neutral stop after compaction: this session ran a framework command (`commands`) before its last
    compaction and has not started one since — its rules are a retelling, so nothing but the restart steps runs. `kind` —
    `read` (allowed), `edit` (`target` — the path of an edit or write: allowed in NOW_FILES), `command` (`target` — the shell line: allowed for
    `restart_command`), anything else — denied; the reason, or None. The text-only reminder (`compact` hook) was not
    followed: the work went on under the retold rules. `JDI_NO_RESTART_STOP=1` — off."""
    if not commands or kind == "read" or os.environ.get("JDI_NO_RESTART_STOP"):
        return None
    if kind == "edit" and isinstance(target, str) and NOW_FILES.search(target.replace("\\", "/")) \
            and ".." not in target.replace("\\", "/").split("/"):
        return None
    if kind == "command" and isinstance(target, str) and restart_command(target):
        return None
    cmds = ", ".join(f"/{c}" for c in commands)
    return (f"JDI: this session was compacted while a framework command was running ({cmds}): the rules are held as a "
            "retelling — nothing but the restart runs until a new session. Allowed: reading; editing the task records — the "
            f"«Now» line, answers, role results ({TASKS_REL}/<key>/*.md, {PARALLEL_REL}/<name>/*.md, maintain/backlog.md, "
            "rules-log.md); resume.py, session.py, result.py, journal.py, selfcheck.py gate, parallel.py restart-request|mark|status "
            "of the framework "
            "— one call, nothing chained. Do role-chain.md, "
            "«Session restart», steps 1–4, then ask the user for /clear and «continue». The command was already finished — "
            "restart all the same; the stop off — env JDI_NO_RESTART_STOP=1.")


STAGE_PROMPTS = ("parallel-prompt.md", "parallel-restart.md")  # `.jdi/state/` of a stage copy: `parallel.py prompt`
STAGE_RE = re.compile(r"^Task key: (\S+?)\.?$.*?^Parallel program: ([^\n]+)$", re.M | re.S)


def stage_of(project: Path) -> tuple[str, str, str] | None:
    """(program, stage, main copy) when this folder is a stage copy of a parallel program (its prompt file), else None."""
    m = None
    for f in STAGE_PROMPTS:
        try:
            m = m or STAGE_RE.search(state_path(project, f).read_text(encoding="utf-8"))
        except OSError:
            continue
    if not m:
        return None
    dec = Path(m.group(2).strip())  # the program folder's decisions.md: <main copy>/<parallel_dir>/decisions.md, 3 levels
    if len(dec.parents) <= 3:
        return None
    try:  # a stage still in the program: its row in program.md is not merged/stopped (a former stage copy is a project)
        rows = (dec.parent / "program.md").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    row = next((r for r in rows if re.match(rf"^\|\s*{re.escape(m.group(1))}\s*\|", r)), "")
    cells = [c.strip().lower() for c in row.strip("|").split("|")]
    if not row or "merged" in cells or "stopped" in cells:
        return None
    return dec.parent.name, m.group(1), str(dec.parents[3])


def context(project: Path, session: str | None) -> str:
    cmds = runtime_cmds(project, "runtime.context")
    window = session_window(project)
    if not cmds:
        return counter(project, window, "no runtime.context slot")
    cmd = fill(cmds[0], project) + (f" --session {shlex.quote(session)}" if session else "")
    r = subprocess.run(["sh", "-c", cmd], capture_output=True, text=True)
    data = None
    for line in reversed(r.stdout.strip().splitlines()):
        try:
            data = json.loads(line)
            break
        except ValueError:
            continue
    if r.returncode or not isinstance(data, dict) or not isinstance(data.get("tokens"), int):
        why = (r.stderr.strip() or r.stdout.strip() or f"exit {r.returncode}").splitlines()[-1][:120]
        return counter(project, window, f"runtime.context failed: {why}")
    tokens, window = data["tokens"], data.get("window") or window
    limit = min(LIMIT, int(window * SHARE)) if window else LIMIT
    if data.get("truncated"):
        verdict = "yes (overflow: the model server cut the prompt — the window is too small for the session)"
    elif data.get("empty"):
        verdict = "yes (empty turn: the last answer was reasoning only — no text, no tool call)"
    elif data.get("compacted"):
        verdict = "yes (compacted)"
    elif tokens > limit:
        verdict = f"yes (threshold {limit // 1000}K)"
    else:
        verdict = "no"
    if verdict != "no":
        work_path(project, STATE).unlink(missing_ok=True)
    of = f" of {window // 1000}K" if window else ""
    return f"context: {tokens // 1000}K{of} tokens — restart: {verdict}"


STATE_FILES = ("plan.md", "state.md", "bug.md")  # where a command keeps its «Now» line (role-chain.md, «Session restart»)
OVER = 2  # overspend: the task's spend so far above OVER × the upper estimate of similar tasks
EST_TOK = re.compile(r"estimate:[^\n]*?(\d+)(?:\s*[–-]\s*(\d+))?K tok")
KIND_SIZE = re.compile(r"(?:task kind|вид задачи)\s*:\s*`?(\w+)`?\s*[;,]\s*(?:size|размер)\s*:\s*`?([SML])\b", re.I)


def upper_estimate(project: Path, key: str) -> tuple[int | None, str]:
    """(upper token estimate in K, where from): the `estimate:` line of the task's state file header (the architect
    writes it), else `tools/metrics/estimate.py` by the header's task kind and size; none — (None, why)."""
    tdir = task_dir(project, key)
    text = "\n".join((tdir / f).read_text(encoding="utf-8", errors="replace")[:4000] for f in STATE_FILES if (tdir / f).is_file())
    m = EST_TOK.search(text)
    if m:
        return int(m.group(2) or m.group(1)), "plan header"
    ks = KIND_SIZE.search(text)
    if not ks:
        return None, "no task kind and size in the header"
    sys.path.insert(0, str(ROOT / "tools" / "metrics"))
    import estimate  # noqa: E402
    line = estimate.estimate(project, ks.group(1), ks.group(2).upper(), None, None)
    m = EST_TOK.search(line)
    return (int(m.group(2) or m.group(1)), "similar tasks") if m else (None, "no history of similar tasks")


def ktok(n: int) -> str:
    """Tokens for a line: up to a million — K, above — M with one decimal."""
    return f"{n // 1000}K" if n < 1_000_000 else f"{n / 1_000_000:.1f}M"


def overspend(project: Path, key: str) -> str:
    """One line: the task's spend so far (`runtime.usage` slot with `--total`) against the estimate of similar tasks;
    above OVER × its upper bound — say so to the user."""
    cmds = runtime_cmds(project, "runtime.usage")
    if not cmds:
        return "spend: not measured (no runtime.usage slot)"
    cmd = fill(cmds[0], project, key).replace(" --write", "") + " --total"
    r = subprocess.run(["sh", "-c", cmd], capture_output=True, text=True)
    try:
        tokens = int(json.loads(r.stdout.strip().splitlines()[-1])["tokens"])
    except (ValueError, KeyError, IndexError, TypeError):
        return f"spend: not measured ({(r.stderr.strip() or r.stdout.strip() or 'no output').splitlines()[-1][:120]})"
    up, src = upper_estimate(project, key)
    if up is None:
        return f"spend: {ktok(tokens)} tok ({src})"
    line = f"spend: {ktok(tokens)} tok — similar tasks up to {ktok(up * 1000)} ({src})"
    if tokens > OVER * up * 1000:
        line += f" — over {OVER}× the similar tasks: tell the user in one line with options (continue, cut the scope, stop)"
    return line


def stale_now(project: Path) -> list[str]:
    """Tasks of the resume mark whose «Now» state files predate the last checks.jsonl row: «key (file)»."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "resume"))
    from resume import raw_marks  # noqa: PLC0415 — the resume mark's owner
    marks = raw_marks(project)
    out = []
    for key in dict.fromkeys(e.get("task") for e in marks if isinstance(e, dict) and isinstance(e.get("task"), str)):
        try:
            folder = task_dir(project, key)
        except ValueError:  # a mark that is not a task key (a hand-edited file) — no folder of its own
            continue
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
        from journal import check_journals  # noqa: PLC0415 — the project's and nested repositories' journals
        js = check_journals(folder)
        state = [folder / f for f in STATE_FILES if (folder / f).is_file()]
        if js and state and max(f.stat().st_mtime for f in state) < max(j.stat().st_mtime for j in js):
            out.append(f"{key} ({max(state, key=lambda f: f.stat().st_mtime).name})")
    return out


def with_now(project: Path, line: str) -> str:
    """«restart: yes» — plus the line about stale «Now» of the running tasks, if any."""
    stale = stale_now(project) if "restart: yes" in line else []
    return line + (f"\nupdate «Now» before restart: {', '.join(stale)}" if stale else "")


def spend(project: Path, key: str, kind: str | None, size: str | None, route=None, outcome=None) -> str:
    try:
        spent = measure(project, key, kind, size)
    except Exception as e:  # noqa: BLE001 — a broken slot must not cost the stats line
        spent = f"spend not measured: {type(e).__name__}"
    try:
        failed = spent.startswith("spend not measured:") and spent != "spend not measured: no runtime.usage slot"
        task_feedback(project, key, usage_failed=failed)
    except OSError as exc:
        print(f"JDI feedback: {type(exc).__name__}", file=sys.stderr)
    return spent + "\n" + share(project, key, route, outcome, kind, size)


def measure(project: Path, key: str, kind: str | None, size: str | None) -> str:
    cmds = runtime_cmds(project, "runtime.usage")
    if not cmds:
        return "spend not measured: no runtime.usage slot"
    cmd = fill(cmds[0], project, key)
    cmd += (f" --task-kind {shlex.quote(kind)}" if kind else "") + (f" --size {shlex.quote(size)}" if size else "")
    r = subprocess.run(["sh", "-c", cmd], capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip().splitlines()
    if r.returncode:
        return f"spend not measured: runtime.usage failed — {(out or [f'exit {r.returncode}'])[-1][:160]}"
    return "\n".join(out[-3:])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("context", "spend", "restart-stop"))
    ap.add_argument("--tokens", type=int, help="restart-stop: the orchestrator's context now")
    ap.add_argument("--compacted", action="store_true", help="restart-stop: the session was compacted")
    ap.add_argument("--started", type=float, help="restart-stop: the session's start (epoch seconds)")
    ap.add_argument("project")
    ap.add_argument("--session")
    ap.add_argument("--task")
    ap.add_argument("--task-kind")
    ap.add_argument("--size")
    ap.add_argument("--route", help="spend: route for the shared statistics (short, full, …)")
    ap.add_argument("--outcome", help="spend: done (default), stopped, escalated, …")
    a = ap.parse_args()
    project = Path(a.project).expanduser().resolve()
    if a.task:
        try:
            check_key(a.task)
        except ValueError as e:  # a key that would lead the slot's write out of the task folders
            ap.error(str(e))
    if a.what == "restart-stop":
        why = restart_stop(project, lambda: a.tokens, lambda: a.compacted, started=lambda: a.started)
        if why:
            print(why)
        return 1 if why else 0
    if a.what == "context":
        print(with_now(project, context(project, a.session)))
        if a.task:
            print(overspend(project, a.task))
    elif not a.task:
        ap.error("spend needs --task")
    else:
        print(spend(project, a.task, a.task_kind, a.size, a.route, a.outcome))
    return 0


if __name__ == "__main__":
    sys.exit(main())
