#!/usr/bin/env python3
"""Module packs for an install run — called by `install.sh` before the wizard (core/modules.md, «Module packs»).

    packs.py fetch <project> <tmp dir> [source ...] [--drop NAME ...]   — stdout: JSON for `JDI_PACKS` {"<pack>": {"dir", "source"}}

Sources: those given (`install.sh --pack`) plus field `packs` of `<project>/.jdi/settings.json` (written by `install.py`
after a copy: the pack's source for `--update`); a given pack replaces a saved one of the same name; `--drop NAME`
(`install.sh --drop-pack`) — a saved pack not fetched: disconnected (its modules still in the project list — stop). A source is a local
folder (`~` allowed) or a git URL (`https://…`, `ssh://…`, `git@host:path`) — cloned (`--depth 1`) into <tmp dir>, which
`install.sh` removes after the run: the pack lives in the project only as its copied modules. A pack folder has
`pack.json` with `name`.
Exit: 0; 2 — a source not found, not cloned or without `pack.json`, or the project list names a pack with no source
(nothing installed).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from manifest import pack_info  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "systems"))
import repo_url  # noqa: E402

URL = re.compile(r"^(?:https?|ssh|git|file)://|^[\w.-]+@[\w.-]+:")


def saved(project: Path) -> dict:
    """Field `packs` of the project's `.jdi/settings.json`: {name: source}."""
    import settings  # noqa: PLC0415 — `.jdi/settings.json`'s owner (tools/modules is on the path)
    data = settings.get(project, "packs", {})
    return {k: v for k, v in data.items() if isinstance(v, str)} if isinstance(data, dict) else {}


def listed(project: Path) -> list[str]:
    """Packs the project list (`.jdi/modules.json`) names in `pack` fields."""
    from manifest import list_rows  # noqa: PLC0415 — the module list's owner
    rows = list_rows(project)
    if not rows:
        return []
    return [r["pack"] for r in rows if isinstance(r, dict) and isinstance(r.get("pack"), str)]


def fetch_one(source: str, tmp: Path, n: int) -> tuple[str, dict]:
    if URL.match(source):
        folder = tmp / f"pack{n}"
        r = subprocess.run(["git", "clone", "-q", "--depth", "1", source, str(folder)], capture_output=True, text=True)
        if r.returncode:
            err = repo_url.scrub(r.stderr).strip()
            raise ValueError(f"{repo_url.split(source)[0]}: git clone failed — {err.splitlines()[-1] if err else r.returncode}")
        keep = source
    else:
        folder = Path(source).expanduser().resolve()
        if not folder.is_dir():
            raise ValueError(f"{source}: no such folder")
        keep = str(folder)
    return pack_info(folder)["name"], {"dir": str(folder), "source": keep}


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[0] != "fetch":
        print(__doc__, file=sys.stderr)
        return 2
    project, tmp, rest = Path(argv[1]).resolve(), Path(argv[2]), argv[3:]
    drop = {rest[i + 1] for i, x in enumerate(rest[:-1]) if x == "--drop"}
    given = [x for i, x in enumerate(rest) if x != "--drop" and (i == 0 or rest[i - 1] != "--drop")]
    out, n = {}, 0
    try:
        for source in given:
            name, spec = fetch_one(source, tmp, n := n + 1)
            out[name] = spec
        for name, source in saved(project).items():
            if name not in out and name not in drop:
                got, spec = fetch_one(source, tmp, n := n + 1)
                out[got] = spec
    except ValueError as e:
        print(f"pack: {e} — nothing installed", file=sys.stderr)
        return 2
    missing = sorted({p for p in listed(project) if p not in out})
    if missing:
        hint = (f"unselect its modules first (it is being dropped)" if set(missing) & drop
                else f"./install.sh --pack <folder or git URL> {project}")
        print(f"pack: the project list names modules of pack {', '.join(missing)} — not connected: {hint}; nothing installed",
              file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
