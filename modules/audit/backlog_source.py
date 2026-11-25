"""Reader of slot `backlog.source` (`tools/backlog/backlog.py import`): the audit task list `tasks.json` of a run
(`audit.py tasks`) → backlog items of type `debt`; another file — None.

Item id — the task's stable `key` (kept between reruns, so a repeat import adds nothing twice); title — `summary`,
level — the task's; a task joined into another (`join`) or of a zone outside the team (bucket `outside`) — not taken.
"""
from __future__ import annotations

import json
from pathlib import Path


def rows(path: Path):
    path = Path(path)
    if path.name != "tasks.json":
        return None
    try:
        tasks = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(tasks, list) or not all(isinstance(t, dict) and "key" in t and "summary" in t for t in tasks):
        return None
    return [{"id": t["key"], "type": "debt", "title": t["summary"], "level": t.get("level", ""), "depends": []}
            for t in tasks if not t.get("join") and t.get("bucket") != "outside"]
