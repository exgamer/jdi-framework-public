"""Machine-local map of systems — the one reader and writer of `systems.json` in the JDI state directory
(`approaches/process/systems.md#local`).

Library, no command line: `tools/systems/systems.py local …` (and `install.sh --systems`) runs the actions,
`systems.py show` and the startup overview read the rows of a project (`rows`).
`systems.json`: {system: {components: {id: {project (a registered project), path (a folder inside it), role}},
links: [{from, to, channel, contract?}]}} — `from` calls `to`.
"""

import json
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS / "data"))
sys.path.insert(0, str(TOOLS / "install"))
from jdi_state import locked, state_dir  # noqa: E402
from registry import list_projects  # noqa: E402

SLUG = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
CONTRACT = re.compile(r"[\w./-]{1,160}")
ACTIONS = ("create", "attach", "link", "unlink", "detach", "drop")


def read_systems():
    try:
        data = json.loads((state_dir() / "systems.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("expected a map of systems")
    return data


def _mine(project, component):
    return project in (Path(component["project"]), Path(component["project"]) / component["path"])


def project_systems(project, systems):
    project = Path(project).resolve()
    return {name: system for name, system in systems.items()
            if any(_mine(project, c) for c in system["components"].values())}


def rows(project, systems=None):
    """Links of the project's components from its side: {system, component, peer, direction (out | in), channel,
    contract} — the same direction words as the rows of `docs/systems.md`."""
    project = Path(project).resolve()
    out = []
    for name, system in sorted(project_systems(project, read_systems() if systems is None else systems).items()):
        mine = {cid for cid, c in system["components"].items() if _mine(project, c)}
        for link in system["links"]:
            for side, peer, direction in ((link["from"], link["to"], "out"), (link["to"], link["from"], "in")):
                if side in mine and peer not in mine:
                    out.append({"system": name, "component": side, "peer": peer, "direction": direction,
                                "channel": link["channel"], "contract": link.get("contract", "")})
    return out


def brief(row):
    contract = f" {row['contract']}" if row["contract"] else ""
    return f"local:{row['system']} {row['component']} {row['direction']} {row['peer']} — {row['channel']}{contract}"


def resolve(query, systems, projects):
    """Find a project or component by name, with exact matches first."""
    candidates = {}
    for project in projects:
        path = Path(project)
        if path.is_dir():
            candidates[path] = {"project": project, "path": ".", "components": []}
    for system, data in systems.items():
        for name, component in data["components"].items():
            project, relative = component["project"], component["path"]
            path = Path(project) / relative
            if project in projects and path.is_dir():
                row = candidates.setdefault(path, {"project": project, "path": relative, "components": []})
                row["components"].append({"system": system, "name": name, "role": component["role"]})
    exact, partial = [], []
    needle = query.strip().casefold()
    for path, row in sorted(candidates.items()):
        names = [path.name.casefold(), str(path).casefold(), *(c["name"].casefold() for c in row["components"])]
        if needle in names:
            exact.append({**row, "match": "exact"})
        elif needle and any(needle in name for name in names if name != str(path).casefold()):
            partial.append({**row, "match": "partial"})
    return exact or partial


def change(action, system, component=None, project=None, role=None, path=".", source=None, target=None,
           channel=None, contract=None):
    """One write under the lock; returns a line for the user."""
    folder = state_dir()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / "systems.lock").open("a+b") as handle, locked(handle):
        systems = read_systems()
        if action == "create":
            made = system not in systems
            systems.setdefault(system, {"components": {}, "links": []})
            line = f"system {system} {'created' if made else 'already exists'}"
        else:
            if system not in systems:
                raise LookupError(f"unknown system: {system}")
            data = systems[system]
            components = data["components"]
            if action == "drop":
                del systems[system]
                line = f"system {system} removed"
            elif action == "attach":
                root = Path(project).expanduser().resolve()
                if str(root) not in list_projects():
                    raise ValueError(f"project is not registered: {root}")
                folder_ = (root / path).resolve()
                if not folder_.is_relative_to(root) or not folder_.is_dir():
                    raise ValueError("component path must be a directory inside the project")
                components[component] = {"project": str(root), "path": folder_.relative_to(root).as_posix(),
                                         "role": role}
                line = f"component {component} → {root.name}/{components[component]['path']} ({role})"
            elif action == "detach":
                if components.pop(component, None) is None:
                    raise LookupError(f"unknown component: {component}")
                before = len(data["links"])
                data["links"] = [x for x in data["links"] if component not in (x["from"], x["to"])]
                line = f"component {component} removed with {before - len(data['links'])} link(s)"
            else:
                if source == target or any(c not in components for c in (source, target)):
                    raise ValueError("a link needs two distinct components of the system")
                if action == "unlink":
                    before = len(data["links"])
                    data["links"] = [x for x in data["links"] if not (x["from"] == source and x["to"] == target
                                     and (channel is None or x["channel"] == channel))]
                    if before == len(data["links"]):
                        raise LookupError(f"no link {source} → {target}")
                    line = f"{before - len(data['links'])} link(s) {source} → {target} removed"
                else:
                    if contract and not CONTRACT.fullmatch(contract):
                        raise ValueError("contract must be a name or path")
                    row = {"from": source, "to": target, "channel": channel, **({"contract": contract} if contract else {})}
                    made = row not in data["links"]
                    if made:
                        data["links"].append(row)
                    line = f"{source} → {target} {channel}{' ' + contract if contract else ''}: " + \
                           ("linked" if made else "already linked")
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as tmp:
            pending = Path(tmp.name)
            try:
                json.dump(systems, tmp, ensure_ascii=False, indent=2, sort_keys=True)
                tmp.write("\n")
                tmp.close()
                pending.replace(folder / "systems.json")
            finally:
                pending.unlink(missing_ok=True)
    return line
