#!/usr/bin/env python3
"""Project backlog — one queue of work between tasks in any direction: `docs/backlog.md` (core/principles.md#backlog).

  backlog.py add <project> --type task|debt|risk --title T [--level L] [--source S] [--part-of B1] [--depends B2,B3]
                 [--before B4 | --after B4]                       — a row in its place by the order rule; prints the id
  backlog.py list <project> [--grep WORDS] [--all] [--limit N]    — open rows in order (`--all` — every status;
                                                                    `--grep` — a row with any of the words, case-insensitive)
  backlog.py set <project> <id> [--status open|taken|done|dropped] [--task KEY] [--why TEXT] [--tracker KEY]
  backlog.py import <project> <file> [--dry-run]                  — rows of a result file through slot `backlog.source`
  backlog.py show <project> <id>… --json                          — rows as JSON (a tracker module reads them)

The file is written only by this module (roles do not edit the table): one writer, one reader — `load`, `save`, `add`,
`update`; other tools import them. Schema — `COLUMNS`, one row per item, order of rows = priority (top first):
- `ID` — `B<n>`, never reused; `Type` — `task` (work to do), `debt` (a known defect or shortcut: found outside the
  change, an audit finding), `risk` (may happen: a dependency, a limit, an assumption); `Level` — `[SECURITY]`, `[ERROR]`,
  `[WARNING]`, `[INFO]` or `—` (a task without a level);
- `Part of` — the parent row (an epic); `Depends on` — ids that go first; `Source` — where it came from: a task key,
  `<key>/T1` (a row of that task's result file), `audit`, `user`;
- `Tracker` — the tracker issue key once published (`tracker.publish`); `Status` — `open`, `taken <key>`, `done <key>`,
  `dropped: <why>`; `Date` — the day it was added.
Order (core/principles.md «Shared before specific»): a new row goes after the rows it depends on and its parent, before
the first open row of a lower level ([SECURITY] > [ERROR] > [WARNING] > `—` > [INFO]); `--before`/`--after` — the place
the user named (never above its dependencies). A row of the same source and title already open or taken — not added
again, its id is printed. Import — each module filling slot `backlog.source` gives a reader (`rows(path) -> list[dict]`
with keys `id`, `type`, `title`, `level`, `part_of`, `depends`: the file's own ids) and says None for a file not of its
forms; the file's ids are mapped to backlog ids, the source is `<task key>/<id>`: a row of that source (any status) is
the same item — its title and level follow the file, no second row.
Exit: 0 — done; 1 — no such row, nothing imported; 2 — usage.
"""
from __future__ import annotations

import argparse
import fcntl
import os
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))

COLUMNS = ("ID", "Type", "Level", "Title", "Part of", "Depends on", "Source", "Tracker", "Status", "Date")
KEYS = ("id", "type", "level", "title", "part_of", "depends", "source", "tracker", "status", "date")
TYPES = ("task", "debt", "risk")
LEVELS = ("[SECURITY]", "[ERROR]", "[WARNING]", "—", "[INFO]")  # the order rank, top first
STATUS = re.compile(r"^(open|taken \S+|done \S+|dropped: .+)$")
HEADER = ("# Backlog\n\nOne queue of the project's work between tasks. Written only by "
          "`.jdi/framework/tools/backlog/backlog.py` — do not edit the table by hand; order of rows = priority.\n\n")
EMPTY = "—"
LIMIT = 20  # rows `list` prints by default


def path_of(project: Path) -> Path:
    return project / "docs" / "backlog.md"


def _cell(v) -> str:
    v = ", ".join(v) if isinstance(v, list) else " ".join(str(v or "").split())  # \r, \n — one line
    return v.replace("|", "\\|") or EMPTY


def _split(line: str) -> list[str]:
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def load(project: Path) -> list[dict]:
    """Rows of the backlog in order; no file — []."""
    p = path_of(project)
    if not p.is_file():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not re.match(r"^\|\s*B\d+\s*\|", ln):
            continue
        c = _split(ln) + [EMPTY] * len(KEYS)
        r = dict(zip(KEYS, c[:len(KEYS)]))
        r = {k: ("" if v == EMPTY else v) for k, v in r.items()}
        r["depends"] = re.findall(r"B\d+", r["depends"])
        out.append(r)
    return out


def save(project: Path, rows: list[dict]) -> None:
    p = path_of(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    lines += ["| " + " | ".join(_cell(r.get(k)) for k in KEYS) + " |" for r in rows]
    tmp = p.with_name(p.name + ".tmp")  # a reader without the lock never sees a half-written file
    tmp.write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, p)


class Locked:
    """The backlog under an exclusive lock: parallel tasks append without losing rows."""

    def __init__(self, project: Path):
        self.project = project

    def __enter__(self):
        lock = self.project / ".jdi" / "tmp" / "backlog.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        self.fh = lock.open("w")
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        return load(self.project)

    def __exit__(self, *exc):
        fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


def _rank(r: dict) -> int:
    lv = r.get("level") or "—"
    return LEVELS.index(lv) if lv in LEVELS else LEVELS.index("—")


def _is_open(r: dict) -> bool:
    return (r.get("status") or "open") == "open"


def _place(rows: list[dict], new: dict, before: str | None, after: str | None) -> int:
    ids = [r["id"] for r in rows]
    floor = max([ids.index(d) + 1 for d in new["depends"] + [new.get("part_of") or ""] if d in ids] or [0])
    if before or after:
        anchor = before or after
        if anchor not in ids:
            raise LookupError(f"no row {anchor}")
        return max(floor, ids.index(anchor) + (1 if after else 0))
    rank = _rank(new)
    at = next((i for i, r in enumerate(rows) if i >= floor and _is_open(r) and _rank(r) > rank), len(rows))
    return max(floor, at)


def level_of(v: str | None) -> str:
    if not v:
        return ""
    lv = "[" + v.strip("[] ").upper() + "]"
    if lv not in LEVELS:
        raise ValueError(f"level {v}: one of {', '.join(x for x in LEVELS if x != '—')}")
    return lv


def add(project: Path, type_: str, title: str, level: str = "", source: str = "", part_of: str = "",
        depends=(), before: str | None = None, after: str | None = None) -> tuple[str, bool]:
    """(id, created): a row in its place; the same source and title already open or taken — its id, not created."""
    if type_ not in TYPES:
        raise ValueError(f"type {type_}: one of {', '.join(TYPES)}")
    level = level_of(level)
    title = " ".join(title.split())
    if not title or title == EMPTY:
        raise ValueError("--title: empty")
    with Locked(project) as rows:
        same = next((r for r in rows if r["source"] == source and r["title"].casefold() == title.strip().casefold()
                     and not r["status"].startswith(("done", "dropped"))), None)
        if same:
            return same["id"], False
        ids = {r["id"] for r in rows}
        for d in [*depends, part_of]:
            if d and d not in ids:
                raise LookupError(f"no row {d}")
        nid = f"B{max([int(r['id'][1:]) for r in rows] or [0]) + 1}"
        new = {"id": nid, "type": type_, "level": level, "title": title.strip(), "part_of": part_of,
               "depends": list(depends), "source": source, "tracker": "", "status": "open", "date": date.today().isoformat()}
        rows.insert(_place(rows, new, before, after), new)
        save(project, rows)
    return nid, True


def update(project: Path, rid: str, **fields) -> dict:
    """Fields of one row (`status`, `tracker`, `title`…); the status is checked against its form."""
    with Locked(project) as rows:
        r = next((x for x in rows if x["id"] == rid), None)
        if r is None:
            raise LookupError(f"no row {rid}")
        if "status" in fields and not STATUS.match(fields["status"]):
            raise ValueError(f"status «{fields['status']}»: open | taken <key> | done <key> | dropped: <why>")
        r.update({k: v for k, v in fields.items() if v is not None})
        save(project, rows)
        return r


def readers(project: Path) -> list[Path]:
    """Readers of slot `backlog.source` of the project's modules and their chains, each once."""
    from manifest import chain, manifests, project_modules  # noqa: PLC0415
    allm = manifests()
    names, _ = project_modules(project, allm)
    out = []
    for n in names:
        try:
            ch = chain(n, allm)
        except ValueError:
            continue
        for m in ch:
            v = allm[m].get("slots", {}).get("backlog.source")
            for x in (v if isinstance(v, list) else [v] if v else []):
                f = Path(allm[m]["_dir"]) / x
                if f.is_file() and f not in out:
                    out.append(f)
    return out


def parse_source(project: Path, file: Path) -> list[dict] | None:
    """Items of a result file by the first reader that knows its form; none — None."""
    for f in readers(project):
        spec = importlib.util.spec_from_file_location(f"backlog_source_{abs(hash(f))}", f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        items = mod.rows(file)
        if items is not None:
            return items
    return None


def import_file(project: Path, file: Path, dry: bool = False) -> list[tuple[str, str, bool]] | None:
    """[(file id, backlog id, created)] — the file's items as rows, ids and links mapped; not a known form — None."""
    items = parse_source(project, file)
    if items is None:
        return None
    key = file.resolve().parent.name
    known = {r["source"]: r for r in load(project) if r["source"]}
    mapped, out = {}, []
    for it in items:
        src = f"{key}/{it['id']}"
        old = known.get(src)
        if old or dry:
            rid = old["id"] if old else "new"
            if old and not dry:
                title, level = " ".join(it["title"].split()), level_of(it.get("level", ""))
                if (title, level) != (old["title"], old["level"]):
                    update(project, rid, title=title, level=level)  # the item renamed in its file — the same row
            out.append((it["id"], rid, not old))
            mapped[it["id"]] = rid
            continue
        deps = [mapped[d] for d in it.get("depends", []) if mapped.get(d, "").startswith("B")]
        part = mapped.get(it.get("part_of") or "", "")
        rid, made = add(project, it.get("type", "task"), it["title"], it.get("level", ""), src, part, deps)
        mapped[it["id"]] = rid
        out.append((it["id"], rid, made))
    return out


def brief(r: dict) -> str:
    extra = [x for x in (f"part of {r['part_of']}" if r["part_of"] else "", "after " + ", ".join(r["depends"]) if r["depends"] else "",
                         r["tracker"], r["source"]) if x]
    return f"{r['id']} {r['type']} {r['level'] or '—'} {r['title']}" + (f" ({'; '.join(extra)})" if extra else "") + \
        ("" if _is_open(r) else f" — {r['status']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False, description="Project backlog docs/backlog.md — the only writer.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a_ = sub.add_parser("add", allow_abbrev=False)
    a_.add_argument("project")
    a_.add_argument("--type", required=True, choices=TYPES)
    a_.add_argument("--title", required=True)
    a_.add_argument("--level")
    a_.add_argument("--source", default="")
    a_.add_argument("--part-of", default="")
    a_.add_argument("--depends", default="")
    g = a_.add_mutually_exclusive_group()
    g.add_argument("--before")
    g.add_argument("--after")
    ls = sub.add_parser("list", allow_abbrev=False)
    ls.add_argument("project")
    ls.add_argument("--grep")
    ls.add_argument("--all", action="store_true")
    ls.add_argument("--limit", type=int, default=LIMIT)
    st = sub.add_parser("set", allow_abbrev=False)
    st.add_argument("project")
    st.add_argument("id")
    st.add_argument("--status", choices=("open", "taken", "done", "dropped"))
    st.add_argument("--task")
    st.add_argument("--why")
    st.add_argument("--tracker")
    im = sub.add_parser("import", allow_abbrev=False)
    im.add_argument("project")
    im.add_argument("file")
    im.add_argument("--dry-run", action="store_true")
    sh = sub.add_parser("show", allow_abbrev=False)
    sh.add_argument("project")
    sh.add_argument("ids", nargs="+")
    sh.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    project = Path(a.project).resolve()
    try:
        if a.cmd == "add":
            deps = re.findall(r"B\d+", a.depends)
            rid, made = add(project, a.type, a.title, a.level or "", a.source, a.part_of, deps, a.before, a.after)
            print(f"{rid} {'added' if made else 'already in the backlog'}")
        elif a.cmd == "list":
            rows = [r for r in load(project) if a.all or _is_open(r)]
            if a.grep:
                words = [w.casefold() for w in a.grep.split() if w]
                rows = [r for r in rows if any(w in f"{r['title']} {r['source']}".casefold() for w in words)]
            for r in rows[:a.limit]:
                print(brief(r))
            if len(rows) > a.limit:
                print(f"… {len(rows) - a.limit} more (--limit)")
            if not rows:
                print("backlog: no rows" + (" for this filter" if a.grep else ""))
        elif a.cmd == "set":
            status = None
            if a.status in ("taken", "done"):
                if not a.task:
                    raise ValueError(f"--status {a.status}: --task KEY")
                status = f"{a.status} {a.task}"
            elif a.status == "dropped":
                if not a.why:
                    raise ValueError("--status dropped: --why TEXT")
                status = f"dropped: {a.why}"
            elif a.status == "open":
                status = "open"
            print(brief(update(project, a.id, status=status, tracker=a.tracker)))
        elif a.cmd == "import":
            res = import_file(project, Path(a.file), a.dry_run)
            if res is None:
                print(f"{a.file}: no reader of slot backlog.source knows this form", file=sys.stderr)
                return 1
            for fid, rid, made in res:
                print(f"{fid} → {rid}{'' if made else ' (already in the backlog)'}" if not a.dry_run else
                      f"{fid} → {'new row' if made else rid}")
        elif a.cmd == "show":
            rows = {r["id"]: r for r in load(project)}
            miss = [i for i in a.ids if i not in rows]
            if miss:
                raise LookupError("no row " + ", ".join(miss))
            out = [rows[i] for i in a.ids]
            print(json.dumps(out, ensure_ascii=False) if a.json else "\n".join(brief(r) for r in out))
    except LookupError as e:
        print(f"backlog: {e.args[0]}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"backlog: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
