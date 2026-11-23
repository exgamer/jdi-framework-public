#!/usr/bin/env python3
"""Go SDK part of the project map — `map.build` slot (schema — core `tools/map/README.md`); read after the `go` module
part («layers» assembly): adds the SDK module wiring layout and entries the language does not see.

  map.py <project>   stdout — part JSON: layout `internal/app/bootstrap/` and `internal/console/bootstrap/` (layer
                     `registration`, `structure.md#registration`) from the root of each Go module (monorepo — as in the
                     `go` part), entries — consumer queues (`consumer_registry.go` and the package `enum.go`)
"""
import json
import os
import re
import sys
from pathlib import Path

RULE = r"internal/(?:app|console)/bootstrap/(?P<domain>[\w-]+)/(?P<module>[\w-]+)/"
QUEUE = re.compile(r'^\s*(\w*Queue)\s*=\s*"([^"]+)"', re.M)
SKIP = {"vendor", "testdata", "node_modules"}


def module_roots(project: Path) -> list[str]:
    """Directories with go.mod from the root (`.` — root), nested ones first."""
    out = []
    for top, dirs, files in os.walk(project):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith((".", "_"))]
        if "go.mod" in files:
            out.append(Path(os.path.relpath(top, project)).as_posix())
    return sorted(out or ["."], key=lambda d: (-len(d), d))


def main():
    project = Path(sys.argv[1]).resolve()
    layout, entries = [], []
    for d in module_roots(project):
        head = "^" if d == "." else f"^(?P<root>{re.escape(d)})/"
        layout.append({"match": head + RULE, "layer": "registration", "join": True})
        base = project if d == "." else project / d
        for f in sorted((base / "internal" / "entrypoints").glob("**/consumer_registry.go")):
            rel = f.relative_to(project).as_posix()
            try:  # queue constants — the registry file or the package enum.go (conventions.md item 13)
                text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in (f, f.with_name("enum.go")) if p.is_file())
            except OSError:
                continue
            for m in QUEUE.finditer(text):
                if not m.group(1).endswith("RetryQueue"):  # retry queue without a reader
                    entries.append({"kind": "consumer", "name": m.group(2), "file": rel})
    print(json.dumps({"entries": entries, "layout": layout, "inputs": [".go"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
