"""Track local Codex sessions started by the JDI wrapper."""
from __future__ import annotations

import fcntl
import json
import os
import time
from tempfile import NamedTemporaryFile
from contextlib import contextmanager
from pathlib import Path

LEASE_ENV = "JDI_CODEX_STAGE_LEASE"
LEASES = Path(".jdi/state")  # new leases (`workdir.STATE`)
OLD_LEASES = Path(".jdi/tmp")  # leases of a wrapper started before the move: still read
FRESH_MIN = 60  # a lease older than this is not a live session


def write_state(path, state):
    target = path.with_suffix(".json")
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as temp:
        json.dump(state, temp)
    Path(temp.name).replace(target)


@contextmanager
def lease(project):
    path = project / LEASES / f"codex-session-{os.getpid()}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    previous = os.environ.get(LEASE_ENV)
    with path.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        write_state(path, {"busy": True})
        os.environ[LEASE_ENV] = str(path)
        try:
            yield
        finally:
            if previous is None:
                os.environ.pop(LEASE_ENV, None)
            else:
                os.environ[LEASE_ENV] = previous


def event_state(project, session, busy):
    value = os.environ.get(LEASE_ENV)
    if value:
        path = Path(value)
        if path.parent.resolve() in {(project / d).resolve() for d in (LEASES, OLD_LEASES)} and path.is_file():
            write_state(path, {"session": session, "busy": busy})


def lease_files(project):
    return [p for d in (LEASES, OLD_LEASES) for p in sorted((project / d).glob("codex-session-*.lock"))]


def held(path):
    """Is the lease lock held by a live wrapper (None: unreadable)."""
    try:
        with path.open() as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except OSError:
        return None
    return False


def stage_alive(project, session):
    """Does Codex session `session` run now: a lease held under flock, its JSON names the session and is at most
    FRESH_MIN old, and it is not this process's own lease. No leases at all — None (unknown)."""
    paths = lease_files(project)
    if not paths:
        return None
    own = os.environ.get(LEASE_ENV)
    own = Path(own).resolve() if own else None
    for path in paths:
        if own is not None and path.resolve() == own:
            continue
        if held(path) is not True:
            continue
        target = path.with_suffix(".json")
        try:
            state = json.loads(target.read_text(encoding="utf-8"))
            fresh = time.time() - target.stat().st_mtime <= FRESH_MIN * 60
        except (OSError, ValueError):
            continue
        if isinstance(state, dict) and state.get("session") == session and fresh:
            return True
    return False


def stage_state(project):
    paths = lease_files(project)
    if not paths:
        return {}
    live = []
    for path in paths:
        try:
            with path.open() as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            target = path.with_suffix(".json")
            try:
                state = json.loads(target.read_text(encoding="utf-8"))
                state["idle_min"] = round(max(0, time.time() - target.stat().st_mtime) / 60, 1)
            except (OSError, ValueError):
                state = {"busy": True}
            pid = path.stem.rsplit("-", 1)[-1]
            if pid.isdecimal():
                state["pid"] = int(pid)
                live.append(state)
        except OSError:
            continue
    return {"alive": bool(live), "busy": any(s.get("busy", True) for s in live),
            "pids": [s["pid"] for s in live], "idle_min": min((s.get("idle_min", 0) for s in live), default=None),
            "session": live[0].get("session") if len(live) == 1 else None}
