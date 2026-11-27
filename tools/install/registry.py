#!/usr/bin/env python3
"""Local registry shared by the JDI command-line and browser installers."""

import argparse
import fcntl
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
from jdi_state import state_dir  # noqa: E402


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_projects(path):
    try:
        data = read_json(path)
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict) or any(not isinstance(row, dict) for row in data.values()):
        raise ValueError(f"invalid JDI project registry: {path}")
    return data


def describe(project):
    framework = project / ".jdi" / "framework"
    if framework.is_symlink() and (framework / "core" / "modules.md").is_file():
        clone = framework.resolve()
        try:
            version = read_json(clone / "version.json")
        except FileNotFoundError:
            version = {}
        stamp = {"clone": str(clone), "version": version.get("version")}
        mode = "link"
    else:
        try:
            stamp = read_json(framework / "VERSION")
        except FileNotFoundError:
            raise ValueError(f"no JDI installation in {project}") from None
        mode = "copy"
    try:
        rows = read_json(project / ".jdi" / "modules.json")
    except FileNotFoundError:
        rows = []
    if isinstance(rows, dict):
        rows = rows.get("modules", [])
    names = [row.get("name") if isinstance(row, dict) else row for row in rows]
    modules = stamp.get("modules") or [name for name in names if isinstance(name, str)]
    runtimes = []
    for name in modules:
        try:
            manifest = read_json(framework / "modules" / name / "module.json")
        except FileNotFoundError:
            continue
        if manifest.get("kind") == "runtime":
            runtimes.append(name)
    return {
        "mode": mode,
        "clone": stamp.get("clone"),
        "version": stamp.get("version"),
        "source": stamp.get("source"),
        "modules": modules,
        "runtimes": runtimes,
    }


def list_projects():
    return read_projects(state_dir() / "projects.json")


def change_projects(updates):
    folder = state_dir()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "projects.json"
    with (folder / "projects.lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        projects = read_projects(path)
        for project, row in updates.items():
            if row is None:
                projects.pop(project, None)
            else:
                projects[project] = row
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as tmp:
            pending = Path(tmp.name)
            try:
                json.dump(projects, tmp, indent=2, ensure_ascii=False, sort_keys=True)
                tmp.write("\n")
                tmp.close()
                pending.replace(path)
            finally:
                pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("list", "register", "remove"))
    parser.add_argument("projects", type=Path, nargs="*")
    args = parser.parse_args()
    if (args.action == "list") == bool(args.projects):
        parser.error("list takes no project paths; register and remove require project paths")
    try:
        if args.action == "list":
            print(json.dumps(list_projects(), ensure_ascii=False, indent=2))
        else:
            paths = [project.resolve() for project in args.projects]
            change_projects({str(path): describe(path) if args.action == "register" else None for path in paths})
    except (OSError, ValueError) as exc:
        parser.exit(1, f"JDI project registry: {exc}\n")


if __name__ == "__main__":
    main()
