"""JDI work directory in a project — `.jdi/` (`core/contract.md`): module list, model config, marks,
metrics journal, map. The project's `.claude/` is only for the Claude Code runtime itself.

Transition: old paths `.claude/df-*` (and `.claude/dev-rules.md`, `.claude/models/`) are read when the new file is
missing — with one stderr line «old path … — move it: install.sh <project>» (`install.sh` moves them).
Tools always write the new path. Same for model address variables: `JDI_MODEL_*`, fallback `DF_MODEL_*`.
"""
import os
import re
import sys
from pathlib import Path

WORK = ".jdi"
TASK_TMP = "tmp/tasks/{key}"  # a task's run files under `.jdi/`: check logs, context packs, squeeze logs — never committed
TASK_KEY = re.compile(r"[\w.-]+")
LEGACY = {  # name in .jdi/ → old path from the project root
    "modules.json": ".claude/df-modules.json",
    "models.json": ".claude/df-models.json",
    "models.local.json": ".claude/df-models.local.json",
    "models": ".claude/models",
    "rules.md": ".claude/dev-rules.md",
    "metrics.jsonl": ".claude/df-metrics.jsonl",
    "resume.json": ".claude/df-resume.json",
    "map": ".claude/df-map",
    "intro-shown": ".claude/df-intro-shown",
}
# local state of .jdi/ — never committed: install.py writes these lines to `.jdi/.gitignore`
LOCAL = ["resume.json", "session.json", "metrics.jsonl", "guard.log", "stops.jsonl", "models.local.json", "settings.local.json", "systems-sources.json", "map/", "tmp/", "logs/", "sdk-ref/", "intro-shown", "__pycache__/", "*.pyc"]
_told = set()


def task_tmp(project, key: str) -> Path:
    """The task's run files folder `.jdi/tmp/tasks/<key>/` (made if missing): logs and packs a run writes stay out of the
    task folder `docs/tasks/<key>/`, which a project may commit. A key other than letters, digits, `_`, `.`, `-` (or `.`,
    `..`) — ValueError before anything is written: a key from the command line must not lead the write elsewhere."""
    if not isinstance(key, str) or not TASK_KEY.fullmatch(key) or key in (".", ".."):
        raise ValueError(f"task key {key!r}: only letters, digits, `_`, `.`, `-` (not `.` or `..`)")
    d = Path(project) / WORK / TASK_TMP.format(key=key)
    d.mkdir(parents=True, exist_ok=True)
    return d


def hint(old: str):
    """One line per process and path — to stderr: stdout of hooks and tools is parsed."""
    if old not in _told:
        _told.add(old)
        print(f"old path `{old}` — move it: install.sh <project>", file=sys.stderr)


def work_path(project, name: str) -> Path:
    """Path of work file `.jdi/<name>`; missing but the old one exists — the old one (with a hint)."""
    new = Path(project) / WORK / name
    if new.exists() or name not in LEGACY:
        return new
    old = Path(project) / LEGACY[name]
    if old.exists():
        hint(LEGACY[name])
        return old
    return new


def env(name: str):
    """Environment variable `JDI_…`; unset — the old `DF_…` (with a hint)."""
    v = os.environ.get(name)
    if v or not name.startswith("JDI_"):
        return v
    old = "DF_" + name[4:]
    v = os.environ.get(old)
    if v and old not in _told:
        _told.add(old)
        print(f"old variable {old} — rename it to {name}", file=sys.stderr)
    return v
