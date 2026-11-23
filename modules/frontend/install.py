#!/usr/bin/env python3
"""Install a web client's dependencies after its lock file changed — slot `verify.install` of the frontend direction
(`tools/parallel/parallel.py` `setup`, `merge`: before the full check, so it does not build on stale `node_modules`).

  install.py <project> [--dry-run]   stdin — changed files (paths from the project root; a new copy — all its tracked files)

For each changed lock file outside dependency folders, in its folder, by the lock: `package-lock.json` or
`npm-shrinkwrap.json` — `npm ci`, `pnpm-lock.yaml` — `pnpm install --frozen-lockfile`, `yarn.lock` — `yarn install
--frozen-lockfile` (a folder once). No lock file among them — nothing, exit 0. Each run — one line `<folder>: <command>`
with its result; --dry-run — the lines only. The caller runs it under `nice`.
Exit: 0 — installed or nothing to do; 1 — an install failed (the tail of its output printed).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

LOCKS = {  # lock file → install command that keeps to it exactly
    "package-lock.json": ["npm", "ci", "--no-audit", "--no-fund"],
    "npm-shrinkwrap.json": ["npm", "ci", "--no-audit", "--no-fund"],
    "pnpm-lock.yaml": ["pnpm", "install", "--frozen-lockfile"],
    "yarn.lock": ["yarn", "install", "--frozen-lockfile"],
}
SKIP = {"node_modules", ".jdi", ".git", "vendor", "fixtures", "__fixtures__", "testdata", "examples"}  # test data and examples — not the app
TIMEOUT = 1800


def plan(files: list[str]) -> list[tuple[str, list[str]]]:
    """(folder, command) per changed lock file, a folder once, in path order."""
    out = {}
    for f in sorted(set(files)):
        p = Path(f.strip())
        if p.name in LOCKS and not SKIP & set(p.parts):
            out.setdefault(p.parent.as_posix(), LOCKS[p.name])
    return list(out.items())


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    if len(args) != 1:
        print(__doc__)
        return 2
    project, dry = Path(args[0]).resolve(), "--dry-run" in sys.argv[1:]
    for d, cmd in plan(sys.stdin.read().splitlines()):
        line = f"{d}: {' '.join(cmd)}"
        if dry:
            print(line)
            continue
        try:
            r = subprocess.run(cmd, cwd=project / d, capture_output=True, text=True, timeout=TIMEOUT)
            code, out = r.returncode, (r.stdout + r.stderr).strip()
        except (OSError, subprocess.TimeoutExpired) as e:
            code, out = 1, str(e)
        print(f"{line} — {'ok' if code == 0 else f'failed (exit {code})'}")
        if code:
            print("\n".join(out.splitlines()[-8:]))
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
