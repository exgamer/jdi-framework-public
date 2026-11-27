#!/usr/bin/env python3
"""Print a bounded JDI session overview from module manifests."""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

import manifest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "systems"))
from local_map import rows as local_rows  # noqa: E402

LIMIT = 2200
GROUP_ITEMS = 20
CAPABILITIES = (
    ("lint.engine", "framework analyzers"),
    ("verify.commands", "project or result checks"),
    ("layers.check", "layer checks"),
    ("scanners", "external scanners"),
    ("chain", "direction-specific workflows"),
    ("test.ui", "UI tests"),
    ("ui.look", "visual checks"),
    ("design.roles", "design roles"),
    ("tracker.issue", "tracker tasks"),
    ("host.mr", "merge request review"),
    ("nav.code", "IDE navigation"),
    ("pdf.render", "PDF rendering"),
    ("runtime.launch", "session launch"),
)


def label(value):
    return re.sub(r"[^\w .+→/-]", "?", str(value))[:80]


def short_list(values, limit=GROUP_ITEMS):
    values = list(dict.fromkeys(values))
    shown = ", ".join(label(value) for value in values[:limit])
    return shown + (f", … (+{len(values) - limit})" if len(values) > limit else "")


def overview(project: Path) -> str:
    project = project.resolve()
    installed = project / ".jdi" / "framework"
    workshop = project == manifest.ROOT and (project / "maintain/publish.json").is_file()
    if not workshop and not installed.is_dir():
        return ""

    modules = manifest.manifests()
    version, _ = manifest.contract()
    broken = []
    if workshop:
        active = sorted(modules)
        title = f"JDI workshop · contract {version} · {len(active)} source modules."
        detail = [
            "Core and process own the contract. Manifests declare dependencies and slots. "
            "The installer assembles chains. Skills coordinate roles and tools. Maintenance checks and publishes the framework.",
        ]
        inspect = ("Full architecture: python3 maintain/tools/check/architecture.py --map\n"
                   "Local framework feedback: ./install.sh --logs report")
    else:
        names, source = manifest.project_modules(project, modules)
        selected = list(dict.fromkeys(names))
        active = []
        for name in selected:
            try:
                active.extend(manifest.chain(name, modules))
            except ValueError:
                broken.append(name)
        active = sorted(set(active))
        title = f"JDI project {label(project.name)} · contract {version} · modules from {source}."
        detail = ["Entry points: jdi, jdi-fix, jdi-review. Follow project rules in AGENTS.md when present."]
        try:
            near = local_rows(project)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            near = []
        if near:
            detail.append("Local systems: " + short_list([r["system"] for r in near], 5) + ". Linked: "
                          + short_list([f"{r['direction']} {r['peer']}" for r in near], 8) + ". "
                          "Links: python3 .jdi/framework/tools/systems/systems.py show .; "
                          "linking by name: .jdi/framework/approaches/process/systems.md#link-by-name.")
        if broken:
            detail.append("Module chains need attention: " + short_list(broken) + ".")
        if (project / ".jdi/map/map.json").is_file():
            detail.append("Saved project code map: .jdi/map/map.json. Inspect a specific area when needed.")
        inspect = "Effective slots: python3 .jdi/framework/tools/modules/slots.py --project ."

    groups = defaultdict(list)
    links = []
    offered = set()
    commands = []
    for name in active:
        item = modules[name]
        groups[item["kind"]].append(name)
        links.extend(f"{parent} → {name}" for parent in item.get("requires", []))
        slots = item.get("slots", {})
        offered.update(slot for slot, value in slots.items() if value)
        if not workshop:
            commands.extend(role for role, _, agent in manifest.role_names(slots.get("roles", []))
                            if role and not agent)
    detail.extend(f"{label(kind)}: {short_list(names)}" for kind, names in sorted(groups.items()))
    available = [text for slot, text in CAPABILITIES if slot in offered]
    if available:
        detail.append("Declared capabilities: " + ", ".join(available) + ".")
    if commands:
        detail.append("Module skills: " + short_list(sorted(commands)) + ".")
    if links:
        detail.append("Dependencies (required → dependent): " + short_list(links, 24) + ".")
    body = "\n".join([title, *detail])
    budget = LIMIT - len(inspect) - 3
    if len(body) > budget:
        body = body[:budget].rsplit("\n", 1)[0] + "\n…"
    return body + "\n" + inspect


def startup_overview(project: Path) -> str:
    """An invalid manifest can be diagnosed separately. A hook still returns its other context."""
    try:
        return overview(project)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "JDI could not load the module overview. Check the project module list and dependencies."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", nargs="?", type=Path, default=Path.cwd())
    args = parser.parse_args()
    result = overview(args.project)
    if result:
        print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
