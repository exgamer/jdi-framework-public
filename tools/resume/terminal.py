"""Run a terminal runtime and send a pending restart to its own child."""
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


def run(prog: str, args: list[str], clear: str, prompt) -> int:
    sig = signal_path()
    sig.unlink(missing_ok=True)
    delay = float(os.environ.get("JDI_RUN_DELAY") or 1.5)
    pid, master = pty.fork()
    if pid == 0:
        os.environ["JDI_RUN_SIGNAL"] = str(sig)
        try:
            os.execvp(prog, [prog, *args])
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
                    queue = [(now + delay, clear.encode()), (now + delay + 0.5, b"\r"),
                             (now + delay * 3, prompt(line).encode()), (now + delay * 3 + 0.5, b"\r")]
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
