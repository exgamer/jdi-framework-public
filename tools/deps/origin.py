#!/usr/bin/env python3
"""Where a dependency comes from — by the lock file, no network: runtime or dev only, direct or transitive, and the
chain from a direct dependency of the project («who brought it»). Read by the system audit's `scan` phase (`/jdi-audit`) for each
`dependency-risk` row (trivy of `tools/scan/scan.py`, the stack's own audit): a dev-only package is not shipped, a transitive one is fixed by
an override, not by an update of the project's own requirement.

  origin.py <project folder> <package> [<version>]   — one JSON line: {"manager", "dev", "direct", "chain"}; exit 2 — no
                                                       lock file read or the package not in it

Lock files (the first found in the folder): `pnpm-lock.yaml` (v5–v9: `importers` or the top-level `dependencies`,
`devDependencies`; `snapshots` or `packages` → `dependencies`), `package-lock.json` (v2+: `packages`, the roots — the root's and
the workspaces' requirements, a workspace link → its folder; a dependency resolved as Node does — the nearest `node_modules` up the path), `composer.lock` (`packages`,
`packages-dev`, `require`; the roots — `require`/`require-dev` of `composer.json`). `yarn.lock` — not read (no dev
flag; the package stays without the note). Runtime — reachable from a runtime root; dev — only from dev roots.
"""
from __future__ import annotations

import json
import re
import sys
from collections import deque
from pathlib import Path

LOCKS = ("pnpm-lock.yaml", "package-lock.json", "composer.lock")
OVERRIDE = {"pnpm": "`pnpm.overrides` (package.json)", "npm": "`overrides` (package.json)",
            "composer": "`composer update {top} --with-dependencies`"}  # the one place; `{top}` — the direct dependency


def yaml_map(text: str) -> dict:
    """The mappings of a lock file's YAML — block style only (what pnpm writes): «key:» opens a mapping, «key: value» —
    a string; flow values (`{…}`, `[…]`) and list items stay strings or are skipped; quotes stripped from keys."""
    root: dict = {}
    stack = [(-1, root)]
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith(("#", "- ")):
            continue
        ind = len(raw) - len(raw.lstrip(" "))
        m = re.match(r"\s*('(?:[^']|'')*'|\"[^\"]*\"|[^:]+?):(?:\s+(.*))?$", raw)
        if not m:
            continue
        key = m.group(1).strip()
        key = key[1:-1].replace("''", "'") if key[:1] in ("'", '"') else key
        while stack and stack[-1][0] >= ind:
            stack.pop()
        parent = stack[-1][1]
        val = (m.group(2) or "").strip()
        if val:
            parent[key] = val.strip("'\"")
        else:
            parent[key] = {}
            stack.append((ind, parent[key]))
    return root


def plain(ver: str) -> str:
    """«5.3.1(peer@1)» (v6+), «5.3.1_peer@1» (v5) → «5.3.1»; «/name@1.0.0» keys — handled by the caller."""
    v = str(ver).split("(", 1)[0].strip()
    return re.sub(r"^(\d[^_]*)_.*", r"\1", v)  # «_» only after a version: an alias «string_decoder@1.3.0» keeps it


def pnpm(folder: Path) -> tuple[dict, set, set, dict]:
    """(graph {node: [nodes]}, runtime roots, dev roots, {node: name}) of `pnpm-lock.yaml`."""
    data = yaml_map((folder / "pnpm-lock.yaml").read_text(encoding="utf-8"))
    names: dict = {}

    def node(name: str, ver) -> str:
        v = ver.get("version", "") if isinstance(ver, dict) else str(ver)
        if v.startswith(("link:", "file:", "workspace:")):
            return ""
        v = plain(v)
        if v.startswith("npm:"):  # an alias: «npm:real@1.0.0»
            name, _, v = v[4:].rpartition("@")
        elif "@" in v.lstrip("/")[1:] and not v.lstrip("/")[:1].isdigit():  # an alias (v6, v9): «/real@1.0.0», «real@1.0.0»
            name, _, v = v.lstrip("/").rpartition("@")
        n = f"{name}@{plain(v)}"
        names[n] = name
        return n

    def key_node(key: str) -> str:
        k = key.lstrip("/")
        v5 = re.match(r"((?:@[^/]+/)?[^/@]+)/(\d[^/]*)$", k)  # v5: «/name/1.0.0_peer@1», «/@scope/name/1.0.0»
        if v5:
            name, v = v5.groups()
        else:  # «name@1.0.0», «@scope/name@1.0.0(peer)»
            i = k.find("@", 1)
            name, v = (k[:i], k[i + 1:]) if i > 0 else (k, "")
        n = f"{name}@{plain(v)}"
        names[n] = name
        return n

    importers = data.get("importers") if isinstance(data.get("importers"), dict) else {".": data}
    run, dev = set(), set()
    for imp in importers.values():
        if not isinstance(imp, dict):
            continue
        for sect, into in (("dependencies", run), ("optionalDependencies", run), ("devDependencies", dev)):
            for name, ver in (imp.get(sect) or {}).items():
                n = node(name, ver)
                if n:
                    into.add(n)
    graph: dict = {}
    for sect in ("snapshots", "packages"):
        for key, body in (data.get(sect) or {}).items():
            if not isinstance(body, dict):
                continue
            deps = {**(body.get("dependencies") or {}), **(body.get("optionalDependencies") or {})}
            kids = [node(name, ver) for name, ver in deps.items()]
            graph.setdefault(key_node(key), [])
            graph[key_node(key)] += [k for k in kids if k]
    return graph, run, dev, names


versions: dict = {}  # npm: {path: version} — a package can have several copies


def npm(folder: Path) -> tuple[dict, set, set, dict]:
    pk = json.loads((folder / "package-lock.json").read_text(encoding="utf-8")).get("packages") or {}

    def resolve(parent: str, name: str) -> str:
        p = parent
        while True:
            cand = (p + "/" if p else "") + "node_modules/" + name
            if cand in pk:
                return cand
            if not p:
                return ""
            p = p.rsplit("/node_modules/", 1)[0] if "/node_modules/" in p else ""

    names = {p: p.rsplit("node_modules/", 1)[-1] for p in pk if p}
    run, dev = set(), set()
    for p, b in pk.items():  # the root and the workspaces (a path without node_modules/): their requirements are roots
        if "node_modules/" in p or not isinstance(b, dict):
            continue
        run |= {resolve(p, n) for n in {**(b.get("dependencies") or {}), **(b.get("optionalDependencies") or {})}}
        dev |= {resolve(p, n) for n in b.get("devDependencies") or {}}
    graph = {p: [resolve(p, n) for n in {**(b.get("dependencies") or {}), **(b.get("optionalDependencies") or {})}]
             + ([b["resolved"]] if b.get("link") and b.get("resolved") in pk else [])  # a workspace link → its folder
             for p, b in pk.items() if p and isinstance(b, dict)}
    versions.update({p: str(b.get("version", "")) for p, b in pk.items() if isinstance(b, dict)})
    return {k: [x for x in v if x] for k, v in graph.items()}, run - {""}, dev - {""}, names


def composer(folder: Path) -> tuple[dict, set, set, dict]:
    lock = json.loads((folder / "composer.lock").read_text(encoding="utf-8"))
    try:
        cj = json.loads((folder / "composer.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cj = {}
    pkgs = {str(p.get("name", "")).lower(): p for key in ("packages", "packages-dev") for p in lock.get(key) or []}
    names = {n: n for n in pkgs}
    real = lambda reqs: {n.lower() for n in reqs or {} if n.lower() in pkgs}  # noqa: E731 — php, ext-* are not packages
    graph = {n: sorted(real(p.get("require"))) for n, p in pkgs.items()}
    return graph, real(cj.get("require")), real(cj.get("require-dev")), names


READ = {"pnpm-lock.yaml": ("pnpm", pnpm), "package-lock.json": ("npm", npm), "composer.lock": ("composer", composer)}


def path_to(graph: dict, roots: set, hit) -> list | None:
    """The shortest chain from a root to a node `hit` accepts; None — not reachable."""
    prev, q = {r: None for r in roots}, deque(sorted(roots))
    while q:
        n = q.popleft()
        if hit(n):
            out = []
            while n is not None:
                out.append(n)
                n = prev[n]
            return out[::-1]
        for k in graph.get(n, []):
            if k not in prev:
                prev[k] = n
                q.append(k)
    return None


def origin(folder: Path, package: str, version: str = "") -> dict | None:
    """{"manager", "dev", "direct", "chain": [names from a direct dependency to the package]} or None."""
    lock = next((x for x in LOCKS if (folder / x).is_file()), None)
    if not lock:
        return None
    manager, read = READ[lock]
    try:
        versions.clear()
        graph, run, dev, names = read(folder)
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    want, ver = package.lower() if manager == "composer" else package, plain(version).lstrip("v")
    hit = lambda n: names.get(n) == want and (not ver or manager == "composer" or n.endswith("@" + ver)  # noqa: E731
                                              or versions.get(n, "").lstrip("v") == ver)
    for roots, is_dev in ((run, False), (dev, True)):
        chain = path_to(graph, roots, hit)
        if chain:
            return {"manager": manager, "dev": is_dev, "direct": len(chain) == 1, "chain": [names.get(n, n) for n in chain]}
    return None


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    got = origin(Path(sys.argv[1]), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    if got is None:
        return 2
    print(json.dumps(got, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
