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
Exit: 0 — opened (or --dry-run); 3 — not opened, the command printed for the user; 2 — wrong arguments.
"""
from __future__ import annotations

import argparse
import os
import platform
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

NICE = 10  # stage sessions: below the coordinator and the user's own work


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("prompt", nargs="?")
    ap.add_argument("--continue", dest="cont", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root = Path(a.folder).resolve()
    if not root.is_dir():
        print(f"no folder {root}")
        return 2
    # restarts itself (run.py); under nice: the stage session and everything it runs (tests, builds) yield the cores to
    # the user's own work and the coordinator
    wrapper = f"nice -n {NICE} python3 {shlex.quote(str(Path(__file__).resolve().with_name('run.py')))}"
    if not a.cont:
        if not a.prompt or not Path(a.prompt).is_file():
            print("a prompt file is needed (or --continue)")
            return 2
        run = f'exec {wrapper} "$(cat {shlex.quote(str(Path(a.prompt).resolve()))})"'
    else:
        run = f"exec {wrapper} -c"
    script = root / ".jdi" / "tmp" / "launch.sh"
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")  # the account of this session (an alias like claude-work), not ~/.claude
    env = f"export CLAUDE_CONFIG_DIR={shlex.quote(cfg)}\n" if cfg else ""
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(f"#!/bin/sh\ncd {shlex.quote(str(root))} || exit 1\n{env}{run}\n", encoding="utf-8")
    os.chmod(script, 0o755)
    sh = f"sh {shlex.quote(str(script))}"
    if platform.system() == "Darwin" and shutil.which("osascript"):
        osa = sh.replace("\\", "\\\\").replace('"', '\\"')
        cmd = ["osascript", "-e", f'tell application "Terminal" to do script "{osa}"', "-e",
               'tell application "Terminal" to activate']
    elif shutil.which("tmux"):
        name = f"jdi-{root.name}".replace(".", "_").replace(":", "_")
        exists = subprocess.run(["tmux", "has-session", "-t", f"={name}"], capture_output=True).returncode == 0
        cmd = (["tmux", "new-window", "-c", str(root), sh] if os.environ.get("TMUX") else
               ["tmux", "new-window", "-t", f"={name}:", "-c", str(root), sh] if exists else  # a restart of the same folder
               ["tmux", "new-session", "-d", "-s", name, "-c", str(root), sh])
    else:
        print(f"no window to open — start it yourself in a terminal: {sh}")
        return 3
    print("$ " + " ".join(shlex.quote(x) for x in cmd))
    if a.dry_run:
        return 0
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(f"not opened ({(r.stderr or r.stdout).strip()[-300:]}) — start it yourself in a terminal: {sh}")
        return 3
    print(f"session started in {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
