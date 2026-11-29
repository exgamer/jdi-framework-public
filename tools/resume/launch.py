"""Open terminal windows for JDI stages."""
from __future__ import annotations

import argparse
import os
import platform
import shlex
import shutil
import subprocess
from pathlib import Path

NICE = 10  # stage sessions: below the coordinator and the user's own work


def _git_path(cwd: Path, *args: str) -> Path | None:
    r = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--path-format=absolute", *args],
                       capture_output=True, text=True)
    out = r.stdout.strip()
    return Path(out).resolve() if r.returncode == 0 and out else None


def same_repo_copy(root: Path) -> bool:
    """`root` is another worktree of the repository the command runs in."""
    here = Path.cwd().resolve()
    top = _git_path(here, "--show-toplevel")
    common = _git_path(here, "--git-common-dir")
    other = _git_path(root, "--git-common-dir")
    other_top = _git_path(root, "--show-toplevel")
    if not (top and common and other and other_top):
        return False
    return common == other and other_top != top


def launch(wrapper_path: Path, resume_args: str, config_var: str) -> int:
    ap = argparse.ArgumentParser(description="Open a JDI stage in its own terminal window.")
    ap.add_argument("folder")
    ap.add_argument("prompt", nargs="?")
    ap.add_argument("--continue", dest="cont", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root = Path(a.folder).resolve()
    if not root.is_dir():
        print(f"no folder {root}")
        return 2
    if same_repo_copy(root) and os.environ.get("JDI_PARALLEL_LAUNCH") != "1":
        print(f"launch refused: {root} is a copy of this repository — run it through parallel.py launch <program> <stage>")
        return 2
    # restarts itself (run.py); under nice: the stage session and everything it runs (tests, builds) yield the cores to
    # the user's own work and the coordinator
    wrapper = f"nice -n {NICE} python3 {shlex.quote(str(wrapper_path))}"
    if not a.cont:
        if not a.prompt or not Path(a.prompt).is_file():
            print("a prompt file is needed (or --continue)")
            return 2
        run = f'exec {wrapper} "$(cat {shlex.quote(str(Path(a.prompt).resolve()))})"'
    else:
        run = f"exec {wrapper} {resume_args}"
    script = root / ".jdi" / "tmp" / "launch.sh"
    cfg = os.environ.get(config_var)
    env = f"export {config_var}={shlex.quote(cfg)}\n" if cfg else ""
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
