"""Track local Codex sessions started by the JDI wrapper."""
from __future__ import annotations

import fcntl
import json
import os
import re
import signal
import stat
import threading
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


def _open_locked(path):
    """Open the lease lock and take it; the path must still name the locked file (a trimmer may have removed it
    between the open and the lock): else open again."""
    while True:
        lock = path.open("w")
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            same = os.path.samestat(os.fstat(lock.fileno()), os.lstat(path))
        except FileNotFoundError:
            same = False
        if same:
            return lock
        lock.close()


def _raise_exit(*_):
    raise SystemExit(143)


@contextmanager
def lease(project):
    path = project / LEASES / f"codex-session-{os.getpid()}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    previous = os.environ.get(LEASE_ENV)
    old_term = None
    if threading.current_thread() is threading.main_thread():
        # SIGTERM ends the wrapper through `finally`: the lease does not outlive it
        old_term = signal.signal(signal.SIGTERM, _raise_exit)
    lock = _open_locked(path)
    try:
        write_state(path, {"busy": True})
        os.environ[LEASE_ENV] = str(path)
        yield
    finally:
        if previous is None:
            os.environ.pop(LEASE_ENV, None)
        else:
            os.environ[LEASE_ENV] = previous
        path.with_suffix(".json").unlink(missing_ok=True)  # under our own lock: json first, then the lock file
        path.unlink(missing_ok=True)
        lock.close()
        if old_term is not None:
            signal.signal(signal.SIGTERM, old_term)


def _own_file(path):
    """lstat of a regular file (not a link) of the current user, else None."""
    try:
        st = os.lstat(path)
    except OSError:
        return None
    return st if stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() else None


def trim_leases(project):
    """Remove leases of dead wrappers from `<project>/.jdi/state/` only (not `.jdi/tmp/`): a lock nobody holds
    (taken here under `LOCK_EX|LOCK_NB`, same file as the path) with its json, and a json without its lock. Links,
    other names, other users' files, this process's own lease are left. Returns the removed names."""
    folder = project / LEASES
    if folder.is_symlink() or not folder.is_dir():
        return []
    own = os.environ.get(LEASE_ENV)
    own = Path(own).name if own else None
    removed = []
    for path in sorted(folder.glob("codex-session-*")):
        match = re.fullmatch(r"codex-session-[0-9]+\.(lock|json)", path.name)
        if not match or path.name == own or _own_file(path) is None:
            continue
        if match.group(1) == "json":
            lock_path = path.with_suffix(".lock")
            if not lock_path.exists() and not lock_path.is_symlink():
                path.unlink(missing_ok=True)
                removed.append(path.name)
            continue
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except OSError:
            continue
        with os.fdopen(fd) as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                continue
            after = _own_file(path)
            if after is None or not os.path.samestat(os.fstat(lock.fileno()), after):
                continue
            target = path.with_suffix(".json")
            if _own_file(target) is not None:
                target.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
            removed.append(path.name)
    return removed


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
    FRESH_MIN old, and it is not this process's own lease. Leases of dead wrappers are removed first
    (`trim_leases`). No leases at all — None (unknown)."""
    trim_leases(project)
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
