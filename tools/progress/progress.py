#!/usr/bin/env python3
"""Progress of a long run of parts — one entry point for every consumer (checks, full self-check, audits, project runs).

One line per finished part: `[N/M] <label> — <m:ss> elapsed, ~<k> min left` (` FAILED` when the part failed); the estimate
is the sum of the median durations of the parts left, from this machine's cache of past runs; no history — the counter
without an estimate. A part running past `max(2 × median, median + 120 s)` — one `slow: …` line per part (`tick`; `slow_tick` — the one daemon thread that calls it every `DF_PROGRESS_TICK` s, default 30).
A terminal (`out` is a tty) also gets a status line of the running part; elsewhere (a log, an agent's output) — only the
lines. `finish` returns the summary line for the caller to print and writes the durations of the green parts to the cache.

Cache: `<DF_PROGRESS_DIR or ~/.cache/jdi/progress>/<kind>.json` — `{label: [the last 5 durations, s]}`; written through a
temporary file and `os.replace`. No network.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import statistics
import sys
import tempfile
import threading
import time
from pathlib import Path

KEEP = 5  # durations kept per part
SLOW_X, SLOW_PAD = 2, 120  # a part is slow past max(SLOW_X × median, median + SLOW_PAD s)
now = time.monotonic  # the clock; a proof replaces it


def cache_file(kind: str) -> Path:
    base = os.environ.get("DF_PROGRESS_DIR") or str(Path.home() / ".cache" / "jdi" / "progress")
    return Path(base) / f"{kind}.json"


def read_cache(kind: str) -> dict[str, list[float]]:
    try:
        data = json.loads(cache_file(kind).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: [float(x) for x in v if isinstance(x, (int, float))] for k, v in data.items() if isinstance(v, list)}


def clock(seconds: float) -> str:
    s = int(max(seconds, 0))
    return f"{s // 60}:{s % 60:02d}"


def minutes(seconds: float) -> str:
    m = seconds / 60
    return f"{m:.1f}" if m < 10 else f"{m:.0f}"


def tail(text: str, n: int = 15) -> str:
    """The last `n` lines of a failed part's output."""
    return "\n".join(text.rstrip("\n").splitlines()[-n:])


def slow_tick(prog) -> threading.Event:
    """The one slow-part ticker: a daemon thread calling `prog.tick()` every DF_PROGRESS_TICK seconds (30) while parts run;
    `.set()` on the returned event stops it."""
    stop = threading.Event()
    try:
        every = float(os.environ.get("DF_PROGRESS_TICK") or 30)
    except ValueError:
        every = 30.0

    def loop():
        while not stop.wait(every):
            prog.tick()
    threading.Thread(target=loop, daemon=True).start()
    return stop


class Progress:
    def __init__(self, kind: str, labels: list[str], out=sys.stdout):
        self.kind, self.labels, self.out = kind, list(labels), out
        self.tty = bool(getattr(out, "isatty", lambda: False)())
        self.history = read_cache(kind)
        self.t0 = now()
        self.running: dict[str, float] = {}
        self.finished: dict[str, tuple[int, float]] = {}
        self.warned: set[str] = set()
        self.lock = threading.Lock()  # `running`: the main thread starts/ends parts, the ticker thread reads it

    def median(self, label: str) -> float | None:
        past = self.history.get(label)
        return statistics.median(past) if past else None

    def left(self) -> float | None:
        """Seconds left by the medians of the parts not finished; None — no history for any of them."""
        rest = [x for x in self.labels if x not in self.finished]
        if not rest:
            return 0.0 if self.history else None
        known = [(x, self.median(x)) for x in rest]
        if not any(m is not None for _, m in known):
            return None
        t = now()
        return sum(max(m - (t - self.running[x] if x in self.running else 0), 0) for x, m in known if m is not None)

    def status(self, text: str) -> None:
        cols = shutil.get_terminal_size((100, 20)).columns
        self.out.write("\r" + text[:cols - 1].ljust(cols - 1) + ("\r" if not text else ""))
        self.out.flush()

    def line(self, text: str) -> None:
        if self.tty:
            self.status("")
        print(text, file=self.out, flush=True)

    def start(self, label: str) -> None:
        with self.lock:
            self.running[label] = now()
        if self.tty:
            total = max(len(self.labels), len(self.finished) + 1)
            self.status(f"[{len(self.finished) + 1}/{total}] {label} — {clock(now() - self.t0)} elapsed")

    def done(self, label: str, code: int, seconds: float) -> None:
        with self.lock:
            self.running.pop(label, None)
        self.finished[label] = (code, seconds)
        if label not in self.labels:
            self.labels.append(label)
        rest = self.left()
        est = f", ~{math.ceil(rest / 60)} min left" if rest is not None else ""
        self.line(f"[{len(self.finished)}/{len(self.labels)}] {label} — {clock(now() - self.t0)} elapsed{est}"
                  + (" FAILED" if code else ""))

    def tick(self) -> None:
        t = now()
        with self.lock:
            running = list(self.running.items())
        for label, since in running:
            m = self.median(label)
            if label in self.warned or m is None or t - since <= max(SLOW_X * m, m + SLOW_PAD):
                continue
            self.warned.add(label)
            self.line(f"slow: {label} — {minutes(t - since)} min, usual {minutes(m)} min")

    def finish(self) -> str:
        """The summary line (the caller prints it); the green parts' durations go to the cache, the last 5 per part."""
        summary = f"done {len(self.finished)} parts in {clock(now() - self.t0)}"
        green = {k: s for k, (code, s) in self.finished.items() if code == 0}
        if green:
            self.save(green)
        return summary

    def save(self, green: dict[str, float]) -> None:
        data = read_cache(self.kind)  # re-read: another run may have written since the start
        for label, seconds in green.items():
            data[label] = (data.get(label, []) + [round(seconds, 2)])[-KEEP:]
        path, tmp = cache_file(self.kind), None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{self.kind}-", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, path)
        except OSError as e:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
            print(f"progress cache not written: {path}: {e}", file=sys.stderr)
