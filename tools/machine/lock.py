#!/usr/bin/env python3
"""Machine queue of heavy runs: `selfcheck.py` and other heavy check runs of every project and copy on this machine
take slots `selfcheck-machine-<i>.lock` (flock) in one folder and wait for each other instead of loading it at once.

  lock.py holders [--json]   — live holders of the machine slots (a record without a held flock is not a holder)

A slot's owner line: `<pid> <epoch> <tag> limit=<part limit s> [task=<key>] [copy=<path>]`; an older line without
`task`/`copy` is read the same. The holder exports `DF_MACHINE_HELD=<pid>` to its children: a nested run under a live
ancestor with that pid does not wait for its own holder.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows: `jdi_state.locked` (msvcrt), a single attempt without waiting
    fcntl = None

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "lang"))
from terms import en  # noqa: E402

LOCK_TIMEOUT = 1800  # seconds to wait for a holder, at least: `_wait_limit`
BUSY_EVERY = 300  # seconds between repeated «busy: …» lines while waiting
POLL = 1.0  # seconds between attempts
SLOT = "selfcheck-machine-{}.lock"
HELD_ENV = "DF_MACHINE_HELD"
OWNER = re.compile(r"^(\d+) (\d+)(?: (?!limit=|task=|copy=)(\S+))?(?: limit=(\d+))?(?: task=(\S+))?(?: copy=(.+))?$")


def lock_dir() -> Path:
    """The one folder of machine and project lock files: `DF_LOCK_DIR`, else `~/.cache/jdi`."""
    return Path(os.environ.get("DF_LOCK_DIR") or Path.home() / ".cache" / "jdi")


def project_lock(root: Path) -> Path:
    """The run lock of one copy (`selfcheck.py`, `parallel.py`): one name for both readers."""
    return lock_dir() / f"selfcheck-{hashlib.sha1(str(root).encode()).hexdigest()[:10]}.lock"


def slot_count() -> int:
    """Heavy runs at once on this machine: `DF_MACHINE_SLOTS`, else half the cores, at most 4."""
    try:
        return max(1, int(os.environ.get("DF_MACHINE_SLOTS") or 0) or min(4, max(1, (os.cpu_count() or 4) // 2)))
    except ValueError:
        return 4


def owner_line(tag: str, limit: int, task: str | None, copy: Path | None) -> str:
    """The owner line this process writes into a slot it took."""
    line = f"{os.getpid()} {int(time.time())} {tag} limit={limit}"
    if task:
        line += f" task={'_'.join(str(task).split())}"
    return f"{line} copy={copy}" if copy else line


def parse_owner(text: str) -> dict:
    """Fields of an owner line; a missing or unreadable field — None."""
    m = OWNER.match(text.strip())
    if not m:
        return dict.fromkeys(("pid", "since", "tag", "limit", "task", "copy"))
    pid, since, tag, limit, task, copy = m.groups()
    return {"pid": int(pid), "since": int(since), "tag": tag, "limit": int(limit) if limit else None,
            "task": task, "copy": copy}


def owner_of(path: Path) -> str | None:
    """The owner line of a lock file another open holds now; free, missing or no `fcntl` — None; held without a line — ''."""
    if fcntl is None:
        return None
    try:
        f = open(path, "a")  # noqa: SIM115 — never truncate a lock file
    except OSError:
        return None
    with f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(f, fcntl.LOCK_UN)
            return None
        except BlockingIOError:
            try:
                return path.read_text(encoding="utf-8").strip()
            except OSError:
                return ""


def _slot_number(path: Path) -> int:
    m = re.search(r"(\d+)\.lock$", path.name)
    return int(m.group(1)) if m else -1


def _holders_of(paths: list[Path]) -> list[dict]:
    out = []
    for p in paths:
        text = owner_of(p)
        if text is not None:
            out.append({**parse_owner(text), "slot": p.name})
    return out


def holders() -> list[dict]:
    """Live holders of the machine slots (flock held — the OS drops it when the process dies), with `slot` — the file."""
    d = lock_dir()
    if fcntl is None or not d.is_dir():
        return []
    return _holders_of(sorted(d.glob(SLOT.format("*")), key=_slot_number))


def _describe(h: dict) -> str:
    since = time.strftime("%Y-%m-%d %H:%M", time.localtime(h["since"])) if h.get("since") else "?"
    return (f"{h.get('tag') or '?'} pid {h.get('pid') or '?'}, copy {h.get('copy') or '?'}, "
            f"task {h.get('task') or '?'}, since {since}")


def _busy(paths: list[Path]) -> str:
    hs = _holders_of(paths)
    return "busy: " + ("; ".join(map(_describe, hs)) if hs else f"{len(paths)} machine slot(s) held")


def _wait_limit(timeout: int | None, limit: int, paths: list[Path]) -> int:
    """`timeout`, else `DF_LOCK_TIMEOUT`, else the largest of LOCK_TIMEOUT and 2 × the part limit (own and holders')."""
    if timeout is not None:
        return timeout
    if os.environ.get("DF_LOCK_TIMEOUT"):
        return int(os.environ["DF_LOCK_TIMEOUT"])
    return max([LOCK_TIMEOUT, 2 * limit, *(2 * h["limit"] for h in _holders_of(paths) if h["limit"])])


class MachineBusy(Exception):
    """The wait reached its limit: `line` — «busy: …» to print; the caller exits with code 2."""

    def __init__(self, line: str):
        super().__init__(line)
        self.line = line


class Held:
    """Slots this run holds (closing releases them and restores `DF_MACHINE_HELD`); no slots — a no-op hold."""

    def __init__(self, stack: ExitStack | None = None, slots: list[str] | None = None):
        self.stack, self.slots = stack, slots or []
        self._env = os.environ.get(HELD_ENV)
        if stack is not None:
            os.environ[HELD_ENV] = str(os.getpid())

    def close(self):
        if self.stack is None:
            return
        self.stack.close()
        self.stack = None
        if self._env is None:
            os.environ.pop(HELD_ENV, None)
        else:
            os.environ[HELD_ENV] = self._env

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _ppid(pid: int) -> int | None:
    if pid == os.getpid():
        return os.getppid()
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
    except (OSError, IndexError, ValueError):
        pass
    try:
        out = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True, timeout=5).stdout
        return int(out.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def nested() -> bool:
    """`DF_MACHINE_HELD` names a live process that is this one or its ancestor: the slot is already this tree's."""
    value = os.environ.get(HELD_ENV, "")
    if not value.isdigit() or not _alive(int(value)):
        return False
    held, pid, seen = int(value), os.getpid(), set()
    while pid and pid > 1 and pid not in seen and len(seen) < 100:
        if pid == held:
            return True
        seen.add(pid)
        pid = _ppid(pid)
    return False


def _try(f) -> bool:
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except BlockingIOError:
        return False


def _same(f, path: Path) -> bool:
    """The open file is the one the path names now (same device and inode, the path itself, not a link); gone — not."""
    try:
        return os.path.samestat(os.fstat(f.fileno()), os.lstat(path))
    except OSError:
        return False


def _open_lock(path: Path):
    """The lock file at `path` for append, created if missing, never through a link (`O_NOFOLLOW`): a link — OSError
    (ELOOP). Never truncated: another run may hold it."""
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0), 0o666)
    return os.fdopen(fd, "a+")


REOPEN_TRIES = 3  # re-opens of a lock path in one attempt whose file is not the path's (unlinked under us); then — a wait


STALE = re.compile(r"^selfcheck-[0-9a-f]{10}\.lock$")  # a copy's run lock; not the machine slots `selfcheck-machine-<i>.lock`


def trim_stale(days: float, now: float | None = None) -> list[str]:
    """Unlink free copy lock files (`STALE` names, regular files) of `lock_dir()` untouched for `days`: only under
    `LOCK_EX|LOCK_NB` on the file itself and with its inode still the path's, so a run waiting on it re-opens the path
    (`wait_lock`). Returns the removed names; no `fcntl` — nothing."""
    d = lock_dir()
    if fcntl is None or not d.is_dir():
        return []
    cutoff = (time.time() if now is None else now) - days * 86400
    gone = []
    for p in sorted(d.glob("selfcheck-*.lock")):
        if not STALE.match(p.name):
            continue
        try:
            st = os.lstat(p)  # a link, not a regular file or another user's file — never touched
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mtime >= cutoff:
                continue
            # read-only, no link followed: a lock another run holds is never truncated
            with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
                if _try(f) and _same(f, p) and os.fstat(f.fileno()).st_mtime < cutoff:
                    p.unlink()
                    gone.append(p.name)
        except OSError:
            continue
    return gone


def _claim(f, line: str):
    f.seek(0)
    f.truncate()
    f.write(line)
    f.flush()


def _without_flock(paths: list[Path], exclusive: bool, line: str) -> Held:
    """No `fcntl`: on Windows one attempt per slot via `jdi_state.locked`; not taken — the run goes without the queue."""
    if sys.platform == "win32":
        sys.path.insert(0, str(DF / "tools" / "data"))
        from jdi_state import locked
        stack, got = ExitStack(), []
        for p in paths:
            f = stack.enter_context(open(p, "a+"))  # noqa: SIM115 — closed by the stack
            try:
                stack.enter_context(locked(f))
            except OSError:
                if exclusive:
                    break
                continue
            got.append((p, f))
            if not exclusive:
                break
        if got and (not exclusive or len(got) == len(paths)):
            for _, f in got:
                _claim(f, line)
            return Held(stack, [p.name for p, _ in got])
        stack.close()
    print(f"machine lock skipped: {sys.platform}", flush=True)
    return Held()


def heavy(tag: str, *, exclusive: bool = False, task: str | None = None, copy: Path | None = None,
          limit: int = 1200, timeout: int | None = None) -> Held:
    """Take a machine slot for a heavy run (`exclusive` — all slots, by ascending number); all busy — «busy: …» at once
    and every BUSY_EVERY s, over the wait limit — `MachineBusy`. Under `DF_MACHINE_HELD` of a live ancestor — no-op."""
    if nested():
        return Held()
    d = lock_dir()
    d.mkdir(parents=True, exist_ok=True)
    paths = [d / SLOT.format(i) for i in range(slot_count())]
    line = owner_line(tag, limit, task, copy)
    if fcntl is None:
        return _without_flock(paths, exclusive, line)
    files = [open(p, "a+") for p in paths]  # noqa: SIM115 — never truncate a lock another run holds
    got, start, said = [], time.monotonic(), None
    try:
        while True:
            if exclusive:
                while len(got) < len(files) and _try(files[len(got)]):
                    got.append(files[len(got)])
                if len(got) == len(files):
                    break
                waited = [paths[len(got)]]
            else:
                f = next((f for f in files if _try(f)), None)
                if f is not None:
                    got.append(f)
                    break
                waited = paths
            now = time.monotonic()
            if said is None or now - said >= BUSY_EVERY:
                print(_busy(waited), flush=True)
                said = now
            wait = _wait_limit(timeout, limit, waited)
            if now - start > wait:
                raise MachineBusy(f"{_busy(waited)} — waited over {wait} s (DF_LOCK_TIMEOUT); wait for it or stop it, "
                                  "then repeat")
            time.sleep(POLL)
    except BaseException:
        for f in files:
            f.close()
        raise
    stack = ExitStack()
    for p, f in zip(paths, files):
        if any(f is g for g in got):
            _claim(f, line)
            stack.enter_context(f)
        else:
            f.close()
    return Held(stack, [p.name for p, f in zip(paths, files) if any(f is g for g in got)])


def wait_lock(paths: list[Path], waiting: str, timeout_what: str, line: str):
    """The first free of the lock files with `line` as its owner (a project's run lock); all busy — print `waiting`
    and wait, over the wait limit — the «not run» line and exit 2. No `fcntl` — the first file, unlocked. A lock path that
    is a link (or cannot be opened) — the «not run» line naming it and exit 2 at once, never a wait."""
    for p in paths:
        p.parent.mkdir(parents=True, exist_ok=True)
    files = []

    def opened(p: Path):
        try:
            return _open_lock(p)
        except OSError as e:
            for f in files:
                f.close()
            print(f"{en('selfcheck.not-run')}: {timeout_what} — lock file {p} is not a regular file of its own "
                  f"({e.strerror}; a link is never followed); remove it, then repeat", flush=True)
            sys.exit(2)

    for p in paths:
        files.append(opened(p))
    if fcntl is None:
        print(f"lock skipped: {sys.platform}", flush=True)
        for f in files[1:]:
            f.close()
        return files[0]
    own = parse_owner(line)["limit"] or 0

    def take():
        """The first lock file taken whose path still names the opened file (a trim may have unlinked it while we waited)."""
        for i, p in enumerate(paths):
            for _ in range(REOPEN_TRIES):  # bounded: a path that keeps naming another file — the next attempt, after POLL
                if not _try(files[i]):
                    break
                if _same(files[i], p):
                    return files[i]
                files[i].close()
                files[i] = opened(p)  # the new file at the path; a link there now — refused
        return None

    got = take()
    if got is None:
        print(waiting, flush=True)
        start = time.monotonic()
        while got is None:
            time.sleep(POLL)
            got = take()
            wait = _wait_limit(None, own, paths)
            if got is None and time.monotonic() > start + wait:
                print(f"{en('selfcheck.not-run')}: {timeout_what} over {wait} s (DF_LOCK_TIMEOUT; default 2 × the part "
                      "limit) — a hung run? wait for it or stop it, then repeat", flush=True)
                sys.exit(2)
    _claim(got, line)
    for f in files:
        if f is not got:
            f.close()
    return got


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Machine queue of heavy runs.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("holders", help="live holders of the machine slots").add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    hs = holders()
    if args.json:
        print(json.dumps(hs, ensure_ascii=False))
    else:
        print("\n".join(f"{h['slot']}: {_describe(h)}" for h in hs)
              or f"no holders: {slot_count()} machine slot(s) free ({lock_dir()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
