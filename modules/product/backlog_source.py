"""Reader of slot `backlog.source` (`tools/backlog/backlog.py import`): result forms `task.md`, `tech-task.md` and
`decomposition.md` (`results/`) → backlog items; another file — None.

`task.md` — one `task` item (id `task`); `tech-task.md` — one `task` item (id `tech`); `decomposition.md` — the epic (id `epic`) and an item per table row with
`part_of: epic`, «depends on» — the row ids. The description stays in the file: a tracker module reads it by the source.
"""
from __future__ import annotations

import re
from pathlib import Path

ROW = re.compile(r"^\|\s*(T\d+)\s*\|(.+)\|\s*$")


def rows(path: Path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r"^# Task:\s*(.+)$", text, re.M)
    if m:
        return [{"id": "task", "type": "task", "title": m.group(1).strip(), "depends": []}]
    m = re.search(r"^# Tech task:\s*(.+)$", text, re.M)
    if m:
        return [{"id": "tech", "type": "task", "title": m.group(1).strip(), "depends": []}]
    m = re.search(r"^# Decomposition:\s*(.+)$", text, re.M)
    if not m:
        return None
    out = [{"id": "epic", "type": "task", "title": m.group(1).strip(), "depends": []}]
    for ln in text.splitlines():
        r = ROW.match(ln)
        if not r:
            continue
        cells = [c.strip() for c in r.group(2).split("|")]
        if len(cells) < 6:
            continue
        out.append({"id": r.group(1), "type": "task", "title": cells[0], "part_of": "epic",
                    "depends": re.findall(r"T\d+", cells[5])})
    return out
