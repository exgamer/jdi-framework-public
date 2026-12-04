#!/usr/bin/env python3
"""Regular backlog refinement — what to tidy in the open rows; read-only, it proposes and the user says «yes».

`refine(project)` — items `{group, ids, why, action}`, groups in this order:
  b  duplicates: two rows with a shared file and a shared term, both named in at most `HUB` rows   → merge
  a  rows on a shared file (a node of more than `HUB` rows excluded) that are not in one epic       → into the epic
  c  an open row above [INFO] that the order paragraph does not name (a form that keeps one)        → place it
  d  an epic of one row or none, or naming an id without a row                                      → dissolve / drop the id
  e  a path of «where» that does not exist (without `:line`)                                         → close or fix the row
  f  a row longer than `write.ROW_MAX`                                                              → compress
`unrefined(project)` — `(rows after the mark, its date or "never")` when more than `UNREFINED`: the start signal.
`done(project)` — the mark of the refinement (`form.mark_refined`) under the repository lock, with the form's checks.
The rows — the first module of slot `backlog.form` that gives them, else the project form (`backlog.py`); the epics, the
mark and the order paragraph — through the form (`epics`, `refined`, `mark_refined`, `order`). `backlog.py refine` prints.
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lang"))
import backlog  # noqa: E402 — the project form, the path and term readers
import write  # noqa: E402 — `HUB`, the lock, the guarded write
from terms import is_term  # noqa: E402

UNREFINED = 10  # rows added after the last refinement that raise the start signal
GROUPS = "bacdef"  # the order of the groups
NOT_A_PATH = re.compile(r"[<>{}*$~]|^/|^https?:")
NUMBER = re.compile(r"^([A-Za-z]+)-?(\d+)$")


def _form(project: Path):
    """The module of slot `backlog.form` that gives rows for the project, else the project form."""
    for f in backlog.readers(project, "backlog.form"):
        mod = backlog._reader(f)
        if hasattr(mod, "rows") and mod.rows(project) is not None:
            return mod
    return backlog


def _item(group: str, ids: list[str], why: str, action: str) -> dict:
    return {"group": group, "ids": ids, "why": why, "action": action}


def _order(form, project: Path) -> dict | None:
    """`{named, closed, owner}` of the order paragraph — the optional form function `order` (slot `backlog.form`); a form
    without it or without the paragraph — None."""
    return form.order(project) if hasattr(form, "order") else None


def _duplicates(live: list[dict], terms_of: dict, file_n: Counter, term_n: Counter) -> list[dict]:
    by_file: dict[str, list[dict]] = {}
    for r in live:
        for p in dict.fromkeys(r.get("where") or []):
            if 2 <= file_n[p] <= write.HUB:
                by_file.setdefault(p, []).append(r)
    out, seen = [], set()
    for p, rs in by_file.items():
        for i, a in enumerate(rs):
            for b in rs[i + 1:]:
                pair = (a["id"], b["id"])
                shared = sorted(t for t in terms_of[a["id"]] & terms_of[b["id"]] if term_n[t] <= write.HUB)
                if shared and pair not in seen:
                    seen.add(pair)
                    out.append(_item("b", list(pair), f"shared file {p} and word «{shared[0]}»", f"merge {b['id']} into {a['id']}"))
    return out


def _shared_file(live: list[dict], file_n: Counter, skip: set) -> list[dict]:
    by_file: dict[str, list[dict]] = {}
    for r in live:
        for p in dict.fromkeys(r.get("where") or []):
            if 2 <= file_n[p] <= write.HUB:
                by_file.setdefault(p, []).append(r)
    into: dict[str, dict[str, str]] = {}
    out = []
    for p, rs in by_file.items():
        batches = [r.get("batch") or "" for r in rs]
        if len(set(batches)) == 1 and batches[0]:
            continue
        movers = [r["id"] for r in rs if not (r.get("batch") or "") and r["id"] not in skip]
        named = Counter(b for b in batches if b)
        if named:
            for rid in movers:
                into.setdefault(named.most_common(1)[0][0], {}).setdefault(rid, p)
        elif len(movers) >= 2:
            out.append(_item("a", movers, f"shared file {p}", "into one epic"))
    for epic, ids in into.items():
        out.append(_item("a", list(ids), f"shared file {next(iter(ids.values()))}", f"into epic {epic}"))
    return out


def _unplaced(live: list[dict], order) -> list[dict]:
    if order is None:
        return []
    named = order["named"]
    ids = [r["id"] for r in live if not is_term(r.get("level") or "", "level.info") and r["id"] not in named]
    return [_item("c", [rid], "above [INFO], not named in the order", "place it in the order") for rid in ids]


def _epics(form, project: Path, have: set[str], order) -> list[dict]:
    out, ghosts_in = [], set()
    if order is not None:
        gone = order["closed"]
        by_epic: dict[str, list[str]] = {}
        for rid, epic in order["owner"].items():
            if rid not in have and rid not in gone:
                by_epic.setdefault(epic, []).append(rid)
        for epic, ids in by_epic.items():
            ghosts_in.add(epic)
            out.append(_item("d", ids, f"epic {epic} names an id with no row", "drop the id"))
    for name, ids in (form.epics(project) if hasattr(form, "epics") else {}).items():
        if name in ghosts_in or len(ids) > 1:
            continue
        out.append(_item("d", ids, f"epic {name}: " + ("one row" if ids else "no rows"),
                         "dissolve the epic" if ids else "drop the epic"))
    return out


def _missing(live: list[dict], project: Path) -> list[dict]:
    out = []
    for r in live:
        gone = [p for p in dict.fromkeys(r.get("where") or [])
                if "/" in p.strip("/") and not NOT_A_PATH.search(p) and not (project / p).exists()]
        if gone:
            out.append(_item("e", [r["id"]], f"no path {gone[0]}" + (f" (+{len(gone) - 1})" if len(gone) > 1 else ""),
                             "close or fix the row"))
    return out


def _long(live: list[dict]) -> list[dict]:
    return [_item("f", [r["id"]], f"{len(r.get('text') or '')} signs, limit {write.ROW_MAX}", "compress")
            for r in live if len(r.get("text") or "") > write.ROW_MAX]


def refine(project) -> list[dict]:
    """The proposals of the refinement — see the module text. Nothing is written."""
    project = Path(project)
    form = _form(project)
    rows = form.rows(project)
    if rows is None:
        return []
    live = [r for r in rows if r.get("open", True)]
    terms_of = {r["id"]: {t.casefold() for t in backlog.terms(r.get("text") or "")} for r in live}
    file_n = Counter(p for r in live for p in set(r.get("where") or []))
    term_n = Counter(t for ts in terms_of.values() for t in ts)
    order = _order(form, project)
    dups = _duplicates(live, terms_of, file_n, term_n)
    merged = {i for d in dups for i in d["ids"]}
    parts = {"b": dups, "a": _shared_file(live, file_n, merged), "c": _unplaced(live, order),
             "d": _epics(form, project, {r["id"] for r in rows}, order), "e": _missing(live, project), "f": _long(live)}
    return [item for g in GROUPS for item in parts[g]]


def unrefined(project) -> tuple[int, str] | None:
    """`(open rows numbered above the mark, the mark's date or "never")` when more than `UNREFINED`; else None."""
    project = Path(project)
    form = _form(project)
    rows = form.rows(project)
    if rows is None or not hasattr(form, "refined"):
        return None
    day, top = form.refined(project) or ("never", {})
    count = 0
    for r in rows:
        m = NUMBER.match(r["id"])
        if r.get("open", True) and m and int(m.group(2)) > top.get(m.group(1), 0):
            count += 1
    return (count, day) if count > UNREFINED else None


def done(project) -> str:
    """Writes the mark of the refinement (the date and the highest numbers) — the only writer of it; the text of the mark."""
    project = Path(project)
    try:
        form = write.form(project)
    except ValueError as e:
        raise LookupError(str(e)) from e
    if not hasattr(form, "mark_refined") or form.rows(project) is None:
        raise LookupError(write.NO_WRITER)
    with write.lock(project):
        write.guarded(project, lambda: form.mark_refined(project, date.today().isoformat()))
    day, top = form.refined(project) or ("", {})
    return f"{day} (" + ", ".join(f"{p} {n}" for p, n in sorted(top.items())) + ")"
