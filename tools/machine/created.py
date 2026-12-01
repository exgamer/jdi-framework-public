#!/usr/bin/env python3
"""Cleanup of what a run made and left behind: the records `created` of the machine registry (`tools/data/jdi_machine.py`).

  created.py end-run <run>                — remove the records of one run
  created.py end-task <project> <task>    — remove the records of one task of one project
  created.py idle [--project P]           — remove what dead runs and sessions left, then stop idle services `jdi/`

A record (`owner(...)` fills its owner) is written before the resource is made: `kind` dir | file | space, `what` — the path or
the space's name, `owner` {task, project, session, run, pid, pid_start}, `cleanup` run-end | task-end | idle, `drop` — the
handler of a space. Selection is exact: the run key, the task key and the project's real path; an unknown task removes only
the runs of this process. Library: `end_run`, `end_task`, `idle`, `idle_services`, `drop` — each returns its lines (one
summary line, a line per refusal), nothing when nothing went; `containers.maybe_clean` calls `idle` and `idle_services`.

Safety:
- the registry file must be ours and closed to others (`jdi_machine.trusted`), else nothing is removed or run;
- a path goes only strictly under a root: `JDI_HOME` (not its registry files), `~/.cache/jdi*`, `<temp>/jdi-*`,
  `<owner project>/.jdi/tmp`, `<owner project>/.jdi/state`; absolute, no `..`, the root itself not a link; a link is removed
  itself, never followed; otherwise the record goes without removal and with a line;
- a handler runs only as `[python, <framework>/<tools|modules>/….py, args…]`, no shell, with a time limit, and only a file
  some creators-list row names as its cleanup (`code` and `how`); otherwise the record goes, the handler does not run;
- a process is dead only on `ESRCH` or a start time other than the record's (a reused pid); a session — only when
  `session_alive` is False; unknown — alive. A dir or file record is taken off under the registry lock before removal (a
  second cleaner no longer sees it); a space keeps its record until its handler succeeded (the handler is idempotent).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]  # the framework copy: handlers are looked up and run only inside it
sys.path.insert(0, str(ROOT / "tools" / "data"))
sys.path.insert(0, str(ROOT / "tools" / "modules"))
sys.path.insert(0, str(HERE))
import containers  # noqa: E402 — the one `docker` caller
import jdi_machine  # noqa: E402 — the registry owner
import machine  # noqa: E402 — thresholds of the settings section `machine`
import workdir  # noqa: E402 — the `.jdi/` names

DROP_S = 120  # a handler's time limit
START_SLACK_S = 2  # `ps -o lstart` has a one-second step
CONTAINER = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$")
SHARED_PROJECT = "jdi"  # the compose project of the shared services
KINDS_PATH = ("dir", "file")
_own_runs: set = set()  # run keys this process asked an owner for: an unknown task ends only these


def _started(pid: int) -> float | None:
    """The process start (epoch seconds, one-second step) — `ps -o lstart=`; unknown — None."""
    try:
        out = subprocess.run(["ps", "-o", "lstart=", "-p", str(int(pid))], capture_output=True, text=True, timeout=5,
                             env={**os.environ, "LC_ALL": "C"}).stdout.strip()
        return time.mktime(time.strptime(out, "%a %b %d %H:%M:%S %Y")) if out else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _resume():
    """The resume marks and session helpers (imported on use: `resume.py` itself calls this module at the end of a task)."""
    sys.path.insert(0, str(HERE.parents[1] / "tools" / "resume"))
    import resume  # noqa: PLC0415
    return resume


def _mark_task(project: str | None) -> str | None:
    """The only task of the project's resume marks; none or several — None."""
    if not project:
        return None
    try:
        tasks = {e["task"] for e in _resume().load(Path(project))}
    except Exception:  # noqa: BLE001 — no marks: no task
        return None
    return tasks.pop() if len(tasks) == 1 else None


def _session(project: str | None) -> str | None:
    if not project:
        return None
    try:
        return _resume().session_id(Path(project))
    except Exception:  # noqa: BLE001 — a record without a session is still a record
        return None


def owner(project, task: str | None = None, run: str | None = None, pid: int | None = None) -> dict:
    """The `owner` of a record: task (argument → `DF_RUN_TASK` → the only resume mark → None), the project's real path,
    the runtime session, the run key, the process (`pid` — the run's process when it is not this one) and its start."""
    proj = os.path.realpath(project) if project else None
    key = task or os.environ.get("DF_RUN_TASK") or _mark_task(proj)
    pid = int(pid or os.getpid())
    if run:
        _own_runs.add(run)
    return {"task": key or None, "project": proj, "session": _session(proj), "run": run, "pid": pid,
            "pid_start": _started(pid)}


def _is_link(p: Path) -> bool:
    try:
        return stat.S_ISLNK(os.lstat(p).st_mode)
    except OSError:
        return False


def _registry_names() -> set:
    """Files of the registry folder (`registry.json` `files` kept in `JDI_HOME`) and its locks: never a record's path."""
    names = {jdi_machine.NAME, jdi_machine.LOCK, "compose.lock"}
    try:
        files = json.loads((ROOT / "tools" / "data" / "registry.json").read_text(encoding="utf-8")).get("files", {})
        names |= {n for n, row in files.items() if "JDI_HOME" in str(row.get("where", ""))
                  or "JDI local state" in str(row.get("where", ""))}
    except (OSError, ValueError, AttributeError):
        pass
    return names


def _roots(rec: dict) -> list:
    """(root, the prefix its first part must have, the links that must not be links) for a record's path."""
    out = [(jdi_machine.home(), "", ()), (Path.home() / ".cache", "jdi", ()),
           (Path(tempfile.gettempdir()), "jdi-", ())]
    proj = (rec.get("owner") or {}).get("project")
    if isinstance(proj, str) and os.path.isabs(proj):
        work = Path(proj) / workdir.WORK
        for sub in ("tmp", workdir.STATE):
            out.append((work / sub, "", (work,)))
    return out


def _place(rec: dict) -> tuple:
    """(the path to remove, None) or (None, why not): strictly under one root, see the module docstring."""
    what = rec.get("what")
    if not isinstance(what, str) or not what or "\0" in what or not os.path.isabs(what):
        return None, "not an absolute path"
    p = Path(what)
    if ".." in p.parts or not p.name:
        return None, "a path with `..` or a root"
    full = Path(os.path.realpath(p.parent)) / p.name  # the last part is not followed: a link goes itself
    for root, prefix, links in _roots(rec):
        if _is_link(root) or any(_is_link(x) for x in links):
            continue
        real = Path(os.path.realpath(root))
        if full == real or real not in full.parents:
            continue
        first = full.relative_to(real).parts[0]
        if prefix and not first.startswith(prefix):
            continue
        if root == jdi_machine.home() and any(first == n or first.startswith(n + ".") for n in _registry_names()):
            return None, "a file of the machine registry"
        return full, None
    return None, "outside the cleanup roots"


def _handlers() -> set:
    """Framework paths the creators lists name as a cleanup handler: a row's `code` its `how` names."""
    rows = []
    try:
        rows.append(json.loads((ROOT / "tools" / "data" / "registry.json").read_text(encoding="utf-8")).get("creators", {}))
    except (OSError, ValueError, AttributeError):
        pass
    for f in sorted((ROOT / "modules").glob("*/creators.json")):
        try:
            rows.append(json.loads(f.read_text(encoding="utf-8")).get("creators", {}))
        except (OSError, ValueError, AttributeError):
            continue
    out = set()
    for section in rows:
        for row in section.values() if isinstance(section, dict) else ():
            code, how = (row.get("code"), row.get("how")) if isinstance(row, dict) else (None, None)
            if isinstance(code, str) and isinstance(how, str) and (code in how or Path(code).name in how.split()):
                out.add(code)
    return out


def _handler(rec: dict) -> tuple:
    """([python, path, args…], None) or (None, why not)."""
    d = rec.get("drop")
    if not isinstance(d, list) or not d or not all(isinstance(x, str) and "\0" not in x for x in d):
        return None, "no handler"
    rel = d[0]
    parts = Path(rel).parts
    if os.path.isabs(rel) or ".." in parts or not parts or parts[0] not in ("tools", "modules") or not rel.endswith(".py"):
        return None, f"handler {rel!r} is not a .py under tools/ or modules/ of the framework"
    base = Path(os.path.realpath(ROOT))
    full = Path(os.path.realpath(ROOT / rel))
    if base / parts[0] not in full.parents or not full.is_file() or _is_link(ROOT / rel):
        return None, f"handler {rel!r} is not a file inside the framework"
    if rel not in _handlers():
        return None, f"handler {rel!r} is not a cleanup handler of the creators lists"
    return [sys.executable, str(full), *d[1:]], None


def _take(rid) -> bool:
    """Take the record off under the registry lock; False — it is gone already (another cleaner took it)."""
    def fn(d):
        before = len(d["created"])
        d["created"] = [r for r in d["created"] if not (isinstance(r, dict) and r.get("id") == rid)]
        return len(d["created"]) < before
    return jdi_machine.update(fn)


def _claim(rid, now: float | None = None) -> bool:
    """Claim a record for its handler under the registry lock; False — gone, or another cleaner holds a fresh claim."""
    now = time.time() if now is None else now

    def fn(d):
        for r in d["created"]:
            if isinstance(r, dict) and r.get("id") == rid:
                held = r.get("claim")
                if isinstance(held, (int, float)) and not isinstance(held, bool) and now - held < DROP_S + 30:
                    return False
                r["claim"] = now
                return True
        return False
    return jdi_machine.update(fn)


def _release(rid) -> None:
    """Give the claim back (the handler failed — the record stays for the next cleaner)."""
    def fn(d):
        for r in d["created"]:
            if isinstance(r, dict) and r.get("id") == rid:
                r.pop("claim", None)
    jdi_machine.update(fn)


def _remove(path: Path, kind: str) -> str | None:
    """Remove the path itself (a link — the link); None — removed or already gone, else why not."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(st.st_mode) or (kind == "file" and stat.S_ISREG(st.st_mode)):
        os.unlink(path)
        return None
    if kind == "dir" and stat.S_ISDIR(st.st_mode):
        shutil.rmtree(path, ignore_errors=True)
        return None
    return f"not a {kind}"


def _drop(rec: dict) -> tuple:
    """(removed, a line or None) for one record."""
    rid, kind = rec.get("id"), rec.get("kind")
    if kind in KINDS_PATH:
        path, why = _place(rec)
        if not _take(rid):
            return False, None
        if path is not None:
            try:
                why = _remove(path, kind)
            except OSError as e:
                why = f"{type(e).__name__}"
        if why is None:
            return True, None
        return False, f"created: record {rid} taken off, {rec.get('what')!r} not removed — {why}"
    if kind == "space":
        cmd, why = _handler(rec)
        if cmd is None:
            jdi_machine.remove_created([rid])
            return False, f"created: record {rid} taken off, its handler not run — {why}"
        if not _claim(rid):
            return False, None
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=DROP_S)
        except (OSError, subprocess.SubprocessError) as e:
            _release(rid)
            return False, f"created: the handler of record {rid} did not finish ({type(e).__name__}) — the record stays"
        if r.returncode != 0:
            _release(rid)
            return False, f"created: the handler of record {rid} failed (exit {r.returncode}) — the record stays"
        jdi_machine.remove_created([rid])
        return True, None
    jdi_machine.remove_created([rid])
    return False, f"created: record {rid} taken off — unknown kind {kind!r}, nothing removed"


def drop(rec: dict) -> bool:
    """Remove one record's resource and the record (see the module docstring); a refusal — one line in stderr."""
    why = jdi_machine.trusted()
    if why:
        print(why, file=sys.stderr)
        return False
    ok, line = _drop(rec)
    if line:
        print(line, file=sys.stderr)
    return ok


def _clean(recs: list, label: str) -> list[str]:
    if not recs:
        return []
    why = jdi_machine.trusted()
    if why:
        return [why]
    n, lines = 0, []
    for rec in recs:
        ok, line = _drop(rec)
        n += ok
        if line:
            lines.append(line)
    return ([f"created: removed {n} {label}"] if n else []) + lines


def end_run(run: str) -> list[str]:
    """Remove every record of the run key (exact)."""
    if not isinstance(run, str) or not run:
        return []
    return _clean(jdi_machine.created(run=run), f"of run {run}")


def end_task(project, task: str | None) -> list[str]:
    """Remove the records of the task (exact key) in the project (real path); an unknown task (`None`, `none`) — only
    the records of the runs this process made."""
    proj = os.path.realpath(project)
    if not task or task == "none":
        recs = [r for run in sorted(_own_runs) for r in jdi_machine.created(run=run, project=proj)]
        return _clean(recs, "of this process's runs")
    return _clean(jdi_machine.created(task=task, project=proj), f"of task {task}")


def _run_dead(o: dict) -> bool:
    """Dead only on ESRCH or another start time of the pid; no way to tell (Windows, no pid) — alive."""
    pid = o.get("pid")
    if sys.platform == "win32" or not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except OSError:
        return False  # EPERM: a process of another user is alive
    start = o.get("pid_start")
    if isinstance(start, (int, float)) and not isinstance(start, bool) and start > 0:
        now_start = _started(pid)
        return now_start is not None and abs(now_start - float(start)) > START_SLACK_S
    return False


def _session_dead(project, sid: str) -> bool:
    try:
        return _resume().session_alive(Path(project or "."), sid) is False
    except Exception:  # noqa: BLE001 — unknown: alive
        return False


def _thresholds(project) -> dict:
    try:
        if project and Path(project).is_dir():
            return machine.thresholds(Path(project))
    except Exception:  # noqa: BLE001 — unreadable settings: the defaults
        pass
    return dict(machine.DEFAULTS)


def idle(now: float | None = None, project=None) -> list[str]:
    """Records left by the dead: `run-end` — its process is dead; `task-end` — its session is dead, or no session and older
    than `machine.tmp_days`; `idle` — older than `machine.tmp_days` (of the record's project, else of `project`)."""
    now = time.time() if now is None else now
    recs = jdi_machine.created()
    if not recs:
        return []
    picked, sessions, limits = [], {}, {}
    for rec in recs:
        o = rec.get("owner") if isinstance(rec.get("owner"), dict) else {}
        where = o.get("project") or project
        if where not in limits:
            limits[where] = float(_thresholds(where)["tmp_days"]) * 86400
        days = limits[where]
        try:
            old = now - float(rec.get("created") or now) > days
        except (TypeError, ValueError):
            old = False
        how, sid = rec.get("cleanup"), o.get("session")
        if how == "run-end":
            go = _run_dead(o)
        elif how == "task-end" and isinstance(sid, str) and sid:
            if sid not in sessions:
                sessions[sid] = _session_dead(o.get("project"), sid)
            go = sessions[sid]
        else:
            go = how in ("task-end", "idle") and old
        if go:
            picked.append(rec)
    return _clean(picked, "left by ended runs and sessions")


def _labels_ok(container: str) -> str | None:
    """The container's id when it runs with the labels of the compose project `jdi` and `jdi.run`; else None."""
    fmt = ("{{.Id}}\t{{.State.Running}}\t{{index .Config.Labels \"" + containers.COMPOSE + "\"}}\t"
           "{{index .Config.Labels \"" + containers.LABEL + "\"}}")
    r = containers._docker("inspect", "--format", fmt, container)
    if r is None or r.returncode != 0:
        return None
    row = (r.stdout.strip().split("\t") + [""] * 4)[:4]
    cid, running, comp, mark = row
    if running != "true" or comp != SHARED_PROJECT or mark in ("", "<no value>") or not CONTAINER.match(cid):
        return None
    return cid


def idle_services(now: float | None = None, project=None) -> list[str]:
    """`docker stop` of the shared services `owner: jdi` no record refers to and unused for `machine.service_idle_h`; the
    image and volumes stay. The choice is made under the registry lock; a container without the labels stays."""
    now = time.time() if now is None else now
    if not jdi_machine.load()["services"]:
        return []
    why = jdi_machine.trusted()
    if why:
        return [why]
    hours = float(_thresholds(project)["service_idle_h"])

    def pick(d):
        used = {r.get("service") for r in d["created"] if isinstance(r, dict)}
        out = []
        for sid, row in sorted(d["services"].items()):
            if not isinstance(row, dict) or row.get("owner") != "jdi" or sid in used:
                continue
            try:
                last = max(float(row.get("last_used") or 0), float(row.get("checked") or 0))
            except (TypeError, ValueError):
                continue
            if now - last >= hours * 3600:
                out.append((sid, row.get("container")))
        return out
    stopped, lines = [], []
    for sid, name in jdi_machine.update(pick):
        cid = _labels_ok(name) if isinstance(name, str) and CONTAINER.match(name) else None
        if cid is None:
            lines.append(f"services: {sid} not stopped — container {name!r} is not a running one of compose `jdi`")
            continue
        r = containers._docker("stop", cid)
        if r is not None and r.returncode == 0:
            stopped.append(sid)
    head = [f"services: stopped {len(stopped)} idle over machine.service_idle_h {hours:g} ({', '.join(stopped)})"]
    return (head if stopped else []) + lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("end-run")
    r.add_argument("run")
    t = sub.add_parser("end-task")
    t.add_argument("project")
    t.add_argument("task")
    i = sub.add_parser("idle")
    i.add_argument("--project", default=".")
    a = ap.parse_args()
    if a.cmd == "end-run":
        lines = end_run(a.run)
    elif a.cmd == "end-task":
        lines = end_task(a.project, a.task)
    else:
        lines = idle(project=Path(a.project).resolve())
        if containers.docker_ok():
            lines += idle_services(project=Path(a.project).resolve())
    for ln in lines:
        print(ln)
    return 0


if __name__ == "__main__":
    sys.exit(main())
