#!/usr/bin/env python3
"""Which PHP container to use: every developer has their own names, so no name is hardcoded in the framework.

An explicit name (`--container`, `PHP_CONTAINER`) is accepted only for a container of ours (labels compose project `jdi` +
`jdi.run`) or one that mounts the project; any other — exit 2, no `exec` into it.
Order for a project: `--container` → `PHP_CONTAINER` (`DF_CONTAINER` from selfcheck.py) → the project's row of the machine
registry (section «services», `owner: user`) while its container runs and mounts the project → the only running container
that mounts the project and has php (the row is written) → the service `php` of the shared `jdi/` compose project (a
project that no container mounts gets it; nothing is asked, no foreign container is chosen).
For the framework stand (no project): `--container` → `PHP_CONTAINER` → the service `php` of `jdi/`.
A project inside `untrusted_code` gets no container (its code does not run on this machine).
Memory — `tools/data/jdi_machine.py` (not in git, nothing written to the project). The old
`modules/php/lint/.php-containers.json` of earlier releases is read once into the registry (one release), not deleted.

Command line (for `run.sh` and `install.sh`):
  python3 modules/php/lint/php_container.py stand [--container <name>]          — stand container name
  python3 modules/php/lint/php_container.py project <dir> [--container <name>]  — project container name (finds or starts the `jdi/` one)
Exit code 2 and a hint in stderr — no container chosen (no docker, no folder for `jdi/`, untrusted project).
"""
from __future__ import annotations
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for _p in ("tools/lang", "tools/data", "tools/guard", "modules/software"):
    sys.path.insert(0, str(ROOT / _p))
from terms import en, forms  # noqa: E402
import jdi_machine  # noqa: E402
import run_env  # noqa: E402
sys.path.insert(0, str(ROOT / "tools" / "machine"))
import created  # noqa: E402
from untrusted import refused as untrusted  # noqa: E402

STORE = Path(__file__).resolve().parent / ".php-containers.json"  # of earlier releases: read once, then the registry
NAME = created.CONTAINER  # a name from the registry or the environment goes into `docker` args: one pattern for all
DOCKERFILE = ROOT / "modules" / "php" / "container" / "php-tools.Dockerfile"
SERVICE = "php"
_why: list = []  # the last reason no container was chosen (for hint)
STAND = en("lint.php.stand_key")  # the old Russian key is still read (forms)


def _sid(key):
    return "php-user-" + hashlib.sha1(key.encode()).hexdigest()[:10]


def _trusted():
    why = jdi_machine.trusted()
    if why:
        _why.append(why)
    return why is None


def _migrate():
    """The old file → registry rows (`owner: user`); a key already in the registry is kept; the file stays for one release."""
    try:
        old = json.loads(STORE.read_text())
    except (OSError, ValueError):
        return
    if not isinstance(old, dict):
        return
    for key, name in old.items():
        if not isinstance(name, str) or not NAME.match(name):
            continue
        if key in forms("lint.php.stand_key"):
            key = STAND
        if jdi_machine.service(_sid(key)) is None:
            _put(key, name)


def _put(key, name):
    now = time.time()
    jdi_machine.put_service(_sid(key), {
        "kind": "php", "version": None, "owner": "user", "source": {"container": name}, "container": name,
        "connect": {}, "project": None if key == STAND else key, "consent": None, "checked": now, "last_used": now})


def _saved(key):
    row = jdi_machine.service(_sid(key))
    name = row.get("container") if row and row.get("owner") == "user" and row.get("kind") == "php" else None
    return name if isinstance(name, str) and NAME.match(name) else None


def running():
    try:
        out = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return out.stdout.split() if out.returncode == 0 else []


def has_php(name):
    try:
        return subprocess.run(["docker", "exec", name, "php", "-v"], capture_output=True, timeout=20).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def mounts_project(name, project: Path):
    try:
        mounts = json.loads(subprocess.check_output(["docker", "inspect", name, "--format", "{{json .Mounts}}"], timeout=20))
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError):
        return False
    for m in mounts:
        src = Path(m.get("Source", ""))
        if src != Path("/") and (project == src or src in project.parents):
            return True
    return False


def ask(what, candidates):
    if not sys.stdin.isatty() or not candidates:
        return None
    print(f"PHP container for {what} — several running containers mount it:", file=sys.stderr)
    for i, c in enumerate(candidates, 1):
        print(f"  {i}. {c}", file=sys.stderr)
    answer = input("number or name (empty — cancel): ").strip()
    if answer.isdigit() and 1 <= int(answer) <= len(candidates):
        return candidates[int(answer) - 1]
    return answer if answer in candidates else None


def _jdi(project):
    """The shared `php` service of `jdi/`: its container name, or None with the reason in `_why`."""
    try:
        info = run_env.ensure_service(SERVICE, "php", build=str(DOCKERFILE), volumes=["php:/jdi"])
    except run_env.Refuse as e:
        _why.append(str(e))
        return None
    return info.get("container")


def resolve(project: Path | None = None, explicit: str | None = None, interactive=True):
    """Container name or None (then — hint())."""
    del _why[:]
    given = explicit or os.environ.get("PHP_CONTAINER") or os.environ.get("DF_CONTAINER")  # DF_CONTAINER — selfcheck.py --container
    if given:
        if not NAME.match(given):
            _why.append(f"container name {given!r} is not a valid Docker name")
            return None
        if project and not project.is_dir():
            return None
        why = untrusted(project) if project else None
        if why:
            _why.append(why)
            return None
        if created._labels_ok(given) or (project and mounts_project(given, project.resolve())):
            return given
        _why.append(f"container {given!r} is not ours (no compose project `jdi` and `jdi.run` labels)"
                    + (" and does not mount the project" if project else "") + " — not used")
        return None
    if project and not project.is_dir():
        return None
    why = untrusted(project) if project else None
    if why:
        _why.append(why)
        return None
    if project and _trusted():
        _migrate()
        proj = project.resolve()
        key = str(proj)
        names = running()
        saved = _saved(key)
        if saved and saved in names and mounts_project(saved, proj):
            return saved
        mounted = [n for n in names if NAME.match(n) and has_php(n) and mounts_project(n, proj)]
        choice = mounted[0] if len(mounted) == 1 else (ask(f"project {project}", mounted) if interactive else None)
        if choice:
            _put(key, choice)
            return choice
    return _jdi(project)


def hint(project: Path | None = None):
    if project and not project.is_dir():
        return f"project directory {project} does not exist"
    what = f"project {project}" if project else "the framework stand"
    why = "; ".join(dict.fromkeys(_why)) or "no reason recorded"
    return (f"PHP container for {what} not available: {why}. The service `php` of `jdi/` needs docker and a chosen folder "
            f"(`python3 modules/software/run_env.py docker-dir <folder>`); or --container <name> / PHP_CONTAINER=<name>")


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("stand", "project"):
        print(__doc__, file=sys.stderr)
        return 2
    args = sys.argv[1:]
    explicit = None
    if "--container" in args:
        i = args.index("--container")
        explicit = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
        if not explicit:
            print(__doc__, file=sys.stderr)
            return 2
    if args[0] == "project" and len(args) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    project = Path(args[1]) if args[0] == "project" else None
    name = resolve(project, explicit)
    if not name:
        print(hint(project), file=sys.stderr)
        return 2
    print(name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
