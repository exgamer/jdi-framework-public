#!/usr/bin/env python3
"""Start interactive Codex with JDI session restart support."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "resume"))
from terminal import run  # noqa: E402
from stage import lease  # noqa: E402


def skill_prompt(line: str) -> str:
    return "$" + line.removeprefix("/")


if __name__ == "__main__":
    with lease(Path.cwd().resolve()):
        status = run(os.environ.get("JDI_RUN_CODEX") or "codex", sys.argv[1:], "/clear", skill_prompt)
    sys.exit(status)
