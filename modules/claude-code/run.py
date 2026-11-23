#!/usr/bin/env python3
"""Claude Code under a JDI wrapper — the session restarts itself over the context threshold (`runtime.ops`, «restart with
resume»; `approaches/process/role-chain.md`, «Session restart»).

  run.py [claude arguments …]
      — starts `claude` (JDI_RUN_CLAUDE — another program, for tests) in a pseudo-terminal of its own and passes input,
        output and the window size through unchanged. The session gets `JDI_RUN_SIGNAL` — a file path: the `Stop` hook
        (`hooks.py stop`) writes {"next": "<line>"} there when the session ended its turn with a fresh restart mark
        (`resume.py ready`, `parallel.py restart-request`); the wrapper then types `/clear`, Enter, the line, Enter — a
        fresh context continuing from «Now». Typed only into its own child: nothing else on the machine is touched.

A shell alias for the main session: `alias cj='python3 .jdi/framework/modules/claude-code/run.py'` (from the project root);
stage sessions of `/jdi-parallel` are started through it by `launch.py`. Without the wrapper — the manual `/clear`.
Timing — JDI_RUN_DELAY (seconds before `/clear`, default 1.5; the line — 3 s after it, scaled the same way).
Exit: the code of the child.
"""
from __future__ import annotations

import errno
import fcntl
import json
import os
import pty
import select
import signal
import struct
import sys
import termios
import time
import tty
from pathlib import Path


def signal_path() -> Path:
    d = Path(os.environ.get("JDI_RUN_DIR") or Path.home() / ".cache" / "jdi" / "run")
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{os.getpid()}.json"


def copy_size(src: int, dst: int):
    try:
        size = fcntl.ioctl(src, termios.TIOCGWINSZ, struct.pack("HHHH", 0, 0, 0, 0))
        fcntl.ioctl(dst, termios.TIOCSWINSZ, size)
    except OSError:
        pass


def take_signal(path: Path) -> str | None:
    """The line to type after `/clear`, once; a broken or empty signal — dropped."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    finally:
        path.unlink(missing_ok=True)
    line = data.get("next") if isinstance(data, dict) else None
    return " ".join(line.split()) if isinstance(line, str) and line.strip() else None


def main() -> int:
    prog = os.environ.get("JDI_RUN_CLAUDE") or "claude"
    sig = signal_path()
    sig.unlink(missing_ok=True)
    delay = float(os.environ.get("JDI_RUN_DELAY") or 1.5)
    pid, master = pty.fork()
    if pid == 0:
        os.environ["JDI_RUN_SIGNAL"] = str(sig)
        try:
            os.execvp(prog, [prog, *sys.argv[1:]])
        except OSError as e:
            print(f"run.py: {prog} not started: {e}", file=sys.stderr)
            os._exit(127)
    stdin = sys.stdin.fileno()
    tty_in = os.isatty(stdin)
    saved = termios.tcgetattr(stdin) if tty_in else None
    if tty_in:
        copy_size(stdin, master)
        signal.signal(signal.SIGWINCH, lambda *_: copy_size(stdin, master))
        tty.setraw(stdin)
    queue: list[tuple[float, bytes]] = []  # (when, bytes) typed into the child
    stdin_open = True
    try:
        while True:
            now = time.monotonic()
            while queue and queue[0][0] <= now:
                os.write(master, queue.pop(0)[1])
            if not queue and sig.exists():
                line = take_signal(sig)
                if line:
                    queue = [(now + delay, b"/clear"), (now + delay + 0.5, b"\r"),
                             (now + delay * 3, line.encode()), (now + delay * 3 + 0.5, b"\r")]
            try:
                ready, _, _ = select.select([master] + ([stdin] if stdin_open else []), [], [], 0.2)
            except InterruptedError:
                continue
            if master in ready:
                try:
                    data = os.read(master, 65536)
                except OSError as e:
                    if e.errno != errno.EIO:
                        raise
                    data = b""
                if not data:
                    break
                os.write(sys.stdout.fileno(), data)
            if stdin_open and stdin in ready:
                data = os.read(stdin, 65536)
                if data:
                    os.write(master, data)
                else:
                    stdin_open = False
    finally:
        if saved is not None:
            termios.tcsetattr(stdin, termios.TCSAFLUSH, saved)
        sig.unlink(missing_ok=True)
    _, status = os.waitpid(pid, 0)
    return os.waitstatus_to_exitcode(status) if hasattr(os, "waitstatus_to_exitcode") else status >> 8


if __name__ == "__main__":
    sys.exit(main())
