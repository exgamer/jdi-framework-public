#!/usr/bin/env python3
"""Machine queue of heavy runs: `selfcheck.py` and other heavy check runs of every project and copy on this machine
take slots `selfcheck-machine-<i>.lock` (flock) in one folder and wait for each other instead of loading it at once.

  lock.py holders [--json]   — live holders of the machine slots and the waiting runs (a record without a held flock is
                               not a holder; a false record is dropped with a «dropped a false lock record» line)

Every hold and wait is also a record of the machine registry (`jdi_machine` section `runs`): written after the flock is
taken (a wait — at its start), dropped before the flock is released and at exit. A killed process leaves its record: the
first reader (`runs`/`verified`: `holders`, a waiting run, `jdi_machine.py show`) checks the process, its start and the
flock and drops a false one. A registry failure — one line, the queue goes on by flock. A wait cycle through the records
— `SelfLock` at once; a wait for any of several holders is a cycle only when each of them leads back.

A slot's owner line: `<pid> <epoch> <tag> limit=<part limit s> [task=<key>] [copy=<path>] [start=<process start epoch>]`;
`start=` is always the last field; an older line without `start`/`task`/`copy` is read the same. A nested run does not
wait for its own holder: a live holder of a machine slot of `lock_dir()` whose pid, with a matching start, is this
process or its ancestor (`nested`). For the room wait (`machine.py`) the holder may be in another lock folder (a proof or
a tool runs the nested run with its own `DF_LOCK_DIR` or `HOME`): the inherited `HOLDER_ENV` names where to look, the
holder is still checked as a live ancestor with a matching start (`outer`) — the variable alone proves nothing.
"""

from __future__ import annotations

import argparse
import atexit
import hashlib
import itertools
import json
import os
import re
import stat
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
sys.path.insert(0, str(DF / "tools" / "data"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from terms import en  # noqa: E402
import jdi_machine  # noqa: E402 — the registry: section `runs`
import proc  # noqa: E402 — start time and ancestors of a pid

LOCK_TIMEOUT = 1800  # seconds to wait for a holder, at least: `_wait_limit`
BUSY_EVERY = 300  # seconds between repeated «waiting …» lines while waiting
POLL = 1.0  # seconds between attempts
SLOT = "selfcheck-machine-{}.lock"
HOLDER_ENV = "JDI_MACHINE_HOLDER"  # the lock folder where this process holds machine slots; inherited by its children
OWNER = re.compile(r"^(\d+) (\d+)(?: (?!limit=|task=|copy=|start=)(\S+))?(?: limit=(\d+))?(?: task=(\S+))?"
                   r"(?: copy=(.+?))?(?: start=(\d+))?$")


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
    if copy:
        line += f" copy={copy}"
    began = proc.started(os.getpid())
    return f"{line} start={int(began)}" if began else line


def parse_owner(text: str) -> dict:
    """Fields of an owner line; a missing or unreadable field — None (`start` — the holder's process start, a number)."""
    m = OWNER.match(text.strip())
    if not m:
        return dict.fromkeys(("pid", "since", "tag", "limit", "task", "copy", "start"))
    pid, since, tag, limit, task, copy, began = m.groups()
    return {"pid": int(pid), "since": int(since), "tag": tag, "limit": int(limit) if limit else None,
            "task": task, "copy": copy, "start": float(began) if began else None}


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


def _mmss(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 60}:{s % 60:02d}"


def _holders_text(paths: list[Path], found: list[dict] | None = None) -> str:
    hs = _holders_of(paths) if found is None else found
    return "; ".join(map(_describe, hs)) if hs else f"{len(paths)} machine slot(s) held"


def _wait_limit(timeout: int | None, limit: int, paths: list[Path], found: list[dict] | None = None) -> tuple[int, str]:
    """(seconds, source): `timeout`, else `DF_LOCK_TIMEOUT`, else the largest of LOCK_TIMEOUT and 2 × the part limit
    (own and holders'); the source names which one decided."""
    if timeout is not None:
        return timeout, "timeout"
    if os.environ.get("DF_LOCK_TIMEOUT"):
        return int(os.environ["DF_LOCK_TIMEOUT"]), "DF_LOCK_TIMEOUT"
    best = (LOCK_TIMEOUT, "LOCK_TIMEOUT")
    if 2 * limit > best[0]:
        best = (2 * limit, "2 × own limit")
    for h in (_holders_of(paths) if found is None else found):
        if h["limit"] and 2 * h["limit"] > best[0]:
            best = (2 * h["limit"], f"2 × limit of {h.get('tag') or '?'} pid {h.get('pid') or '?'}")
    return best


class MachineBusy(Exception):
    """The wait reached its limit: `line` — «not run: …» to print; the caller exits with code 2."""

    def __init__(self, line: str):
        super().__init__(line)
        self.line = line


class SelfLock(MachineBusy):
    """The holder is an ancestor (a copy lock) or a wait cycle: waiting would never end."""


_SAID = False  # the registry failure line is printed once per process
_SEQ = itertools.count(1)
_OPEN: set[str] = set()  # ids of the records this process wrote and has not dropped yet
_STARTS: dict[int, float | None] = {}


def _registry(fn, *args, default=None):
    """One registry call; a failure — one line, the queue goes on by flock, never an exception."""
    global _SAID
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001 — any registry failure must leave the queue working
        if not _SAID:
            _SAID = True
            why = (str(e).strip().splitlines() or [type(e).__name__])[0][:200]
            print(f"machine registry: {why} — the queue goes by flock", flush=True)
        return default


def _own_start() -> float | None:
    pid = os.getpid()
    if pid not in _STARTS:
        _STARTS[pid] = proc.started(pid)
    return _STARTS[pid]


def _new_id() -> str:
    return f"{os.getpid()}-{int(_own_start() or 0)}-{next(_SEQ)}"


def _record(rid: str, state: str, resource: str, slots: list[str], tag, task, copy, limit, waits=None) -> dict:
    return {"id": rid, "pid": os.getpid(), "start": _own_start(), "state": state, "resource": resource,
            "slots": slots, "waits": waits, "lock_dir": str(lock_dir()), "tag": tag, "task": task,
            "project": os.path.realpath(copy) if copy else None, "copy": str(copy) if copy else None, "limit": limit}


def _waits(hs: list[dict], first: Path) -> dict:
    """`waits` of a wait record: `pids` — every holder the run waits for (any of them frees it), `starts` — their process
    starts (None — unknown), `pid` — the first."""
    named = [h for h in hs if h.get("pid")]
    pids = [h["pid"] for h in named]
    return {"pid": pids[0] if pids else None, "pids": pids, "starts": [h.get("start") for h in named], "lock": first.name}


def _put(rec: dict) -> bool:
    if _registry(jdi_machine.put_run, rec) is None:
        return False
    _OPEN.add(rec["id"])
    return True


def _drop(rid: str) -> None:
    _OPEN.discard(rid)
    _registry(jdi_machine.drop_runs, [rid])


def _drop_open() -> None:
    """At exit: the records this process still has (an error path); a forked child keeps only its own."""
    mine = [i for i in _OPEN if i.startswith(f"{os.getpid()}-")]
    if mine:
        _registry(jdi_machine.drop_runs, mine)


atexit.register(_drop_open)


def _recorded(held, resource: str, tag, task, copy, limit, rid: str | None = None):
    """The `hold` record of a taken lock (replacing this run's `wait` record of the same id); `held.record_id` is set."""
    if held.slots:
        rid = rid or _new_id()
        if _put(_record(rid, "hold", resource, held.slots, tag, task, copy, limit)):
            held.record_id = rid
    return held


def _false_reason(r: dict) -> str | None:
    """Why a record is false — its process is gone or another one now (a reused pid), or a lock it names is not held; else None."""
    pid = r.get("pid")
    if not isinstance(pid, int) or isinstance(pid, bool):
        return "no pid"
    same = proc.same(pid, r.get("start"))
    if same is False or (same is None and not proc.alive(pid)):
        return "its process is gone"
    if fcntl is not None:
        folder = Path(r.get("lock_dir") or lock_dir())
        for name in r.get("slots") or []:
            if owner_of(folder / name) is None:
                return f"{name} is not held"
    return None


def _drop_false(bad: dict, note=None) -> None:
    """Remove the records of `bad` ({(id, state): (record, reason)}) that are still there; a line per record removed, at
    most `jdi_machine.SHOW_LIMIT`, the rest counted in one line; `note` — where the lines go (default stdout)."""
    def fn(d):
        gone = [r for r in d["runs"] if isinstance(r, dict) and (r.get("id"), r.get("state")) in bad]
        d["runs"] = [r for r in d["runs"] if not (isinstance(r, dict) and (r.get("id"), r.get("state")) in bad)]
        return gone
    gone = _registry(jdi_machine.update, fn, default=[])
    for r in gone[:jdi_machine.SHOW_LIMIT]:
        print(f"dropped a false lock record: {r.get('state')} {_describe(r)} ({bad[(r.get('id'), r.get('state'))][1]})",
              file=note or sys.stdout, flush=True)
    if len(gone) > jdi_machine.SHOW_LIMIT:
        print(f"dropped {len(gone) - jdi_machine.SHOW_LIMIT} more false lock records", file=note or sys.stdout, flush=True)


def verified(found: list, note=None) -> list[dict]:
    """The records of `found` that are true; a false one — the process is gone, started otherwise, or its lock is not
    held — is dropped from the registry with a «dropped a false lock record» line (`note` — where, default stdout).
    The one reality check of the `runs` section: `runs`, a waiting run and `jdi_machine.py show` go through it."""
    keep, bad = [], {}
    for r in found:
        if not isinstance(r, dict):
            continue
        why = _false_reason(r)
        if why is None:
            keep.append(r)
        else:
            bad[(r.get("id"), r.get("state"))] = (r, why)
    if bad:
        _drop_false(bad, note)
    return keep


def runs(project: str | None = None, note=None) -> list[dict]:
    """Records of the live holders and waiters (`project` — by the real path of its copy), false ones dropped (`verified`)."""
    return verified(_registry(jdi_machine.runs, project, default=[]), note)


def _label(r: dict) -> str:
    return f"{r.get('tag') or '?'} pid {r.get('pid')}"


def _waits_for(r: dict) -> list[tuple[int, float | None]]:
    """The holders a `wait` record waits for — any of them frees it — as (pid, start): `waits.pids` with `waits.starts`;
    an older record — `waits.pid`, start unknown."""
    w = r.get("waits") or {}
    pids = w.get("pids") if isinstance(w.get("pids"), list) else [w.get("pid")]
    starts = w.get("starts") if isinstance(w.get("starts"), list) and len(w["starts"]) == len(pids) else [None] * len(pids)
    return [(p, s if isinstance(s, (int, float)) and not isinstance(s, bool) else None) for p, s in zip(pids, starts)
            if isinstance(p, int) and not isinstance(p, bool) and p > 0]


def _chain(rows: dict, pid: int, limit: int = 100) -> list[int]:
    """`pid` and its parents by one process table `rows` (pid -> (ppid, start)); a broken or cyclic chain stops."""
    out = []
    while isinstance(pid, int) and pid > 0 and pid not in out and len(out) < limit:
        out.append(pid)
        pid = rows[pid][0] if pid in rows else 0
    return out


def _cycle(rid: str | None, tag: str, holders: list[tuple[int, float | None]]) -> str | None:
    """The chain text when this wait never ends through the `wait` records: every one of `holders` (pid, start; any of
    them would free the wait) leads back to this process or its ancestor — the same pid and start (a pid alone or an
    unknown start is not this tree: pid 1 or a reused pid is everyone's ancestor). A holder leads back when a `wait`
    record of its subtree (the record's process is the holder or its descendant) waits only for holders that lead back;
    else None."""
    if not holders:
        return None
    others = [r for r in runs() if r.get("state") == "wait" and r.get("id") != rid and _waits_for(r)
              and isinstance(r.get("pid"), int)]
    if not others:
        return None
    rows = proc.table()
    live = [(r, {p: rows[p][1] for p in _chain(rows, r["pid"]) if p in rows}) for r in others]
    mine = _ancestors()

    def ours(pid: int, start: float | None) -> bool:
        return start is not None and mine.get(pid) is not None and abs(mine[pid] - start) <= proc.START_SLACK_S

    def back(pid: int, start: float | None, path: list[str], seen: frozenset) -> list[str] | None:
        """The labels from the holder `pid` back to this tree; None — it does not lead back (a loop not through this
        tree is another runs' cycle, not this one's)."""
        if ours(pid, start):
            return path
        if pid in seen:
            return None
        seen = seen | {pid}
        for r, tree in live:
            if start is None or tree.get(pid) is None or abs(tree[pid] - start) > proc.START_SLACK_S:
                continue  # the holder (pid and start) is not in the record's subtree
            ways = [back(w, ws, path + [_label(r)], seen) for w, ws in _waits_for(r)]
            if all(w is not None for w in ways):
                return ways[0]
        return None

    ways = [back(h, hs, [], frozenset()) for h, hs in holders]
    if any(w is None for w in ways):
        return None
    me = f"{tag} pid {os.getpid()}"
    return " → ".join([me, *ways[0], me])


class Held:
    """Slots this run holds (closing releases them); no slots — a no-op hold. `record_id` — the run's registry record."""

    def __init__(self, stack: ExitStack | None = None, slots: list[str] | None = None):
        self.stack, self.slots = stack, slots or []
        self.record_id: str | None = None
        self._marked: tuple[str | None] | None = None  # the `HOLDER_ENV` value before `mark` (None inside — unset)

    def mark(self) -> None:
        """This run holds slots of `lock_dir()`: its children find the holder by `HOLDER_ENV` (`outer`)."""
        if self._marked is None:
            self._marked = (os.environ.get(HOLDER_ENV),)
            os.environ[HOLDER_ENV] = str(lock_dir().resolve())

    def close(self):
        if self._marked is not None:  # before the flock goes: a child started later never trusts a released slot
            prev, self._marked = self._marked[0], None
            if prev is None:
                os.environ.pop(HOLDER_ENV, None)
            else:
                os.environ[HOLDER_ENV] = prev
        if self.record_id:  # the record goes before the flock: a held record always has its flock
            _drop(self.record_id)
            self.record_id = None
        if self.stack is None:
            return
        self.stack.close()
        self.stack = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


_ANCESTORS: tuple[int, dict[int, float | None]] | None = None  # (this pid, {ancestor pid: its start}): a fork re-reads


def _ancestors() -> dict[int, float | None]:
    """This process and its ancestors with their starts (pid -> start), from one process table per process: a cached
    pid is this tree's only with the same start — an ancestor that died and whose pid a new run took is not."""
    global _ANCESTORS
    if _ANCESTORS is None or _ANCESTORS[0] != os.getpid():
        rows = proc.table()
        tree = {p: (rows[p][1] if p in rows else None) for p in _chain(rows, os.getpid())}
        if tree.get(os.getpid()) is None:
            tree[os.getpid()] = _own_start()
        _ANCESTORS = (os.getpid(), tree)
    return _ANCESTORS[1]


def _own_tree(h: dict) -> bool:
    """The holder `h` is this process or its ancestor: its start matches the cached ancestor's and the live process
    (an old line without `start`, an ancestor of unknown start — not)."""
    pid, start = h.get("pid"), h.get("start")
    if not pid or start is None:
        return False
    tree = _ancestors()
    return pid in tree and tree[pid] is not None and abs(tree[pid] - start) <= proc.START_SLACK_S \
        and proc.same(pid, start) is True


def nested() -> bool:
    """A live holder of a machine slot of `lock_dir()` is this process or its ancestor: the slot is already this tree's.
    The owner lines are read without a lock; only a slot whose line names this tree is probed for its flock (a free
    slot is never taken for a moment — a run taking it then would not wait)."""
    d = lock_dir()
    if fcntl is None or not d.is_dir():
        return False
    for p in sorted(d.glob(SLOT.format("*")), key=_slot_number):
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        if _own_tree(parse_owner(text)) and owner_of(p) == text.strip():  # held, and by the line just read
            return True
    return False


def outer() -> bool:
    """A live ancestor holds a machine slot in the folder named by the inherited `HOLDER_ENV` (any folder, not only
    `lock_dir()`): the owner lines are read without a lock and without flock — a holder wipes its line before releasing
    (`_wipe`), a dead or reused pid fails `_own_tree`. Unset, a relative or missing folder, no `fcntl` — False."""
    value = os.environ.get(HOLDER_ENV)
    if fcntl is None or not value or not os.path.isabs(value):
        return False
    d = Path(value)
    if not d.is_dir():
        return False
    for p in sorted(d.glob(SLOT.format("*")), key=_slot_number):
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        if _own_tree(parse_owner(text)):  # a partial line has no matching start: not a holder
            return True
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


def _wipe(f) -> None:
    """Empty the lock file before its flock is released: the next holder never shows the previous one's line."""
    try:
        f.seek(0)
        f.truncate()
        f.flush()
    except (OSError, ValueError):
        pass


def _take(f, line: str) -> bool:
    """The flock of a machine slot and, at once, this run's owner line: a stale line of the file's earlier holder (maybe
    an ancestor of a reader) is not shown as the new holder's longer than it takes to write."""
    if not _try(f):
        return False
    _claim(f, line)
    return True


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
    """Take a machine slot for a heavy run (`exclusive` — all slots, by ascending number); all busy — «waiting for a
    slot: …» at once and every BUSY_EVERY s, over the wait limit — `MachineBusy`. A slot held by this process or its
    ancestor (`nested`) — a no-op hold."""
    if nested():
        return Held()
    d = lock_dir()
    d.mkdir(parents=True, exist_ok=True)
    paths = [d / SLOT.format(i) for i in range(slot_count())]
    line = owner_line(tag, limit, task, copy)
    if fcntl is None:
        return _recorded(_without_flock(paths, exclusive, line), "machine", tag, task, copy, limit)
    files = [open(p, "a+") for p in paths]  # noqa: SIM115 — never truncate a lock another run holds
    got, start, said = [], time.monotonic(), None
    rid, seen = None, None
    try:
        while True:
            if exclusive:
                while len(got) < len(files) and _take(files[len(got)], line):
                    got.append(files[len(got)])
                if len(got) == len(files):
                    break
                waited = [paths[len(got)]]
            else:
                f = next((f for f in files if _take(f, line)), None)
                if f is not None:
                    got.append(f)
                    break
                waited = paths
            now = time.monotonic()
            hs = _holders_of(waited)
            wait, source = _wait_limit(timeout, limit, waited, hs)
            tail = f"waited {_mmss(now - start)}, limit {wait} s ({source})"
            due = said is None or now - said >= BUSY_EVERY
            key = tuple((h.get("pid"), h.get("start")) for h in hs)
            if key != seen or due:
                if key != seen:  # the wait starts or the holder changed: the record first, then the graph
                    rid = rid or _new_id()
                    _put(_record(rid, "wait", "machine", [p.name for p, f in zip(paths, files) if any(f is g for g in got)],
                                 tag, task, copy, limit, _waits(hs, waited[0])))
                    seen = key
                cycle = _cycle(rid, tag, [(h["pid"], h.get("start")) for h in hs if h.get("pid")])
                if cycle:
                    raise SelfLock(f"{en('selfcheck.not-run')}: self-lock: {cycle}")
            if due:
                print(f"waiting for a slot: {_holders_text(waited, hs)}; {tail}", flush=True)
                said = now
            if now - start > wait:
                raise MachineBusy(f"{en('selfcheck.not-run')}: waiting for a slot: {_holders_text(waited, hs)}; {tail}; "
                                  "wait for it or stop it, then repeat")
            time.sleep(POLL)
    except BaseException:
        if rid:
            _drop(rid)
        for f in files:
            f.close()
        raise
    stack = ExitStack()
    for p, f in zip(paths, files):
        if any(f is g for g in got):
            stack.enter_context(f)
            stack.callback(_wipe, f)  # runs before the file closes (and the flock goes)
        else:
            f.close()
    held = _recorded(Held(stack, [p.name for p, f in zip(paths, files) if any(f is g for g in got)]),
                     "machine", tag, task, copy, limit, rid)
    held.mark()
    return held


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
    me = parse_owner(line)

    def held_by(f) -> Held:
        """The taken lock file as a hold: the registry record (the same id as the wait record) and the file in a stack."""
        stack = ExitStack()
        stack.enter_context(f)
        stack.callback(_wipe, f)
        return _recorded(Held(stack, [paths[files.index(f)].name]), "copy", me["tag"], me["task"], me["copy"],
                         me["limit"], rid)

    rid = None
    if fcntl is None:
        print(f"lock skipped: {sys.platform}", flush=True)
        for f in files[1:]:
            f.close()
        return held_by(files[0])
    own = me["limit"] or 0

    def holder(hs: list[dict]) -> str:
        return "; ".join(map(_describe, hs))

    def refuse_self():
        """The copy lock is held by this process or its ancestor: waiting would never end — refuse at once."""
        mine = [h for h in _holders_of(paths) if _own_tree(h)]
        if mine:
            for f in files:
                f.close()
            print(f"{en('selfcheck.not-run')}: {timeout_what} — self-lock: {'; '.join(map(_describe, mine))}", flush=True)
            sys.exit(2)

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
        refuse_self()
        start, said, seen = time.monotonic(), None, None
        while got is None:
            now = time.monotonic()
            hs = _holders_of(paths)
            wait, source = _wait_limit(None, own, paths, hs)
            who = holder(hs)
            tail = f"waited {_mmss(now - start)}, limit {wait} s ({source})"
            due = said is None or now - said >= BUSY_EVERY
            key = tuple((h.get("pid"), h.get("start")) for h in hs)
            if key != seen or due:
                if key != seen:  # the wait starts or the holder changed: the record first, then the graph
                    rid = rid or _new_id()
                    _put(_record(rid, "wait", "copy", [], me["tag"], me["task"], me["copy"], me["limit"],
                                 _waits(hs, paths[0])))
                    seen = key
                cycle = _cycle(rid, me["tag"] or "?", [(h["pid"], h.get("start")) for h in hs if h.get("pid")])
                if cycle:
                    _drop(rid)
                    for f in files:
                        f.close()
                    print(f"{en('selfcheck.not-run')}: {timeout_what} — self-lock: {cycle}", flush=True)
                    sys.exit(2)
            if due:
                if said is not None:
                    refuse_self()
                print(f"{waiting} — holder: {who}; {tail}" if who else f"{waiting} — {tail}", flush=True)
                said = now
            if now > start + wait:
                _drop(rid)
                print(f"{en('selfcheck.not-run')}: {timeout_what} over {wait} s ({source})"
                      f"{' — holder: ' + who if who else ''}; a hung run? wait for it or stop it, then repeat", flush=True)
                sys.exit(2)
            time.sleep(POLL)
            got = take()
    _claim(got, line)
    for f in files:
        if f is not got:
            f.close()
    return held_by(got)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Machine queue of heavy runs.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("holders", help="live holders of the machine slots").add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    # first: false records are dropped before the listing; `--json` — their lines to stderr, stdout stays one JSON line
    waiting = [r for r in runs(note=sys.stderr if args.json else None) if r.get("state") == "wait"]
    hs = holders()
    if args.json:
        print(json.dumps([{**h, "state": "hold"} for h in hs] + waiting, ensure_ascii=False))
    else:
        rows = [f"{h['slot']}: {_describe(h)}" for h in hs]
        rows += [f"waiting: {_describe(r)}" + (f" — for pid {', '.join(str(p) for p, _ in _waits_for(r))}" if _waits_for(r) else "")
                 for r in waiting[:jdi_machine.SHOW_LIMIT]]
        if len(waiting) > jdi_machine.SHOW_LIMIT:
            rows.append(f"… {len(waiting) - jdi_machine.SHOW_LIMIT} more waiting runs")
        print("\n".join(rows) or f"no holders: {slot_count()} machine slot(s) free ({lock_dir()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
