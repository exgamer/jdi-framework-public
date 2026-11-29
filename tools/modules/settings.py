"""Project settings `.jdi/settings.json` — the one reader and writer (`tools/data/registry.json`): the language,
autonomy, packs, the A/B modes, selfcheck limits, the warning lines, fields with fixed values (`CHOICES`); and the personal `.jdi/settings.local.json` (not in
git: `stats_dir` — `tools/metrics/stats.py`, written by `tools/install/wizard.py`; `system` — the audit workspace and
component of the project, `tools/systems/context.py`). A broken or missing file — empty settings."""
from __future__ import annotations

import json
from pathlib import Path

FILE = "settings.json"
LOCAL_FILE = "settings.local.json"
# fields with a fixed set of values (a stop's `setting` condition, core/modules.md «Stops file»); the first — the default
CHOICES: dict[str, tuple[str, ...]] = {"task_artifacts": ("local", "committed")}


def path(project) -> Path:
    """The file (an older install — its old place, `workdir.work_path`)."""
    import sys  # noqa: PLC0415
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from workdir import work_path  # noqa: PLC0415
    return work_path(Path(project), FILE)


def local_path(project) -> Path:
    """The personal file `.jdi/settings.local.json`."""
    import sys  # noqa: PLC0415
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from workdir import work_path  # noqa: PLC0415
    return work_path(Path(project), LOCAL_FILE)


def _load(p: Path) -> dict:
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return v if isinstance(v, dict) else {}


def read(project) -> dict:
    return _load(path(project))


def read_local(project) -> dict:
    """`.jdi/settings.local.json`; missing or broken — {}."""
    return _load(local_path(project))


def broken(project) -> bool:
    """`.jdi/settings.json` exists but is not a JSON object — a writer keeps it as is (not overwritten by an empty one)."""
    p = path(project)
    if not p.is_file():
        return False
    try:
        return not isinstance(json.loads(p.read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):
        return True


def get(project, key: str, default=None):
    """A top-level field; missing — `default`."""
    v = read(project).get(key)
    return default if v is None else v


def choice(project, key: str) -> str:
    """A field from `CHOICES`: its value when it is one of the listed, else the first (missing, another value, a broken
    or missing file); a key not in `CHOICES` — KeyError."""
    values = CHOICES[key]
    v = read(project).get(key)
    return v if isinstance(v, str) and v in values else values[0]


def section(project, key: str) -> dict:
    """A field that is an object (`selfcheck`, `spend_window`); anything else — {}."""
    v = read(project).get(key)
    return v if isinstance(v, dict) else {}


def write(project, data: dict) -> Path:
    """The whole file, formatted (indent 2, UTF-8, a final newline)."""
    p = path(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def write_local(project, data: dict) -> Path:
    """The whole personal file `.jdi/settings.local.json`, formatted as `write`."""
    p = local_path(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p
