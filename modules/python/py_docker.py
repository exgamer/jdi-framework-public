#!/usr/bin/env python3
"""Python in Docker — one place for the framework's container runs over a Python project: the stand of a module above
python (its `py-check/run.sh`) and test coverage (`coverage.py` here).

- `version(dir)` — the project's Python minor: `.python-version` (first line), else the lower bound of
  `requires-python` in `pyproject.toml`; None — not stated;
- `image(py, platform)` — `python:<py>-slim` with uv of the pinned version (`UV_VERSION`), built once per Python
  version and platform, tag `jdi_py-check:<py>-uv<uv>[-<platform>]` (the earlier `df-py-check:*` — `containers.py
  clean --legacy`);
- `ILLEGAL` — the exit of a native image whose compiled wheels stop with «Illegal instruction» (an old Docker VM
  without the CPU features the wheels need, e.g. `cryptography` on Apple silicon): the caller repeats under
  `AMD64` emulation; `DF_PY_PLATFORM` — the platform from the start (unset — the host's).

  py_docker.py version <dir>              — prints the minor (exit 1 — not stated)
  py_docker.py image <py> [<platform>]    — prints the image tag, builds it when missing (exit 2 — build failed)
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

UV_VERSION = "0.11.8"
UV_IMAGE = f"ghcr.io/astral-sh/uv:{UV_VERSION}"
ILLEGAL = 132  # 128 + SIGILL
AMD64 = "linux/amd64"
MINOR = re.compile(r"(\d+\.\d+)")
LOWER = re.compile(r"""requires-python\s*=\s*["'][^"']*?(?:>=|~=|==)\s*(\d+\.\d+)""")


def version(d: Path) -> str | None:
    try:
        m = MINOR.match((d / ".python-version").read_text(encoding="utf-8").strip())
        if m:
            return m.group(1)
    except OSError:
        pass
    try:
        m = LOWER.search((d / "pyproject.toml").read_text(encoding="utf-8"))
    except OSError:
        return None
    return m.group(1) if m else None


def platform() -> str:
    return os.environ.get("DF_PY_PLATFORM", "")


def tag(py: str, plat: str = "") -> str:
    return f"jdi_py-check:{py}-uv{UV_VERSION}" + (f"-{plat.replace('/', '-')}" if plat else "")


def image(py: str, plat: str = "") -> tuple[str, subprocess.CompletedProcess | None]:
    """(tag, None) — ready; (tag, the failed build) — not built (network on the first run)."""
    t = tag(py, plat)
    if subprocess.run(["docker", "image", "inspect", t], capture_output=True, check=False).returncode == 0:
        return t, None
    df = f"FROM {UV_IMAGE} AS uv\nFROM python:{py}-slim\nCOPY --from=uv /uv /bin/uv\n"
    p = subprocess.run(["docker", "build", "-q", *(["--platform", plat] if plat else []), "-t", t, "-"],
                       input=df, capture_output=True, text=True, check=False)
    return t, (p if p.returncode else None)


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "version":
        v = version(Path(argv[1]))
        if v:
            print(v)
        return 0 if v else 1
    if len(argv) in (2, 3) and argv[0] == "image":
        t, bad = image(argv[1], argv[2] if len(argv) == 3 else "")
        if bad is not None:
            print(f"image {t}: build failed (network on the first run): {bad.stderr.strip()[-300:]}", file=sys.stderr)
            return 2
        print(t)
        return 0
    print(__doc__.split("\n\n")[-1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
