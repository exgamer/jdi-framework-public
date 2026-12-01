"""Paths for shared, machine-local JDI state."""

import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path


def is_temp(path) -> bool:
    """True — `path` lies under the system temp folder after `resolve()`: `tempfile.gettempdir()` and, off Windows,
    `/tmp`. Compared by path parts, not by string prefix. A root equal to `/`, to the home folder or holding it does not
    count (`TMPDIR=~` must not make every project temporary)."""
    home = Path.home().resolve()
    target = Path(path).expanduser().resolve()
    roots = {Path(tempfile.gettempdir()).resolve()}
    if sys.platform != "win32":
        roots.add(Path("/tmp").resolve())
    return any(target.is_relative_to(root) for root in roots
               if root.parent != root and not home.is_relative_to(root))


def state_dir():
    override = os.environ.get("JDI_HOME")
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "JDI"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "JDI"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state").expanduser() / "jdi"


@contextmanager
def locked(handle, *, shared=False):
    """Hold a file lock until the caller finishes reading or flushing."""
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_RLCK if shared else msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
