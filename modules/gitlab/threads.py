#!/usr/bin/env python3
"""MR threads in core fields (`approaches/process/mr-threads.md`, «Thread») — slot `host.threads` of module gitlab.

  python3 {DF}/modules/gitlab/threads.py <iid> --project <project root> [--all] [--from FILE] [--mr-author NAME]

Runs `glab api --paginate "projects/:fullpath/merge_requests/<iid>/discussions?per_page=100"` in the project (`--from` —
the discussions JSON from a file instead) and prints threads, one block each: `T<n> <thread id> | <file:line | file |
MR> | <root author> | <resolvable/resolved> | <prefix> → <class> | replies: N`, then the root text and the replies
(`author: text`, one line each). System notes are dropped; root — the first note; file and line — `position.new_path`/
`new_line` (deleted line — `old_*`; `position_type: file` — the file, no line; no position — the whole MR).
Prefix — at the start of the root text, markdown and a `(…)` decoration ignored (`**Blocking (security):**`); class —
slot `org.prefixes` of the project's organization module (`prefix=class`), no slot or prefix not in it — `none`.
Without `--all` — unresolved threads and general comments that cannot be resolved; resolved ones — a count. Threads
whose root author is the MR author (`--mr-author`, default — `glab mr view <iid> -F json`) — «author asks», marked.
Exit: 0; 2 — glab failed or not authorized (the role follows the «missing» column of `host.threads`).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.insert(0, str(DF / "tools" / "lang"))
from manifest import manifests, project_modules  # noqa: E402

PREFIX = re.compile(r"^[\s*_>`]*([A-Za-z]+)(?:\s*\([^)]*\))?[\s*_`]*:")
WIDTH = 400


def prefixes(project: Path) -> dict[str, str]:
    """Prefix → class from slot `org.prefixes` of the project's organization module (kind=org)."""
    allm = manifests()
    names, _ = project_modules(project, allm)
    for n in names:
        m = allm.get(n, {})
        pairs = m.get("slots", {}).get("org.prefixes") if m.get("kind") == "org" else None
        if isinstance(pairs, list):
            return {k.strip().lower(): v.strip() for k, _, v in (x.partition("=") for x in pairs)}
    return {}


def glab(project: Path, *args) -> str | None:
    try:
        r = subprocess.run(["glab", *args], cwd=project, capture_output=True, text=True)
    except OSError:
        return None
    return r.stdout if r.returncode == 0 else None


def pages(raw: str) -> list[dict]:
    """`glab api --paginate` prints one JSON array per page — concatenated."""
    out, dec, i = [], json.JSONDecoder(), 0
    while i < len(raw):
        while i < len(raw) and raw[i].isspace():
            i += 1
        if i >= len(raw):
            break
        val, i = dec.raw_decode(raw, i)
        out += val if isinstance(val, list) else [val]
    return out


def one_line(text: str) -> str:
    t = re.sub(r"\s+", " ", text or "").strip()
    return t if len(t) <= WIDTH else t[:WIDTH] + " …"


def place(note: dict) -> str:
    pos = note.get("position") or {}
    if not pos:
        return "MR"
    path = pos.get("new_path") or pos.get("old_path") or "?"
    if pos.get("position_type") == "file":
        return path
    line = pos.get("new_line") or pos.get("old_line")
    return f"{path}:{line}" if line else path


def threads(discussions: list[dict], classes: dict[str, str]) -> list[dict]:
    out = []
    for d in discussions:
        notes = [n for n in d.get("notes", []) if not n.get("system")]
        if not notes:
            continue
        root = notes[0]
        m = PREFIX.match(root.get("body") or "")
        prefix = m.group(1).lower() if m else ""
        out.append({"id": d.get("id"), "place": place(root), "author": (root.get("author") or {}).get("username", "?"),
                    "resolvable": bool(root.get("resolvable")), "resolved": bool(root.get("resolved")),
                    "prefix": prefix or "—", "class": classes.get(prefix, "none"),
                    "text": one_line(root.get("body")), "time": root.get("created_at", ""),
                    "replies": [f"{(n.get('author') or {}).get('username', '?')}: {one_line(n.get('body'))}" for n in notes[1:]]})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("iid")
    ap.add_argument("--project", default=".")
    ap.add_argument("--all", action="store_true", help="resolved threads too")
    ap.add_argument("--from", dest="src", help="discussions JSON from a file (glab api output)")
    ap.add_argument("--mr-author", help="MR author username (default — glab mr view)")
    a = ap.parse_args(argv)
    project = Path(a.project).resolve()
    iid = re.sub(r"#.*$", "", a.iid).rstrip("/").rsplit("/", 1)[-1]
    raw = Path(a.src).read_text(encoding="utf-8") if a.src else \
        glab(project, "api", "--paginate", f"projects/:fullpath/merge_requests/{iid}/discussions?per_page=100")
    if raw is None:
        print("glab failed or not authorized (glab auth status) — host.threads is missing: follow its «missing» column")
        return 2
    author = a.mr_author
    if author is None and not a.src:
        view = glab(project, "mr", "view", iid, "-F", "json")
        author = json.loads(view).get("author", {}).get("username") if view else None
    found = threads(pages(raw), prefixes(project))
    shown = [t for t in found if a.all or not t["resolved"] or not t["resolvable"]]
    resolved = sum(1 for t in found if t["resolved"])
    by = {}
    for t in shown:
        by[t["class"]] = by.get(t["class"], 0) + 1
    print(f"MR {iid}: threads {len(found)}, shown {len(shown)}, resolved {resolved}"
          + ("" if a.all else " (not shown)") + "; classes: " + ", ".join(f"{k} {v}" for k, v in sorted(by.items())))
    for n, t in enumerate(shown, 1):
        state = "resolved" if t["resolved"] else "open" if t["resolvable"] else "not resolvable"
        asks = " | author asks" if author and t["author"] == author else ""
        print(f"T{n} {t['id']} | {t['place']} | {t['author']} | {state} | {t['prefix']} → {t['class']} | "
              f"replies: {len(t['replies'])}{asks}\n  {t['text']}" + "".join(f"\n  > {r}" for r in t["replies"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
