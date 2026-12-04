#!/usr/bin/env python3
"""The write protocol of the backlog — one entry for the project form (`backlog.py`) and the form of any module of slot
`backlog.form` (contract 0.33): the repository lock, related rows before a new row, a snapshot of the form's files, the
form's checks after the write and a rollback on a finding that names the backlog file.

Not run on its own: `backlog.py add|extend|merge|close|epic|order` call it; the stop `backlog-hand-row` calls `hand_row`.
Errors: `Related` — candidates without a decision (exit 2); `WriteCheck` — a red check, files rolled back (exit 1);
`ValueError` — usage (exit 2); `LookupError` — no such row (exit 1).
"""
from __future__ import annotations

import fcntl
import os
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backlog  # noqa: E402 — the project form and the readers of rows

HUB = 5  # a file or a term in more open rows than this is a node: it relates nothing by itself
ROW_MAX = 2000  # characters of the essence + what to do: `refine` proposes «compress», a check of the form stops a new row
NO_WRITER = "the backlog form has no writer"


class Related(Exception):
    """Candidates `(id, why)` of a new text — the caller decides: `--merge`, `--new`, `--here`, `--to`."""

    def __init__(self, items: list[tuple[str, str]]):
        super().__init__(f"related rows: {len(items)}")
        self.items = items


class WriteCheck(Exception):
    """The first finding that names the backlog file; the files are rolled back."""

    def __init__(self, finding: str):
        super().__init__(finding)
        self.finding = finding


def form(project):
    """The module of slot `backlog.form` that gives rows for the project (with `insert`), else the project form."""
    project = Path(project)
    for f in backlog.readers(project, "backlog.form"):
        mod = backlog._reader(f)
        if not hasattr(mod, "rows") or mod.rows(project) is None:
            continue
        if not hasattr(mod, "insert"):
            raise ValueError(NO_WRITER)
        return mod
    return backlog


def _lock_path(project: Path) -> Path:
    try:
        r = subprocess.run(["git", "-C", str(project), "rev-parse", "--git-common-dir"], capture_output=True, text=True, timeout=10)
        out = r.stdout.strip()
        if r.returncode == 0 and out:
            d = Path(out)
            return (d if d.is_absolute() else project / d).resolve() / "jdi-backlog.lock"
    except (OSError, subprocess.SubprocessError):
        pass
    return project / ".jdi" / "tmp" / "backlog.lock"


@contextmanager
def lock(project):
    """Exclusive lock of the repository (all its worktrees) for one write command; outside git — in the project."""
    path = _lock_path(Path(project).resolve())
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def candidates(rows, files, words, skip=()) -> list[tuple[str, str]]:
    """Open rows related to a new text by the node rule: a shared file or term named in at most `HUB` open rows; a shared
    node file counts with any shared term. A folder or a module is not a candidate here (`refine`). The epic — in «why»."""
    live = [r for r in rows if r.get("open", True) and r["id"] not in skip]
    terms_of = {r["id"]: {t.casefold() for t in backlog.terms(r.get("text") or "")} for r in live}
    file_n = Counter(p for r in live for p in set(r.get("where") or []))
    term_n = Counter(t for ts in terms_of.values() for t in ts)
    want = {w.casefold() for w in words}
    out = []
    for r in live:
        shared_f = [p for p in dict.fromkeys(r.get("where") or []) if any((w := backlog._why(f, p)) and w[0] == 0 for f in files)]
        shared_t = sorted(want & terms_of[r["id"]])
        free_f = [p for p in shared_f if file_n[p] <= HUB]
        free_t = [t for t in shared_t if term_n[t] <= HUB]
        if free_f:
            rank, why = 0, f"file {free_f[0]}"
        elif free_t:
            rank, why = 1, f"word «{free_t[0]}»"
        elif shared_f and shared_t:
            rank, why = 2, f"file {shared_f[0]} and word «{shared_t[0]}»"
        else:
            continue
        batch = r.get("batch") or ""
        out.append((rank, r["id"], why + (f"; epic {batch}" if batch and batch != r["id"] else "")))
    return [(rid, why) for _, rid, why in sorted(out, key=lambda x: x[0])]


def _put(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _run(project: Path, cmds: list[list[str]], named: str) -> str | None:
    def one(cmd):
        try:
            r = subprocess.run(cmd, cwd=project, capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.SubprocessError):
            return None
        if r.returncode == 0:
            return None
        return next((ln.strip() for ln in (r.stdout + "\n" + r.stderr).splitlines() if named and named in ln), None)
    with ThreadPoolExecutor(max_workers=max(1, len(cmds))) as pool:
        found = list(pool.map(one, cmds))
    return next((x for x in found if x), None)


def guarded(project, write):
    """Snapshot of the form's files → `write()` → the form's checks in parallel → a finding naming the backlog file rolls
    every file back (`WriteCheck`); a finding about other files is not ours. Called under `lock`."""
    project = Path(project)
    f = form(project)
    snap = {Path(p): (Path(p).read_bytes() if Path(p).is_file() else None) for p in f.files(project)}

    def back():
        for p, data in snap.items():
            if data is None:
                p.unlink(missing_ok=True)
            elif not p.is_file() or p.read_bytes() != data:
                _put(p, data)
    try:
        out = write()
    except BaseException:
        back()
        raise
    cmds, named = f.checks(project)
    finding = _run(project, cmds, named) if cmds else None
    if finding:
        back()
        raise WriteCheck(finding)
    return out


def _rows(project, f) -> list[dict]:
    return f.rows(project) or []


def _need(rows, rid: str) -> dict:
    r = next((x for x in rows if x["id"] == rid), None)
    if r is None:
        raise LookupError(f"no row {rid}")
    return r


def _day() -> str:
    return date.today().isoformat()


def _files_of(text: str, where=None) -> list[str]:
    return list(dict.fromkeys([*backlog.where_list(where), *backlog.paths(text)]))


def add(project, fields, place, merge=None, new=None) -> tuple[str, bool]:
    """(id, merged). A repeat — an open row with the same source and title (optional form function `same`) — its id,
    nothing written, before any other check. Candidates without `merge`/`new` — `Related`, nothing written. `merge` — the
    text goes into that row; `new` — the reason goes into the source of the new row."""
    project = Path(project)
    if merge and new:
        raise ValueError("--merge and --new exclude each other")
    f = form(project)
    if fields.get("type") not in getattr(f, "TYPES", ()):
        raise ValueError(f"--type {fields.get('type')}: one of {', '.join(getattr(f, 'TYPES', ()))}")
    text = backlog.compose(fields)
    if not " ".join(str(fields.get("title") or "").split()) or fields["title"].strip() == backlog.EMPTY:
        raise ValueError("--title: empty")
    with lock(project):
        rows = _rows(project, f)
        repeat = f.same(project, fields) if hasattr(f, "same") else None
        if repeat:
            return repeat, False
        if merge:
            _need(rows, merge)
            guarded(project, lambda: f.append(project, merge, text, _day()))
            return merge, True
        found = candidates(rows, _files_of(text, fields.get("where")), backlog.terms(text))
        if found and not new:
            raise Related(found)
        fields = dict(fields)
        if found:
            why = f"{backlog.NOT_DUP} {', '.join(i for i, _ in found[:3])}: {' '.join(new.split())}"
            fields["source"] = f"{fields['source']}; {why}" if fields.get("source") else why
        return guarded(project, lambda: f.insert(project, fields, place)), False


def extend(project, rid, text, here=None, to=None) -> str:
    """Appends the text to the row (`to` — to that row). Candidates outside the epic of the row — `Related` unless
    `here` (a reason) or `to` says where."""
    project = Path(project)
    if here and to:
        raise ValueError("--here and --to exclude each other")
    f = form(project)
    text = " ".join(str(text).split())
    if not text:
        raise ValueError("--text: empty")
    with lock(project):
        rows = _rows(project, f)
        own = _need(rows, rid)
        target = _need(rows, to)["id"] if to else rid
        if not to and not here:
            batch = own.get("batch") or ""
            found = [(i, w) for i, w in candidates(rows, _files_of(text), backlog.terms(text), skip=(rid,))
                     if not batch or next((r.get("batch") for r in rows if r["id"] == i), "") != batch]
            if found:
                raise Related(found)
        guarded(project, lambda: f.append(project, target, text, _day()))
    return target


def merge(project, src, dst) -> None:
    project = Path(project)
    if src == dst:
        raise ValueError("merge: the row into itself")
    f = form(project)
    with lock(project):
        rows = _rows(project, f)
        _need(rows, src)
        _need(rows, dst)
        guarded(project, lambda: f.merge(project, src, dst, _day()))


def close(project, rid, key, why="", where="") -> None:
    project = Path(project)
    f = form(project)
    with lock(project):
        _need(_rows(project, f), rid)
        guarded(project, lambda: f.close(project, rid, key, _day(), why, where or key))


def epic(project, name, ids, after=None, move=False) -> list[str]:
    project = Path(project)
    f = form(project)
    with lock(project):
        return guarded(project, lambda: f.epic(project, name, list(ids), after, move))


def place(project, rid, epic=None, after=None, move=False) -> list[str]:
    """The text of the epics the move left without an open row and the form cut out (a form without epics — none)."""
    project = Path(project)
    f = form(project)
    with lock(project):
        _need(_rows(project, f), rid)
        return guarded(project, lambda: f.place(project, rid, epic, after, move)) or []


def hand_row(project, items) -> str | None:
    """Stop `backlog-hand-row`: an edit of the backlog file that brings a row id the file does not have — a row by hand."""
    project = Path(project).resolve()
    try:
        f = form(project)
        own = Path(f.files(project)[0]).resolve()
    except (ValueError, IndexError, OSError):
        return None  # a form without a writer: nothing to guard
    texts = []
    seen = False
    for kind, field, value in items:
        if kind != "Edit":
            continue
        if field == "path":
            p = Path(value)
            seen = seen or (p if p.is_absolute() else project / p).resolve() == own
        elif field == "text":
            head, _, body = value.partition("\n")
            q = Path(head)
            if (q if q.is_absolute() else project / q).resolve() == own:
                texts.append(body)
    if not seen:
        return None
    if not texts:
        return "a write to the backlog with no visible text: rows — only `backlog.py add` and `extend`"
    have = set(re.findall(f.ROW_ID, own.read_text(encoding="utf-8") if own.is_file() else "", re.M))
    new = sorted({i for t in texts for i in re.findall(f.ROW_ID, t, re.M)} - have)
    if new:
        return f"a new backlog row ({', '.join(new)}) by hand — only `backlog.py add` (it checks related rows) and `extend`"
    return None
