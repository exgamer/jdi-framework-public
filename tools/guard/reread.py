#!/usr/bin/env python3
"""Repeated read — runtime-neutral (`approaches/process/subagent.md`, reading): the same file and range read again in the
same context, the file unchanged since — it is already in the context, the read is refused with a pointer to it.

A runtime module gives the context's earlier reads (its own session record — e.g. the Claude Code transcript after the
last compaction, successful results only) and calls `decide`. Subagents' contexts are not the session's: a runtime that
cannot tell them apart does not call it for a subagent. `JDI_NO_REREAD_STOP=1` — off.

  reread.py check <file> [--offset N] [--limit N] --reads JSON   — for a runtime hook written in another language:
      JSON — [[file, offset, limit, unix time of the read], …] (or with pages before the time); prints the reason and
      exits 1 when the read is a repeat.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def decide(path: str, offset, limit, earlier: list[tuple], pages=None) -> str | None:
    """The refusal reason, or None. `earlier` — [(file, offset, limit, pages, unix time)] of successful reads in this
    context (a 4-tuple without pages — pages None). Changed since — by the later of mtime and ctime (a `mv`, `cp -p`,
    an unpacked archive keep an old mtime but change ctime)."""
    if os.environ.get("JDI_NO_REREAD_STOP"):
        return None
    try:
        st = os.stat(path)
    except OSError:
        return None
    changed = max(st.st_mtime, st.st_ctime)
    key = (path, offset, limit, pages)
    times = [e[-1] for e in earlier if (tuple(e[:4]) if len(e) == 5 else (*e[:3], None)) == key
             and isinstance(e[-1], (int, float))]
    if not times or changed >= max(times):
        return None  # never read here, or changed since (an edit, a command, another agent) — read again
    at = datetime.fromtimestamp(max(times), timezone.utc).strftime("%H:%M:%S UTC")
    part = f" (lines from {offset}, {limit})" if offset or limit else f" (pages {pages})" if pages else ""
    return (f"JDI: {Path(path).name}{part} was already read in this context at {at} and has not changed since — use it from "
            "there. A read after a compaction or a change of the file is not refused.")


def main() -> int:
    ap = argparse.ArgumentParser(description="Repeated read check.")
    ap.add_argument("cmd", choices=["check"])
    ap.add_argument("file")
    ap.add_argument("--offset", type=int)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--reads", required=True)
    a = ap.parse_args()
    why = decide(a.file, a.offset, a.limit, [tuple(x) for x in json.loads(a.reads)])
    if why:
        print(why)
    return 1 if why else 0


if __name__ == "__main__":
    sys.exit(main())
