#!/usr/bin/env python3
"""Start a Claude Code session in another folder, in its own terminal window (slot `runtime.launch`,
`approaches/process/parallel.md`).

  launch.py <folder> <prompt file> [--continue] [--dry-run]
      — writes `<folder>/.jdi/tmp/launch.sh` (`cd <folder>`, the config folder of this session — `CLAUDE_CONFIG_DIR`
        when set: a new window is a fresh shell, without it the stage would start under the default account `~/.claude`;
        then `claude "<prompt>"` under `run.py` and `nice -n 10` — the stage and its test runs yield the cores; the session
        restarts itself over the context threshold; with --continue —
        `claude -c`, the last session of that folder: a crashed one; a restart over the context threshold — a fresh session
        with the restart prompt file, `parallel.py prompt --restart`) and opens it: macOS — a new Terminal window (`osascript`),
        otherwise — a tmux window (inside tmux — `new-window`, outside — a detached session `jdi-<folder name>`, a
        new window in it when it exists); no way
        to open a window — prints the command for the user. --dry-run — prints what it would run, opens nothing.
Exit: 0 — opened (or --dry-run); 3 — not opened, the command printed for the user; 2 — wrong arguments, or
`launch refused: <root> is a copy of this repository …` (the copy refusal).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "resume"))
from launch import launch  # noqa: E402


if __name__ == "__main__":
    sys.exit(launch(Path(__file__).resolve().with_name("run.py"), "-c", "CLAUDE_CONFIG_DIR"))
