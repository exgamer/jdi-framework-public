#!/usr/bin/env python3
"""Processes of the machine: start time, liveness, ancestors — one source for the cleanup and the queue.

  started(pid)          the start (epoch seconds, one-second step): `ps`, else `/proc`; unknown — None
  alive(pid)            False only on ESRCH; a process of another user (EPERM) is alive
  same(pid, start)      True — alive and started within START_SLACK_S of `start`; False — dead or another start (a reused
                        pid); None — cannot tell (no start, Windows, `ps` failed)
  ancestors(pid, limit) the process first, then its parents up to 1; one process table per call
  table()               pid -> (ppid, start) of every process: one `ps` call, else `/proc`; {} — unknown
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

START_SLACK_S = 2  # `ps -o lstart` has a one-second step
_LSTART = "%a %b %d %H:%M:%S %Y"
_ENV = {"LC_ALL": "C"}
_PROC = "/proc"


def _ps(args: list) -> str | None:
    try:
        r = subprocess.run(["ps", *args], capture_output=True, text=True, timeout=5, env={**os.environ, **_ENV})
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 or r.stdout.strip() else None


def _lstart(text: str) -> float | None:
    try:
        return time.mktime(time.strptime(" ".join(text.split()), _LSTART))
    except (ValueError, OverflowError):
        return None


def started(pid: int) -> float | None:
    """The process start (epoch seconds, one-second step) — `ps -o lstart=`; unknown — None."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    if sys.platform == "win32" or pid <= 0:
        return None
    out = _ps(["-o", "lstart=", "-p", str(pid)])
    if out and out.strip():
        return _lstart(out.strip())
    clock = _proc_clock()  # no `ps` (Linux without procps)
    row = _proc_row(pid, clock) if clock else None
    return row[1] if row else None


def alive(pid: int) -> bool:
    """False on ESRCH (no such process); True otherwise, including EPERM and when it cannot be told (Windows)."""
    if sys.platform == "win32" or not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def same(pid: int, start: float | None) -> bool | None:
    """True — `pid` is alive and started within START_SLACK_S of `start`; False — dead or another start; None — unknown."""
    if sys.platform == "win32" or not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None
    if not alive(pid):
        return False
    if not isinstance(start, (int, float)) or isinstance(start, bool) or start <= 0:
        return None
    now = started(pid)
    if now is None:
        return None
    return abs(now - float(start)) <= START_SLACK_S


def _table_ps() -> dict:
    out = _ps(["-axo", "pid=,ppid=,lstart="])
    rows: dict = {}
    for line in (out or "").splitlines():
        parts = line.split(None, 2)
        if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
            continue
        rows[int(parts[0])] = (int(parts[1]), _lstart(parts[2]) if len(parts) > 2 else None)
    return rows


def _proc_clock() -> tuple | None:
    """(btime, clock ticks per second) from `_PROC`; None — no `/proc`."""
    try:
        btime = 0.0
        with open(f"{_PROC}/stat", encoding="utf-8") as f:
            for line in f:
                if line.startswith("btime "):
                    btime = float(line.split()[1])
        return btime, os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, AttributeError):
        return None


def _proc_row(n, clock: tuple) -> tuple | None:
    """(ppid, start) of process `n` from `_PROC/<n>/stat`; None — unreadable. One parsing for `table()` and `started()`."""
    btime, tick = clock
    try:
        with open(f"{_PROC}/{n}/stat", encoding="utf-8") as f:
            data = f.read()
        tail = data[data.rindex(")") + 2:].split()  # after the command name, which may hold spaces
        return int(tail[1]), btime + int(tail[19]) / tick if btime else None
    except (OSError, ValueError, IndexError):
        return None


def _table_proc() -> dict:
    clock = _proc_clock()
    if clock is None:
        return {}
    try:
        names = [n for n in os.listdir(_PROC) if n.isdigit()]
    except OSError:
        return {}
    rows: dict = {}
    for n in names:
        row = _proc_row(n, clock)
        if row:
            rows[int(n)] = row
    return rows


def table() -> dict:
    """pid -> (ppid, start) of every process; one call. {} — cannot tell (Windows, no `ps`, no `/proc`)."""
    if sys.platform == "win32":
        return {}
    return _table_ps() or _table_proc()


def ancestors(pid: int | None = None, limit: int = 100) -> list:
    """`pid` (default: this process), then its parents up to 1, at most `limit`; a broken or cyclic chain stops."""
    first = int(os.getpid() if pid is None else pid)
    rows = table()
    out, seen = [first], {first}
    while len(out) < limit:
        row = rows.get(out[-1])
        if not row or row[0] <= 0 or row[0] in seen:
            break
        out.append(row[0])
        seen.add(row[0])
    return out
