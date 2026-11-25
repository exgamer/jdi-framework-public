#!/usr/bin/env python3
"""knip over a JS/TS repository in Docker — the `knip` scanner of `../scanners.json`: unused dependencies (`tools/scan/scan.py`
runs it only with the permission to run the repository's code — knip loads the project's config files: vite, next,
jest, knip's own — and the network permission: the install downloads).

  knip_scan.py <repository> [--host-deps]
      Workspaces — the install folders (`coverage.py` `workspace`: the nearest folder up with a lock file, a monorepo —
      its root, knip walks its workspaces itself) of the root and its subfolders (depth 2, not under `node_modules/`,
      `.git/`, symlinked folders) with `package.json`; per workspace:
      1. dependencies — `coverage.py` `install` (by the lock file's package manager, `--ignore-scripts`: no repository
         code runs; in the container with network, the host's `~/.npmrc` read-only; `--host-deps` — by the host's
         package manager, only on the user's «yes» for this repository);
      2. knip (VERSION) — a tool copy installed once into the user cache folder (`$XDG_CACHE_HOME` or `~/.cache`,
         `jdi/knip/tool-<version>`; no repository code there);
      3. `knip --include dependencies,devDependencies --reporter json` — no network, the repository mounted read-only
         and copied to `/tmp/app` inside (a config may write), the tool copy read-only, the report into a temporary
         folder. Image — `coverage.py` `node_image` (`engines.node`, `.nvmrc`), below KNIP_NODE — `node:<KNIP_NODE>-alpine`.
      Prints {"issues": knip's rows with `file` from the repository root (`dependencies`, `devDependencies` — {name, line,
      col}), "failed": ["<workspace>: <step> — <cause>"]}. Exit: 0 — at least one workspace analysed; 2 — bad arguments or
      no package.json; 3 — none analysed (stderr — the step, the cause and the last lines).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shlex
import sys
import tempfile
from pathlib import Path

_spec = importlib.util.spec_from_file_location("frontend_coverage", Path(__file__).resolve().parents[1] / "coverage.py")
cov = importlib.util.module_from_spec(_spec)  # the node image, docker run, the install by the lock file
_spec.loader.exec_module(cov)

VERSION = "6.44.2"
KNIP_NODE = 22  # knip VERSION: node ^20.19 or 22.12+
ARGS = "--include dependencies,devDependencies --reporter json --output-file json=/out/knip.json --no-progress " \
       "--no-config-hints --no-exit-code"


def workspaces(root: Path) -> list[Path]:
    found: list[Path] = []
    for d in [root, *root.glob("*"), *root.glob("*/*")]:
        if d.is_dir() and not d.is_symlink() and d.resolve().is_relative_to(root) \
                and not cov.SKIP & set(d.relative_to(root).parts) and (d / "package.json").is_file():
            ws = cov.workspace(d, root)
            if ws not in found:
                found.append(ws)
    return found


def image(ws: Path, root: Path) -> str:
    img = cov.node_image(ws, root)
    m = re.search(r"node:(\d+)", img)
    return img if m and int(m.group(1)) >= KNIP_NODE else f"node:{KNIP_NODE}-alpine"


def tool_copy(img: str, cache: Path) -> tuple[Path, object]:
    """The knip tool copy (installed once); (its folder, the failed install or None)."""
    tool = cache / f"tool-{VERSION}"
    tool.mkdir(parents=True, exist_ok=True)
    if (tool / "node_modules/knip/bin/knip.js").is_file():
        return tool, None
    (cache / "npm").mkdir(exist_ok=True)
    p = cov.docker(img, {tool: "/tool", cache: "/cache"}, "/tool",
                   f"npm install --ignore-scripts --no-audit --no-fund --no-save --prefix /tool knip@{VERSION}")
    return tool, p if p.returncode else None


def analyse(root: Path, ws: Path, host: bool, cache: Path) -> tuple[list[dict] | None, str]:
    """(knip's rows with paths from the root | None, why not)."""
    img = image(ws, root)
    p = cov.install(root, ws, img, host, cov.cache_dir())
    name = ws.relative_to(root).as_posix() if ws != root else "."
    if p.returncode:
        cov.failed(f"{name}: {cov.js_manager(ws)} install", p)
        return None, "dependencies not installed"
    tool, bad = tool_copy(img, cache)
    if bad is not None:
        cov.failed("npm install knip", bad)
        return None, "knip not installed"
    with tempfile.TemporaryDirectory(prefix="jdi-knip-") as out:
        work = shlex.quote("/tmp/app/" + ws.relative_to(root).as_posix())  # a folder name is the repository's
        run = f"mkdir -p /tmp/app && cp -a /src/. /tmp/app/ && cd {work} && node /tool/node_modules/knip/bin/knip.js {ARGS}"
        p = cov.docker(img, {root: "/src:ro", tool: "/tool:ro", Path(out): "/out"}, "/tmp", run, ("--network", "none"))
        try:
            data = json.loads((Path(out) / "knip.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
    if p.returncode or not isinstance(data, dict):  # 2 — a config not loaded: the result is not the project's
        cov.failed(f"{name}: knip", p)
        return None, f"knip exit {p.returncode}"
    pre = "" if ws == root else ws.relative_to(root).as_posix() + "/"
    return [{**x, "file": pre + str(x.get("file", ""))} for x in data.get("issues") or [] if isinstance(x, dict)], ""


def main() -> int:
    ap = argparse.ArgumentParser(description="knip (unused dependencies) over a JS/TS repository in Docker.")
    ap.add_argument("dir")
    ap.add_argument("--host-deps", action="store_true", help="dependencies by the host's package manager (its registry "
                    "credentials reach private packages) — only on the user's «yes» for this repository")
    a = ap.parse_args()
    root = Path(a.dir).resolve()
    found = workspaces(root) if root.is_dir() else []
    if not found:
        print(f"no package.json in {root}", file=sys.stderr)
        return 2
    cache = cov.cache_dir().parent / "knip"
    issues, failed = [], []
    for ws in found:
        rows, why = analyse(root, ws, a.host_deps, cache)
        if rows is None:
            failed.append(f"{ws.relative_to(root).as_posix() if ws != root else '.'}: {why}")
            continue
        issues += rows
    if len(failed) == len(found):
        print("not analysed: " + "; ".join(failed), file=sys.stderr)
        return 3
    print(json.dumps({"issues": issues, "failed": failed}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
