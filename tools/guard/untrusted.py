#!/usr/bin/env python3
"""Folders whose code does not run on this machine (`approaches/process/security.md#local-tools`, `untrusted-repo-exec`):
`.jdi/settings.json` `untrusted_code` (`tools/modules/settings.py`) — paths from the folder that holds that `.jdi/` (a
module that brings in foreign code writes it, e.g. a system audit's clones; the user's «yes» to run one here takes it off
the list). The framework's host runners (`tools/lint/lint.py`, `tools/selfcheck/selfcheck.py`)
refuse a target inside one (`lint.py --layers` — static, runs none of its code: allowed, the engine is told); a
container run is the caller's own. Every `.jdi/settings.json`
above the target counts: a clone's own file does not lift the list of the folder holding it.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
import settings  # noqa: E402

KEY = "untrusted_code"


def paths(root: Path) -> list[str]:
    """`untrusted_code` of `<root>/.jdi/settings.json`; none or not a list — []."""
    got = settings.get(root, KEY, [])
    return [str(x).strip("/") for x in got if isinstance(x, str) and x.strip("/")] if isinstance(got, list) else []


def refused(*targets) -> str | None:
    """A target (a project, a subproject, a file, the run folder) inside an untrusted folder → the reason; else None."""
    for target in targets:
        if not target:
            continue
        p = Path(target).expanduser().resolve()
        for root in [p, *p.parents]:
            if not (root / ".jdi").is_dir():
                continue
            for rel in paths(root):
                top = (root / rel).resolve()
                if p == top or top in p.parents:
                    return (f"`{rel}` — code not run on this machine ({settings.path(root)} «{KEY}»): a system "
                            "audit runs a repository only through `audit.py` on the user's «yes» (`allow`, "
                            "`coverage --run`, `--docker`); a reviewer reads the code")
    return None


def mark(root: Path, add=(), remove=()) -> list[str] | None:
    """`untrusted_code` of `<root>/.jdi/settings.json`: + `add`, − `remove`, other keys kept → the new list; a broken
    settings file — None, nothing written (the user's file is not overwritten)."""
    if settings.broken(root):
        return None
    data = settings.read(root)
    now = sorted((set(paths(root)) | set(add)) - set(remove))
    data[KEY] = now
    settings.write(root, data)
    return now
