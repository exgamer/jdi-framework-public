"""Reader of slot `backlog.source` (`tools/backlog/backlog.py import`): `design.md` of the architect's `concept` mode
(`architecture/concept.md`, the line `Mode: concept`) → backlog items; another file (a `feature` design included) — None.

The concept itself — one `task` item (id `concept`, the title after «—» of the first heading, else the task folder);
each row of the section «Parts» (`approaches/process/planning.md#parts`) — a `task` item (id `part-<name>`: a row
reordered or inserted keeps the others' backlog rows; title — the part, `part_of: concept`, `depends` — the parts its «Needs» cell names). Headings — English or Russian
(`tools/lang/terms.py`); a table in a code block is not read.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "lang"))
from terms import is_term, rx  # noqa: E402

SEP = re.compile(r"^\|[\s:|-]+\|\s*$")  # a table's separator row


def rows(path: Path):
    path = Path(path)
    if path.name != "design.md":
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    if not re.search(rf"^\W*{rx('design.mode')}\W*:\W*concept\b", text, re.I | re.M):  # as `tools/guard/result.py` `is_concept`
        return None
    h1 = re.search(r"^#\s+(.+)$", text, re.M)
    title = (h1.group(1).split("—", 1)[-1].strip() if h1 and "—" in h1.group(1) else "") or path.parent.name
    out = [{"id": "concept", "type": "task", "title": title, "depends": []}]
    parts, section, fence, lines = [], False, False, text.splitlines()
    for n, ln in enumerate(lines):
        if ln.lstrip().startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence:
            continue
        if ln.startswith("## "):
            section = is_term(ln[3:], "design.section.parts")
            continue
        if not section or not ln.startswith("|") or SEP.match(ln):
            continue
        if n + 1 < len(lines) and SEP.match(lines[n + 1]):  # the header row
            continue
        cells = [plain(c) for c in ln.strip().strip("|").split("|")]
        if len(cells) >= 4 and cells[0]:
            parts.append((cells[0], cells[3]))
    ids: dict[str, str] = {}
    for name, _ in parts:  # one id per name; a slug taken by another name — a suffix
        sid, k = slug(name), 2
        while sid in ids.values() and ids.get(name.casefold()) != sid:
            sid, k = f"{slug(name)}-{k}", k + 1
        ids.setdefault(name.casefold(), sid)
    items = {}
    for name, needs in parts:
        me = ids[name.casefold()]
        keys = []
        for x in re.split(r"[,;]", needs):  # «a:contract / b:result» — a slash between items; inside a known name — kept
            seg, i = x.split("/"), 0
            while i < len(seg):
                j = next((j for j in range(i + 1, len(seg) + 1) if key("/".join(seg[i:j])) in ids), i + 1)
                keys.append(key("/".join(seg[i:j])))
                i = j
        dep = [ids[k] for k in keys if k in ids and ids[k] != me]
        items.setdefault(me, {"id": me, "type": "task", "title": name, "part_of": "concept", "depends": list(dict.fromkeys(dep))})
    return out + ordered(list(items.values()))


def key(item: str) -> str:
    """A «Needs» item's part name, to compare: `Stock contract:contract` → `stock contract`."""
    return item.split(":", 1)[0].strip().casefold()


def plain(cell: str) -> str:
    """A cell without markdown emphasis and code marks."""
    return re.sub(r"^_+|_+$", "", re.sub(r"[*`]+", "", cell).strip()).strip()


def ordered(items: list[dict]) -> list[dict]:
    """Dependencies first (the importer maps `depends` to rows already added), the table order kept otherwise; a cycle —
    the rest in the table order."""
    out, done, rest = [], set(), list(items)
    while rest:
        ready = [x for x in rest if all(d in done for d in x["depends"])] or rest[:1]
        x = ready[0]
        out.append(x)
        done.add(x["id"])
        rest.remove(x)
    return out


def slug(name: str) -> str:
    """A part's id — by its name (rows reordered or inserted keep their backlog rows)."""
    return "part-" + (re.sub(r"[^\w]+", "-", name.casefold()).strip("-") or "_")
