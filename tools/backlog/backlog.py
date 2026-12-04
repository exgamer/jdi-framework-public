#!/usr/bin/env python3
"""Project backlog — one queue of work between tasks in any direction: `docs/backlog.md` (core/principles.md#backlog).

  backlog.py add <project> --type task|debt|risk --title T [--level L] [--source S] [--part-of B1] [--depends B2,B3]
                 [--before B4 | --after B4]                       — a row in its place by the order rule; prints the id
  backlog.py list <project> [--grep WORDS] [--all] [--limit N]    — open rows in order (`--all` — every status;
                                                                    `--grep` — a row with any of the words, case-insensitive)
  backlog.py set <project> <id> [--status open|taken|done|dropped] [--task KEY] [--why TEXT] [--tracker KEY]
  backlog.py import <project> <file> [--dry-run]                  — rows of a result file through slot `backlog.source`
  backlog.py show <project> <id>… --json                          — rows as JSON (a tracker module reads them)
  backlog.py match <project> [--files F…] [--id ID] [--words W…]  — related rows: a shared file, a file in the folder of
                                                                    another, a shared module, a word; `--id` — by its paths,
                                                                    only rows of its batch (task start: «take together?»)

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
Related rows (`match`, the «related:» line of `add`) — over `items`: the first module of slot `backlog.form` giving rows
(`rows(project) -> list[dict] | None`: `id`, `text`, `where` — paths, `batch` — a batch of its order or ""), else the open
rows of `docs/backlog.md` (paths — of the title). Paths of a text — `paths`: in backticks or with `/` and an extension,
`:line` dropped. A folder — at least two levels (`tools/guard/`); a module — `modules/<x>/`, `tools/<x>/`. The node rule
(`write.HUB`): a file, folder or module named in more than `HUB` open rows relates only with a shared backticked term.
Writing — `write.py` (one entry for every form): `add` checks the candidates first (a shared file or term, `HUB` rule) and
writes only with `--merge ID` (the text goes into that row) or `--new "WHY"` (WHY goes into the source); `extend`, `merge`,
`close`, `epic`, `order place` — under the repository lock, with the form's checks after the write and a rollback.
  backlog.py add <project> --type T --title T [--what W] [--where P] [--epic NAME | --before ID | --after ID]
                 [--merge ID | --new WHY]      (`--type` — `TYPES` of the form; the project form — as above)
  backlog.py extend <project> <id> --text T [--here WHY | --to ID]
  backlog.py merge <project> <from> <into>   |   backlog.py close <project> <id> --task KEY [--why T] [--where W]
  backlog.py epic <project> NAME --add ID… [--after EPIC|ID] [--move]   |   backlog.py order <project> place <id> (--epic NAME | --after ID) [--move]
  backlog.py refine <project> [--done]    — regular refinement (`refine.py`): proposals by group (duplicates, rows on a shared
                 file outside one epic, no place, bad epics, missing paths, long rows) — nothing is written; `--done` writes
                 the date of the refinement and the highest numbers (the mark `Refined:`; the signal counts rows after it)
The project form (this file): `ROW_ID`, `TYPES`, `rows`, `files`, `insert`, `append`, `merge`, `close`, `place`, `epic`,
`epics`, `refined`, `mark_refined`, `checks` — the contract of slot `backlog.form`; the writers take no lock of their own.
Exit: 0 — done; 1 — no such row, nothing imported, a check after the write is red (files rolled back); 2 — usage,
candidates without a decision, no place.
"""
from __future__ import annotations

import argparse
import os
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # `write` — the lock and the write protocol

COLUMNS = ("ID", "Type", "Level", "Title", "Part of", "Depends on", "Source", "Tracker", "Status", "Date")
KEYS = ("id", "type", "level", "title", "part_of", "depends", "source", "tracker", "status", "date")
TYPES = ("task", "debt", "risk")
LEVELS = ("[SECURITY]", "[ERROR]", "[WARNING]", "—", "[INFO]")  # the order rank, top first
STATUS = re.compile(r"^(open|taken \S+|done \S+|dropped: .+)$")
HEADER = ("# Backlog\n\nOne queue of the project's work between tasks. Written only by "
          "`.jdi/framework/tools/backlog/backlog.py` — do not edit the table by hand; order of rows = priority.\n\n")
EMPTY = "—"
LIMIT = 20  # rows `list` prints by default
ROW_ID = r"^\|\s*(B\d+)\s*\|"  # the id at the start of a table row (re.M), one group — slot `backlog.form`
REFINED = re.compile(r"^Refined: (\d{4}-\d\d-\d\d) \(to ([^)]*)\)[ \t]*$", re.M)
NOT_DUP = "not a duplicate of"  # `add --new`: «<source>; not a duplicate of <ids>: <why>» in the source of the row


def source_of(source: str) -> str:
    """The source a row was added with — without the `--new` note (a repeat of `add` compares this)."""
    i = source.find(NOT_DUP)
    return source if i < 0 else source[:i].rstrip().rstrip(";").rstrip()


def path_of(project: Path) -> Path:
    return project / "docs" / "backlog.md"


def _cell(v) -> str:
    v = ", ".join(v) if isinstance(v, list) else " ".join(str(v or "").split())  # \r, \n — one line
    return v.replace("|", "\\|") or EMPTY


def cells(line: str) -> list[str]:
    """Cells of a table row, trimmed, `\\|` unescaped — the one cell reader of backlog tables."""
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def load(project: Path) -> list[dict]:
    """Rows of the backlog in order; no file — []."""
    p = path_of(project)
    if not p.is_file():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not re.match(ROW_ID, ln):
            continue
        c = cells(ln) + [EMPTY] * len(KEYS)
        r = dict(zip(KEYS, c[:len(KEYS)]))
        r = {k: ("" if v == EMPTY else v) for k, v in r.items()}
        r["depends"] = re.findall(r"B\d+", r["depends"])
        out.append(r)
    return out


def save(project: Path, rows: list[dict], refined: str | None = None) -> None:
    """The table, header and the `Refined:` line (kept from the file; `refined` — a new one)."""
    p = path_of(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    if refined is None and p.is_file():
        m = REFINED.search(p.read_text(encoding="utf-8"))
        refined = m.group(0).strip() if m else None
    head = HEADER[:-1] + refined + "\n\n" if refined else HEADER
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    lines += ["| " + " | ".join(_cell(r.get(k)) for k in KEYS) + " |" for r in rows]
    tmp = p.with_name(p.name + ".tmp")  # a reader without the lock never sees a half-written file
    tmp.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, p)


class Locked:
    """The backlog under the repository lock (`write.lock`): parallel tasks append without losing rows."""

    def __init__(self, project: Path):
        self.project = project

    def __enter__(self):
        import write  # noqa: PLC0415 — write.py imports this module
        self.cm = write.lock(self.project)
        self.cm.__enter__()
        return load(self.project)

    def __exit__(self, *exc):
        return self.cm.__exit__(*exc)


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
    with Locked(project) as rows:
        nid, made = _add_row(rows, type_, title, level, source, part_of, depends, before, after)
        if made:
            save(project, rows)
    return nid, made


def _same(rows: list[dict], source: str, title: str) -> dict | None:
    """The open or taken row with this source and title (case-insensitive) — a repeat of `add`."""
    title, source = " ".join(title.split()).casefold(), source_of(source)
    return next((r for r in rows if source_of(r["source"]) == source and r["title"].casefold() == title
                 and not r["status"].startswith(("done", "dropped"))), None)


def _add_row(rows: list[dict], type_: str, title: str, level: str, source: str, part_of: str, depends,
             before: str | None, after: str | None) -> tuple[str, bool]:
    """Puts the row into `rows` (not saved); the same source and title already open or taken — its id, not created."""
    if type_ not in TYPES:
        raise ValueError(f"type {type_}: one of {', '.join(TYPES)}")
    level = level_of(level)
    title = " ".join(title.split())
    if not title or title == EMPTY:
        raise ValueError("--title: empty")
    same = _same(rows, source, title)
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
    return nid, True


# --- the project form of slot `backlog.form` (contract 0.33): no lock of its own, `write.py` holds it ---

def where_list(where) -> list[str]:
    """Paths of a `--where` value: words split by space and comma, backticks dropped."""
    return [w for w in (x.strip("`;") for x in re.split(r"[\s,]+", str(where or ""))) if w]


def compose(fields: dict) -> str:
    """Text of a new row (the project's Title): title, `— what`, the `where` paths the text does not name."""
    text = " ".join(str(fields.get("title") or "").split())
    what = " ".join(str(fields.get("what") or "").split())
    if what:
        text += f" — {what}"
    named = set(paths(text))
    miss = [p for p in where_list(fields.get("where")) if p not in named]
    return text + (" (" + ", ".join(f"`{p}`" for p in miss) + ")" if miss else "")


def rows(project: Path) -> list[dict] | None:
    """Rows `{id, text, where, batch, level, open}`; batch — `Part of`, or its own id when it has children; no file — None."""
    if not path_of(project).is_file():
        return None
    all_ = load(project)
    parents = {r["part_of"] for r in all_ if r["part_of"]}
    return [{"id": r["id"], "text": r["title"], "where": paths(r["title"]),
             "batch": r["part_of"] or (r["id"] if r["id"] in parents else ""), "level": r["level"], "open": _is_open(r)}
            for r in all_]


def files(project: Path) -> list[Path]:
    return [path_of(project)]


def insert(project: Path, fields: dict, place: dict) -> str:
    rs = load(project)
    nid, made = _add_row(rs, fields["type"], compose(fields), fields.get("level") or "", fields.get("source") or "",
                         fields.get("part_of") or place.get("epic") or "", list(fields.get("depends") or []),
                         place.get("before"), place.get("after"))
    if made:
        save(project, rs)
    return nid


def same(project: Path, fields: dict) -> str | None:
    """The id of the open row with the source and the text of `fields` — `add` repeated returns it (`write.add`)."""
    r = _same(load(project), fields.get("source") or "", compose(fields))
    return r["id"] if r else None


def _row(rs: list[dict], rid: str) -> dict:
    r = next((x for x in rs if x["id"] == rid), None)
    if r is None:
        raise LookupError(f"no row {rid}")
    return r


def append(project: Path, rid: str, text: str, day: str) -> None:
    rs = load(project)
    r = _row(rs, rid)
    r["title"] = f"{r['title']} ({day}) {' '.join(text.split())}"
    save(project, rs)


def merge(project: Path, src: str, dst: str, day: str) -> None:
    """The text of `src` goes into `dst`, `src` — `dropped: merged into dst`; its children and dependents follow."""
    rs = load(project)
    a, b = _row(rs, src), _row(rs, dst)
    b["title"] = f"{b['title']} (merged {src}, {day}) {a['title']}"
    a["status"] = f"dropped: merged into {dst}"
    for r in rs:
        if r["part_of"] == src:
            r["part_of"] = dst
        mapped = [dst if d == src else d for d in r["depends"]]
        r["depends"] = [d for i, d in enumerate(mapped) if d not in mapped[:i] and not (r is b and d == dst)]
    save(project, rs)


def close(project: Path, rid: str, key: str, day: str, why: str, where: str) -> None:
    rs = load(project)
    _row(rs, rid)["status"] = f"done {key}"
    save(project, rs)


def place(project: Path, rid: str, epic: str | None, after: str | None, move: bool) -> None:
    """`epic` — the parent row (`Part of`); `after` — right after that row (never above a dependency)."""
    if not epic and not after:
        raise ValueError("place: --epic or --after")
    rs = load(project)
    r = _row(rs, rid)
    if epic:
        _row(rs, epic)
        if r["part_of"] and r["part_of"] != epic and not move:
            raise ValueError(f"{rid} is in {r['part_of']}: --move")
        r["part_of"] = epic
    if after:
        _row(rs, after)
    rs.remove(r)
    rs.insert(_place(rs, r, None, after), r)
    save(project, rs)


def epic(project: Path, name: str, ids: list[str], after: str | None, move: bool) -> list[str]:
    """Rows `ids` become children of the row `name`; none removed (a parent without children is just a row)."""
    rs = load(project)
    _row(rs, name)
    for rid in ids:
        r = _row(rs, rid)
        if r["part_of"] and r["part_of"] != name and not move:
            raise ValueError(f"{rid} is in {r['part_of']}: --move")
        if rid == name:
            raise ValueError(f"{rid}: a row is not its own epic")
    for rid in ids:
        _row(rs, rid)["part_of"] = name
    save(project, rs)
    return []


def epics(project: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for r in load(project):
        if r["part_of"] and _is_open(r):
            out.setdefault(r["part_of"], []).append(r["id"])
    return out


def refined(project: Path) -> tuple[str, dict[str, int]] | None:
    p = path_of(project)
    m = REFINED.search(p.read_text(encoding="utf-8")) if p.is_file() else None
    if not m:
        return None
    top: dict[str, int] = {}
    for pre, n in re.findall(r"([A-Za-z]+)-?(\d+)", m.group(2)):
        top[pre] = max(top.get(pre, 0), int(n))
    return m.group(1), top


def mark_refined(project: Path, day: str) -> None:
    rs = load(project)
    n = max([int(r["id"][1:]) for r in rs] or [0])
    save(project, rs, refined=f"Refined: {day} (to B{n})")


def checks(project: Path) -> tuple[list[list[str]], str]:
    return [], ""  # the write is deterministic (`save`): nothing to check after it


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


def readers(project: Path, slot: str = "backlog.source") -> list[Path]:
    """Readers of a slot (`backlog.source`, `backlog.form`) of the project's modules and their chains, each once."""
    from manifest import project_slot_files  # noqa: PLC0415
    return [f for f in project_slot_files(project, slot) if f.is_file()]


def _reader(f: Path):
    spec = importlib.util.spec_from_file_location(f"backlog_reader_{abs(hash(f))}", f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parse_source(project: Path, file: Path) -> list[dict] | None:
    """Items of a result file by the first reader that knows its form; none — None."""
    for f in readers(project):
        items = _reader(f).rows(file)
        if items is not None:
            return items
    return None


TICK = re.compile(r"`([^`\n]+)`")
PATH_WORD = re.compile(r"[\w.\-/<>{}*]+")
FILE_EXT = re.compile(r"(^|/)[A-Za-z_.][\w.\-]*\.[a-z0-9]{1,10}$")
BARE_PATH = re.compile(r"(?<![\w./-])((?:[\w.\-]+/)+[\w.\-]+\.[a-z0-9]{1,10})(?![\w/])")
LINE_REF = re.compile(r":[\d,–-]+$")


def paths(text: str) -> list[str]:
    """Paths of a text: words in backticks with `/` or a file extension, bare words with `/` and an extension; `:line` dropped."""
    out: list[str] = []
    found = [w for m in TICK.finditer(text) for w in m.group(1).split()] + BARE_PATH.findall(TICK.sub(" ", text))
    for w in found:
        w = LINE_REF.sub("", w.strip("\"'(),;«»"))
        w = w[2:] if w.startswith("./") else w
        if (w and not w.startswith("-") and PATH_WORD.fullmatch(w) and ("/" in w.strip("/") or w.endswith("/") or FILE_EXT.search(w))
                and w not in out):
            out.append(w)
    return out


def terms(text: str) -> list[str]:
    """Words in backticks that are not paths (`git-add-wide`, `workshop_commit`) — the words of a title to relate by."""
    ps = set(paths(text))
    return [t for t in (m.group(1).strip() for m in TICK.finditer(text)) if len(t) >= 3 and t not in ps]


def items(project: Path) -> list[dict]:
    """Rows to relate: `{id, text, where, batch}` — the first `backlog.form` reader giving rows, else open `docs/backlog.md`."""
    for f in readers(project, "backlog.form"):
        got = _reader(f).rows(project)
        if got is not None:
            return got
    return [r for r in rows(project) or [] if r["open"]]


def _folder(p: str) -> str:
    """A path's folder of at least two levels (`tools/guard/`); shallower — ""."""
    d = p if p.endswith("/") else p.rpartition("/")[0] + "/"
    return d if d.count("/") >= 2 else ""


def _module(p: str) -> str:
    parts = p.split("/")
    return "/".join(parts[:2]) + "/" if len(parts) > 2 and parts[0] in ("modules", "tools") and parts[1] else ""


def _why(f: str, p: str) -> tuple[int, str] | None:
    """(strength, why) of a file against a row path: 0 — the same file, 1 — one folder, 2 — one module."""
    base = lambda x: x.rpartition("/")[2]  # noqa: E731
    if f == p or ("/" not in p and base(f) == p) or ("/" not in f and base(p) == f):
        return 0, f"file {p}"
    if (_folder(p) == p and f.startswith(p)) or (_folder(f) == f and p.startswith(f)) or (_folder(f) and _folder(f) == _folder(p)):
        return 1, f"folder of {p}"
    if _module(f) and _module(f) == _module(p):
        return 2, f"module {_module(p)} ({p})"
    return None


def _nodes(p: str) -> tuple[str, str, str]:
    """What a path is counted by for the node rule, per strength of `_why`: the file name, the folder, the module."""
    return p.rpartition("/")[2], _folder(p), _module(p)


def related(rows: list[dict], files, words=(), exclude: str | None = None, own_terms=()) -> list[tuple[str, str]]:
    """[(id, why)] of rows sharing a file, a folder, a module (`modules/<x>/`, `tools/<x>/`) or a word, strongest first;
    `exclude` — an id left out (the row itself). The node rule of `write.candidates`: a file, a folder or a module named in
    more than `HUB` open rows relates a row only with a shared term (`own_terms`, the terms of the row asked about), and
    such a term counts as a word only when named in at most `HUB` open rows; `words` (the user's own) — as they are."""
    import write  # noqa: PLC0415 — write.py imports this module
    live = [r for r in rows if r.get("open", True) and r["id"] != exclude]
    terms_of = {r["id"]: {t.casefold() for t in terms(r.get("text") or "")} for r in live}
    node_n: dict[tuple[int, str], int] = {}
    term_n: dict[str, int] = {}
    for r in live:
        for k in {(s, n) for p in r.get("where") or [] for s, n in enumerate(_nodes(p)) if n}:
            node_n[k] = node_n.get(k, 0) + 1
        for t in terms_of[r["id"]]:
            term_n[t] = term_n.get(t, 0) + 1
    mine = [t.casefold() for t in own_terms]
    out = []
    for r in live:
        shared = [t for t in mine if t in terms_of[r["id"]]]
        hits = sorted(h for f in files for p in r.get("where") or [] for h in [_why(f, p)]
                      if h and (shared or node_n.get((h[0], _nodes(p)[h[0]]), 0) <= write.HUB))
        if hits:
            out.append((hits[0][0], r["id"], hits[0][1]))
            continue
        text = (r.get("text") or "").casefold()
        w = next((w for w in words if w and w.casefold() in text), None) or \
            next((t for t in shared if term_n.get(t, 0) <= write.HUB), None)
        if w:
            out.append((3, r["id"], f"word «{w}»"))
    return [(rid, why) for _, rid, why in sorted(out, key=lambda x: x[0])]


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


def refine_line(it: dict, width: int = 100) -> str:
    """`<group> <ids> — <why> → <action>` of a `refine` item in at most `width` signs: a long id list and the reason shorten."""
    ids = ", ".join(it["ids"][:4]) + (f" … +{len(it['ids']) - 4}" if len(it["ids"]) > 4 else "")
    head, tail = f"{it['group']} {ids} — ", f" → {it['action']}"
    room = max(10, width - len(head) - len(tail))
    why = it["why"] if len(it["why"]) <= room else it["why"][:room - 1] + "…"
    return (head + why + tail)[:width]


def main(argv=None) -> int:
    import write  # noqa: PLC0415 — write.py imports this module
    ap = argparse.ArgumentParser(allow_abbrev=False, description="Project backlog docs/backlog.md — the only writer.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a_ = sub.add_parser("add", allow_abbrev=False)
    a_.add_argument("project")
    a_.add_argument("--type", required=True)
    a_.add_argument("--title", required=True)
    a_.add_argument("--what", default="")
    a_.add_argument("--where", default="")
    a_.add_argument("--level")
    a_.add_argument("--source", default="")
    a_.add_argument("--part-of", default="")
    a_.add_argument("--depends", default="")
    g = a_.add_mutually_exclusive_group()
    g.add_argument("--epic")
    g.add_argument("--before")
    g.add_argument("--after")
    g2 = a_.add_mutually_exclusive_group()
    g2.add_argument("--merge")
    g2.add_argument("--new")
    ex = sub.add_parser("extend", allow_abbrev=False)
    ex.add_argument("project")
    ex.add_argument("id")
    ex.add_argument("--text", required=True)
    g3 = ex.add_mutually_exclusive_group()
    g3.add_argument("--here")
    g3.add_argument("--to")
    mg = sub.add_parser("merge", allow_abbrev=False)
    mg.add_argument("project")
    mg.add_argument("src")
    mg.add_argument("dst")
    cl = sub.add_parser("close", allow_abbrev=False)
    cl.add_argument("project")
    cl.add_argument("id")
    cl.add_argument("--task", required=True)
    cl.add_argument("--why", default="")
    cl.add_argument("--where", default="")
    ep = sub.add_parser("epic", allow_abbrev=False)
    ep.add_argument("project")
    ep.add_argument("name")
    ep.add_argument("--add", nargs="+", required=True)
    ep.add_argument("--after")
    ep.add_argument("--move", action="store_true")
    od = sub.add_parser("order", allow_abbrev=False)
    od.add_argument("project")
    od.add_argument("action", choices=("place",))
    od.add_argument("id")
    g4 = od.add_mutually_exclusive_group(required=True)
    g4.add_argument("--epic")
    g4.add_argument("--after")
    od.add_argument("--move", action="store_true")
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
    mt = sub.add_parser("match", allow_abbrev=False)
    mt.add_argument("project")
    mt.add_argument("--files", nargs="*", default=[])
    mt.add_argument("--id")
    mt.add_argument("--words", nargs="*", default=[])
    rf = sub.add_parser("refine", allow_abbrev=False)
    rf.add_argument("project")
    rf.add_argument("--done", action="store_true")
    a = ap.parse_args(argv)
    project = Path(a.project).resolve()
    try:
        if a.cmd == "add":
            deps = re.findall(r"[A-Z]+-?\d+", a.depends)
            fields = {"type": a.type, "level": a.level or "", "title": a.title, "what": a.what, "where": a.where,
                      "source": a.source, "part_of": a.part_of, "depends": deps}
            before = {r["id"] for r in write.form(project).rows(project) or []}
            rid, merged = write.add(project, fields, {"epic": a.epic, "after": a.after, "before": a.before}, a.merge, a.new)
            print(f"merged into {rid}" if merged else f"{rid} added" if rid not in before else f"{rid} already in the backlog")
        elif a.cmd == "extend":
            print(f"{write.extend(project, a.id, a.text, a.here, a.to)} extended")
        elif a.cmd == "merge":
            write.merge(project, a.src, a.dst)
            print(f"{a.src} merged into {a.dst}")
        elif a.cmd == "close":
            write.close(project, a.id, a.task, a.why, a.where)
            print(f"{a.id} closed")
        elif a.cmd == "epic":
            removed = write.epic(project, a.name, a.add, a.after, a.move)
            print(f"epic {a.name}: {', '.join(a.add)}")
            for ln in removed[:3]:
                print(ln[:200])
        elif a.cmd == "order":
            removed = write.place(project, a.id, a.epic, a.after, a.move)
            print(f"{a.id} placed")
            for ln in removed[:3]:
                print(ln[:200])
        elif a.cmd == "match":
            rows_ = items(project)
            files, own = list(a.files), None
            if a.id:
                own = next((r for r in rows_ if r["id"] == a.id), None)
                if own is None:
                    raise LookupError(f"no row {a.id}")
                files += own.get("where") or []
            if not files and not a.words:
                raise ValueError("match: --files, --words or an --id with paths in «where»")
            rel = related(rows_, files, a.words, a.id, terms(own.get("text") or "") if own else ())
            text = {r["id"]: " ".join((r.get("text") or "").split()) for r in rows_}
            lines = [(rid, why, "") for rid, why in rel]
            if own is not None:  # the epic of the row first (all its rows), then the others sharing a file — «outside the epic»
                batch = own.get("batch") or ""
                inside = [r["id"] for r in rows_ if batch and r["id"] != a.id and r.get("batch") == batch]
                why_of = dict(rel)
                lines = [(i, why_of.get(i) or f"epic {batch}", f"epic {batch}") for i in inside] + \
                        [(i, w, "outside the epic") for i, w in rel if i not in inside]
            for rid, why, mark in lines[:LIMIT]:
                print(f"{rid}{' [' + mark + ']' if mark else ''} — {why}: {text[rid][:100]}")
            if len(lines) > LIMIT:
                print(f"… {len(lines) - LIMIT} more")
            batch = (own.get("batch") or "") if own else ""
            print(f"related: {len(lines)}" + (f" (epic {batch} of {a.id})" if batch else ""))
        elif a.cmd == "refine":
            import refine  # noqa: PLC0415 — refine.py imports this module
            if a.done:
                print(f"refinement mark: {refine.done(project)}")
                return 0
            found = refine.refine(project)
            for it in found[:LIMIT]:
                print(refine_line(it))
            if len(found) > LIMIT:
                print(f"… {len(found) - LIMIT} more")
            if not found:
                print("backlog refined: nothing to tidy")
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
    except write.Related as e:
        print("backlog: related rows — nothing written; `--merge ID` appends to that row, `--new \"WHY\"` adds a separate one"
              if a.cmd == "add" else "backlog: related rows outside its epic — nothing written; `--here \"WHY\"` or `--to ID`",
              file=sys.stderr)
        for rid, why in e.items[:LIMIT]:
            print(f"{rid} — {why}"[:100], file=sys.stderr)
        if len(e.items) > LIMIT:
            print(f"… {len(e.items) - LIMIT} more", file=sys.stderr)
        return 2
    except write.WriteCheck as e:
        print(f"backlog: the check after the write is red, files rolled back: {e.finding}", file=sys.stderr)
        return 1
    except LookupError as e:
        print(f"backlog: {e.args[0]}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"backlog: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
