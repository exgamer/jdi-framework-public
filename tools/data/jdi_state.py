"""Paths for shared, machine-local JDI state."""

import os
import sys
from pathlib import Path


def state_dir():
    override = os.environ.get("JDI_HOME")
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "JDI"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "jdi"
