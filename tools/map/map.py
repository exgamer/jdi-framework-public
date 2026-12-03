#!/usr/bin/env python3
"""Project map (`approaches/process/code-navigation.md`, «Project map»): built by a script, not by the model.

  map.py build <project> [--with M,…] — commands of the project modules' `map.build` slot («layers» assembly; `--with` —
                                        modules added to the project's own, kept in the header for rebuilds), parts
                                        merged → <project>/.jdi/map/map.json (header — HEAD, input hash, parts)
  map.py index <project>              — index: one line per module (purpose, main types, entry points, layers)
  map.py show <project> <module|file> — module section: files by layer, types and methods, implementations, entries, links
  map.py show <project> tables|env    — tables with columns (SQL migrations, parts) or environment variable names
                                        (example env files, parts; never `.env`, never values) — `dbenv.py`
  map.py show <project> calls         — outbound HTTP calls: method, path, the env variable of the address, credentials sent

Part and map schema — `tools/map/README.md`. The map is behind the tree (content of files the generators read, or the
slot commands) — `index` and `show` rebuild it themselves; a part failed — the map is incomplete: a warning on every
call and a rebuild attempt. One build per project at a time (a lock, like `tools/selfcheck/selfcheck.py`).
No slot in the project modules — no map: «skip: Grep/Read» (`core/modules.md`, «Slots»).
Output is limited: index — up to 60 lines, section — up to 150 (the rest — as a number, with a hint).
Exit code: 0 — ok (incomplete map too — with a warning); 1 — no part was built, module or file not found;
2 — no `map.build` slot.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))
from manifest import chain, manifests, project_modules  # noqa: E402
from workdir import task_prefixes, work_path  # noqa: E402
from terms import forms  # noqa: E402 — tools/lang, on the path via manifest
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dbenv  # noqa: E402 — tables and environment variables

CACHE = Path.home() / ".cache" / "jdi"
MAP = Path(".jdi") / "map" / "map.json"
SCHEMA = 2
TASK_DIRS = task_prefixes()  # task folders, new and old layout — artifacts, not project code
SKIP_DIRS = {"node_modules", "vendor", ".git", ".claude", ".jdi", ".opencode"}  # walk without git; task folders — TASK_DIRS
EXCLUDE = [":(exclude).claude", ":(exclude).jdi", ":(exclude).opencode", *(f":(exclude){p.rstrip('/')}" for p in TASK_DIRS)]
NOT_PROJECT = (".jdi/", ".claude/", ".opencode/", *TASK_DIRS)  # install copies and task artifacts — not project code
TAIL = 300
INDEX_LINES, SECTION_LINES = 60, 150
NO_SLOT = "no map: the project modules have no map.build slot — skip: Grep/Read (core/modules.md, «Slots»)"
TYPES_IN_INDEX, METHODS_IN_SECTION, ABOUT_IN_INDEX = 6, 8, 80
STORE, STORE_IN_INDEX, COLUMNS_IN_SECTION = ("tables", "env"), 12, 20  # tables and env vars (`dbenv.py`): index line, section


def git(project: Path, *args) -> str | None:
    r = subprocess.run(["git", *args], cwd=project, capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def tree_state(project: Path, inputs: list[str] | None) -> tuple[str, str]:
    """(HEAD, input hash): content of files the generators read (name endings `inputs` of parts; None — all), except
    `.claude/` and task folders (`TASK_DIRS`). Git — index blobs, the unstaged diff and new files (a commit without input changes
    does not age the map); no git — a walk by mtime and size without `node_modules`, `vendor`, `.git`."""
    head = (git(project, "rev-parse", "HEAD") or "").strip()
    h = hashlib.sha1()
    if head or git(project, "rev-parse", "--git-dir") is not None:
        spec = ["--", *([f"*{s}" for s in inputs] if inputs else ["."]), *EXCLUDE]
        h.update((git(project, "ls-files", "-s", *spec) or "").encode())
        h.update((git(project, "diff", "--no-ext-diff", *spec) or "").encode())
        new = (git(project, "ls-files", "--others", "--exclude-standard", *spec) or "").split("\n")
        for f in sorted(x for x in new if x):
            p = project / f
            try:
                h.update(f.encode() + b"\0" + hashlib.sha1(p.read_bytes()).digest())
            except OSError:
                h.update(f.encode() + b"\0?")
        return head or "no commit", h.hexdigest()[:16]
    for top, dirs, files in os.walk(project):
        rel = os.path.relpath(top, project)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and Path(rel, d).as_posix() + "/" not in TASK_DIRS)
        for name in sorted(files):
            if inputs and not name.endswith(tuple(inputs)):
                continue
            try:
                st = os.stat(os.path.join(top, name))
            except OSError:
                continue
            h.update(f"{rel}/{name}\0{st.st_mtime_ns}\0{st.st_size}\0".encode())
    return "no git", h.hexdigest()[:16]


def added(project: Path) -> list[str]:
    """Modules a build was asked to add (`build --with`), kept in the map header: a rebuild keeps them."""
    try:
        return [str(x) for x in json.loads((work_path(project, "map") / "map.json").read_text(encoding="utf-8")).get("with") or []]
    except (OSError, ValueError, AttributeError):
        return []


def build_commands(project: Path, extra: list[str] | None = None) -> list[tuple[str, str]]:
    """[(module, command)] of the `map.build` slot by the project's stack chains, general to specific («layers» assembly);
    `extra` — modules added to the project's own (`build --with`; None — the ones the saved map was built with)."""
    allm = manifests()
    names, _ = project_modules(project, allm)
    tops = [n for n in names if allm.get(n, {}).get("kind") in ("stack", "direction")]
    tops += [n for n in (added(project) if extra is None else extra) if n in allm and n not in tops]
    out = []
    for top in tops:
        try:
            ch = chain(top, allm)
        except ValueError:
            continue
        for n in ch:
            for c in allm[n].get("slots", {}).get("map.build", []):
                if (n, c) not in out:
                    out.append((n, c))
    return out


def signature(cmds: list, project: Path) -> str:
    """Slot commands and generator version (this file and the scripts from the commands): changed — the map is behind."""
    h = hashlib.sha1(json.dumps(cmds).encode() + Path(__file__).read_bytes() + Path(dbenv.__file__).read_bytes())
    for _, c in cmds:
        for w in shlex.split(fill(c, project)):
            p = Path(w)
            if p.suffix in (".py", ".go") and p.is_file():
                h.update(p.read_bytes())
                for extra in sorted(p.parent.glob(p.stem + "/*.go")):  # helper source next to the script
                    h.update(extra.read_bytes())
    return h.hexdigest()[:10]


def fill(cmd: str, project: Path) -> str:
    """Slot command → shell line: comment after «  #» dropped, {DF} and <project root> substituted."""
    cmd = cmd.split("  #")[0].strip().replace("{DF}", shlex.quote(str(DF)))
    for f in forms("placeholder.project"):
        cmd = cmd.replace(f, shlex.quote(str(project)))
    return cmd


def lock(project: Path):
    """Exclusive lock of the project's map build (waits for another process)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = open(CACHE / f"map-{hashlib.sha1(str(project).encode()).hexdigest()[:10]}.lock", "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("waiting: another process is building this project's map", flush=True)
        fcntl.flock(f, fcntl.LOCK_EX)
    return f


def merge(parts: list[dict]) -> dict:
    """Parts from the general module to the specific: units — by file (lists merged, strings — from the specific), entries
    and notes — without duplicates, layout rules — the specific module first, `rank` and `main_layer` — from the
    specific; `inputs` — union (a part without the field — all files); `calls`, `fields` — without duplicates."""
    units, entries, layout, notes, inputs, rank, main_layer, calls, fields = {}, [], [], [], [], [], "", [], []
    for part in parts:
        for n in part.get("notes", []):
            if n not in notes:
                notes.append(n)
        if inputs is not None:
            inputs = None if not part.get("inputs") else inputs + [x for x in part["inputs"] if x not in inputs]
        rank = part.get("rank") or rank
        main_layer = part.get("main_layer") or main_layer
        for u in part.get("units", []):
            if u["file"].startswith(NOT_PROJECT):
                continue
            cur = units.setdefault(u["file"], {"file": u["file"]})
            for k, v in u.items():
                if isinstance(v, list):
                    have = cur.setdefault(k, [])
                    have += [x for x in v if x not in have]
                elif v not in (None, ""):
                    cur[k] = v
        for e in part.get("entries", []):
            if e not in entries and not e.get("file", "").startswith(NOT_PROJECT):
                entries.append(e)
        layout = part.get("layout", []) + layout
        calls += [c for c in part.get("calls", []) if c not in calls and not c.get("file", "").startswith(NOT_PROJECT)]
        seen = {(f["file"], f.get("type"), f["name"], f.get("line")) for f in fields}
        for f in part.get("fields", []):
            k = (f.get("file", ""), f.get("type"), f.get("name", ""), f.get("line"))
            if f.get("name") and k not in seen and not k[0].startswith(NOT_PROJECT):
                seen.add(k)
                fields.append(f)
    return {"units": units, "entries": entries, "layout": layout, "notes": notes, "inputs": inputs, "rank": rank,
            "main_layer": main_layer, "calls": calls, "fields": fields}


def assign(merged: dict) -> dict:
    """Map modules: file → module by layout rules (root/domain/module and layer), otherwise — the file's directory."""
    rules = [(re.compile(r["match"]), r.get("layer", ""), r.get("join", False)) for r in merged["layout"]]
    owner = {}

    def match(f, joined):
        for rx, layer, join in rules:
            if join != joined:
                continue
            m = rx.search(f)
            if m:
                g = m.groupdict()
                mid = "/".join(x for x in (g.get("root"), g.get("domain"), g.get("module")) if x) or m.group(0).rstrip("/")
                return mid, layer
        return None

    for f in merged["units"]:
        owner[f] = match(f, False)
    domain_ids = {o[0] for o in owner.values() if o}
    for f in merged["units"]:
        if not owner[f]:
            j = match(f, True)
            owner[f] = j if j and j[0] in domain_ids else (os.path.dirname(f) or ".", "")
    mods = {}
    for f, (mid, layer) in owner.items():
        m = mods.setdefault(mid, {"id": mid, "domain": mid in domain_ids, "layers": {}, "about": "", "entries": [],
                                  "uses": set()})
        m["layers"].setdefault(layer, []).append(f)
    for m in mods.values():
        m["about"] = about(m, merged["units"], merged["rank"], merged["main_layer"])
    dirs = {}
    for f, (mid, _) in owner.items():
        dirs.setdefault(os.path.dirname(f), set()).add(mid)
    for f, u in merged["units"].items():
        mid = owner[f][0]
        for imp in u.get("imports", []):
            for other in owner.get(imp, (None,))[:1] if imp in owner else dirs.get(imp, ()):
                if other and other != mid:
                    mods[mid]["uses"].add(other)
    for e in merged["entries"]:
        mid = owner.get(e.get("file"), (None,))[0] or (os.path.dirname(e.get("file", "")) or ".")
        mods.setdefault(mid, {"id": mid, "domain": False, "layers": {}, "about": "", "entries": [], "uses": set()})
        mods[mid]["entries"].append(e)
    for m in mods.values():
        m["uses"] = sorted(m["uses"])
    return mods


def singular(mid: str) -> str:
    """Last segment of a module id, lowercased, without a plural «s»."""
    name = mid.rsplit("/", 1)[-1].replace("_", "").lower()
    return name[:-1] if name.endswith("s") else name


def rank(t: dict, mid: str, patterns: list[str]) -> int:
    """Main module type first: the type named after the module — first, then by the parts' `rank` patterns (type name —
    regex, `kind:<kind>` — by kind, `*` — place of the rest; without `*` the rest go last)."""
    n = t["name"]
    if n.lower() in (singular(mid), singular(mid) + "s"):
        return 0
    star = len(patterns)
    for i, p in enumerate(patterns):
        if p == "*":
            star = i
        elif (t.get("kind") == p[5:]) if p.startswith("kind:") else re.search(p, n):
            return 1 + i
    return 1 + star


def about(m: dict, units: dict, patterns: list[str], main_layer: str) -> str:
    """Module purpose: doc of the module's entity in the main layer, else the package doc, else (directory module) the first doc."""
    files = [f for fs in m["layers"].values() for f in fs]
    for f in m["layers"].get(main_layer, []) if main_layer else []:
        if any(rank(t, m["id"], patterns) == 0 for t in units[f].get("types", [])) and units[f].get("doc"):
            return units[f]["doc"]
    pkg = next((units[f]["doc"] for f in files if units[f].get("doc") and units[f].get("doc_kind") == "package"), "")
    if pkg or m["domain"]:
        return pkg
    return next((units[f]["doc"] for f in files if units[f].get("doc")), "")


def cmd_build(project: Path, quiet=False, extra: list[str] | None = None) -> int:
    if _BATCH is not None:
        _BATCH["fresh"].pop(Path(project).resolve(), None)  # a rebuild — the next `fresh` checks again
    extra = added(project) if extra is None else extra
    cmds = build_commands(project, extra)
    if not cmds:
        print(NO_SLOT)
        return 2
    held = lock(project)
    try:
        sig = signature(cmds, project)
        cur = load(project)
        if quiet and is_fresh(project, cur, sig):
            return 0  # while waiting for the lock another process built the map
        parts, done, failed, start = [], [], [], time.monotonic()
        for n, c in cmds:
            r = subprocess.run(["sh", "-c", fill(c, project)], cwd=project, capture_output=True, text=True)
            try:
                part = json.loads(r.stdout) if r.returncode == 0 else None
            except ValueError:
                part = None
            if isinstance(part, dict):
                parts.append(part)
                done.append(n)
            else:
                tail = " ".join((r.stderr or r.stdout or "").split())[-TAIL:]
                failed.append({"module": n, "code": r.returncode, "error": tail or "empty output"})
        if not parts:
            print("\n".join(failed_line(f) for f in failed) + "\nmap not built — Grep/Read")
            return 1
        merged = merge(parts)
        if merged["inputs"] is not None:
            merged["inputs"] += [x for x in dbenv.INPUTS if x not in merged["inputs"]]
        mods = assign(merged)
        store = dbenv.merge(dbenv.collect(project), parts)
        head, tree = tree_state(project, merged["inputs"])
        data = {"schema": SCHEMA, "head": head, "tree": tree, "inputs": merged["inputs"], "commands": sig,
                "built": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "parts": done, "failed": failed,
                "notes": merged["notes"], "rank": merged["rank"], "main_layer": merged["main_layer"],
                "layout": merged["layout"], "units": merged["units"], "modules": mods, "calls": merged["calls"],
                "fields": merged["fields"], **({"with": extra} if extra else {}), **store}
        path = project / MAP
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        if not quiet:
            for f in failed:
                print(failed_line(f))
            print(f"map built: {path} — modules {len(mods)}, files {len(merged['units'])}, entries "
                  f"{len(merged['entries'])}, tables {len(store['tables'])}, env {len(store['env'])}, {time.monotonic() - start:.1f} s (parts: {', '.join(data['parts'])})")
        return 0
    finally:
        held.close()


def failed_line(f: dict) -> str:
    """Warning line about a part that failed to build."""
    return f"part {f['module']} not built (code {f['code']}): {f['error']} — map incomplete"


def is_fresh(project: Path, data: dict | None, sig: str) -> bool:
    """The map matches the current tree and generators, all parts built."""
    return bool(data) and not data.get("failed") and data.get("commands") == sig and \
        data.get("tree") == tree_state(project, data.get("inputs"))[1]


def load(project: Path) -> dict | None:
    """The saved map of the current schema, else None."""
    try:
        data = json.loads((work_path(project, "map") / "map.json").read_text(encoding="utf-8"))
        return data if data.get("schema") == SCHEMA else None
    except (OSError, ValueError):
        return None


_BATCH: dict | None = None  # inside `batch()`: project → `fresh` result, and a store for callers' own per-pass caches


@contextlib.contextmanager
def batch():
    """One pass over many tasks (`health.py` — every spend row): `fresh` checks the tree once per project, not git and the
    whole map per row (minutes on a project with a long history); `store()` keeps a caller's results for the pass. Outside
    a pass — every call checks again (a process that changes the tree sees it)."""
    global _BATCH
    outer = _BATCH is not None
    if not outer:
        _BATCH = {"fresh": {}, "store": {}}
    try:
        yield
    finally:
        if not outer:
            _BATCH = None


def store() -> dict | None:
    """The current pass's store for a caller's cache (keyed by the caller), None — no pass."""
    return _BATCH["store"] if _BATCH is not None else None


def fresh(project: Path) -> tuple[dict | None, int]:
    """(map for the current tree, code): behind, incomplete or missing — rebuild; no slot — (None, 2), the build failed
    entirely — (None, 1). An incomplete map — with a warning per failed part. Inside `batch()` — once per project."""
    if _BATCH is None:
        return _fresh(project)
    key = Path(project).resolve()
    if key not in _BATCH["fresh"]:
        _BATCH["fresh"][key] = _fresh(project)
    return _BATCH["fresh"][key]


def _fresh(project: Path) -> tuple[dict | None, int]:
    cmds = build_commands(project)
    if not cmds:
        print(NO_SLOT)
        return None, 2
    data = load(project)
    if not is_fresh(project, data, signature(cmds, project)):
        print("map incomplete — trying to build it again" if data and data.get("failed") else
              "map is behind the tree or missing — rebuilding", flush=True)
        if cmd_build(project, quiet=True):
            return None, 1
        data = load(project)
    for f in data.get("failed", []):
        print(failed_line(f))
    return data, 0


def type_label(t: dict, methods=0) -> str:
    """Type for a section line: name, (i) for an interface, methods, implemented interfaces."""
    s = t["name"] + ("(i)" if t.get("kind") == "interface" else "")
    ms = t.get("methods", [])
    if methods and ms:
        s += " — " + ", ".join(ms[:methods]) + (f" +{len(ms) - methods}" if len(ms) > methods else "")
    if t.get("implements"):
        s += " → " + ", ".join(t["implements"])
    return s


def main_types(data: dict, m: dict) -> list[str]:
    """Main types of a module: the main layer (`main_layer` of parts) first, then by `rank`."""
    main = data.get("main_layer", "")
    order = ([main] if main else []) + [k for k in m["layers"] if not main or k != main]  # no main layer — every layer, "" too
    found = []
    for li, layer in enumerate(order):
        for f in m["layers"].get(layer, []):
            for t in data["units"][f].get("types", []):
                if t["name"][:1].isupper():
                    found.append((rank(t, m["id"], data.get("rank") or []), li, t["name"] + ("(i)" if t.get("kind") == "interface" else "")))
    out = []
    for _, _, n in sorted(found):
        if n not in out:
            out.append(n)
    return out


def entry_label(e: dict) -> str:
    """Entry point for a section line: kind, name, target, authorization (`auth`: names — protected, [] — public)."""
    mark = "" if "auth" not in e else f" [auth: {', '.join(e['auth'])}]" if e["auth"] else " [public]"
    return f"{e['kind']} {e['name']}" + (f" → {e['target']}" if e.get("target") else "") + mark


def cmd_index(project: Path) -> int:
    """Print the map index: one line per module, within INDEX_LINES."""
    data, code = fresh(project)
    if not data:
        return code
    mods = data["modules"]
    broken = sum(1 for u in data["units"].values() if u.get("parse_error"))
    lines = [f"map {project.name}: HEAD {data['head'][:8]}, modules {len(mods)}, files {len(data['units'])}"
             + (f" (not parsed {broken} — read the file)" if broken else "") + "; section — "
             f"map.py show <project> <module|file>; the map is a hint, read what you find in the file"]
    lines += data.get("notes", [])
    lines += [f"{k} {len(v)}: " + ", ".join(x["name"] for x in v[:STORE_IN_INDEX])
              + (f" +{len(v) - STORE_IN_INDEX}" if len(v) > STORE_IN_INDEX else "") + f" — map.py show <project> {k}"
              for k, v in ((k, data.get(k) or []) for k in STORE) if v]
    if data.get("calls"):
        lines.append(f"calls {len(data['calls'])}: outbound HTTP — map.py show <project> calls")
    domain = sorted((m for m in mods.values() if m["domain"]), key=lambda m: m["id"])
    other = sorted((m for m in mods.values() if not m["domain"]), key=lambda m: (not m["entries"], m["id"]))
    groups = {}
    if len(domain) + len(other) + len(lines) > INDEX_LINES:  # does not fit: directories without entries — one line per parent, higher — shorter
        plain = [m["id"] for m in other if not m["entries"]]
        other = [m for m in other if m["entries"]]
        for depth in (3, 2, 1):
            groups = {}
            for mid in plain:
                parts = mid.split("/")
                groups.setdefault("/".join(parts[:max(1, min(depth, len(parts) - 1))]), []).append(mid)
            if len(domain) + len(other) + len(groups) + len(lines) <= INDEX_LINES:
                break
    for m in domain + other:
        types = main_types(data, m)
        kinds = {}
        for e in m["entries"]:
            kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
        bits = [m["id"] + (f" — {short_about(m['about'])}" if m["about"] else "")]
        if types:
            bits.append("types: " + ", ".join(types[:TYPES_IN_INDEX]) + (f" +{len(types) - TYPES_IN_INDEX}"
                                                                         if len(types) > TYPES_IN_INDEX else ""))
        if kinds:
            bits.append("entries: " + ", ".join(f"{k} {v}" for k, v in kinds.items()))
        layers = [k for k in m["layers"] if k]
        if layers:
            bits.append("layers: " + ", ".join(layers))
        lines.append("; ".join(bits))
    for g, ids in sorted(groups.items()):
        rest = [i[len(g) + 1:] or i.rsplit("/", 1)[-1] for i in ids]
        lines.append(f"{g}/ — directories {len(ids)}: " + ", ".join(rest[:8]) + (f" +{len(rest) - 8}" if len(rest) > 8 else ""))
    limit(lines, INDEX_LINES, "modules in the index", "map.py show <project> <directory>")
    return 0


def short_about(text: str) -> str:
    """Purpose cut to ABOUT_IN_INDEX characters."""
    return text if len(text) <= ABOUT_IN_INDEX else text[:ABOUT_IN_INDEX - 1].rstrip() + "…"


def limit(lines: list[str], n: int, what: str, hint: str):
    """Print up to n lines; the rest — one line with a count and a hint."""
    if len(lines) > n:
        rest = len(lines) - (n - 1)
        lines = lines[:n - 1] + [f"… {rest} more lines ({what}) — {hint}"]
    print("\n".join(lines))


def find(data: dict, arg: str) -> tuple[str | None, list[str]]:
    """(map module for a module id, file or directory, candidates when ambiguous)."""
    mods = data["modules"]
    if arg in mods:
        return arg, []
    a = arg.strip("/")
    for mid, m in mods.items():
        if any(f == a or f.endswith("/" + a) for fs in m["layers"].values() for f in fs):
            return mid, []
    for mid, m in mods.items():  # file directory
        if any(os.path.dirname(f) == a for fs in m["layers"].values() for f in fs):
            return mid, []
    cand = [mid for mid in mods if a.lower() in mid.lower()]
    return (cand[0], []) if len(cand) == 1 else (None, cand)


def show_store(data: dict, kind: str) -> int:
    """Section `tables` (columns, the last migration) or `env` (names and the example file — never values)."""
    items = data.get(kind) or []
    lines = [f"## {kind}: {len(items)}" + ("" if items else " — none found (SQL migrations, .env.example; a stack part)")]
    for x in items:
        cols = x.get("columns") or []
        lines.append(f"- {x['name']}" + (f": {', '.join(cols[:COLUMNS_IN_SECTION])}" + (f" +{len(cols) - COLUMNS_IN_SECTION}"
                     if len(cols) > COLUMNS_IN_SECTION else "") if cols else "") + (f" ({x['file']})" if x.get("file") else ""))
    if kind == "tables":
        lines.append("from migrations, not the live database — re-read the migration before relying on a column")
    limit(lines, SECTION_LINES, kind, "the migration or example env file — Read")
    return 0


def show_calls(data: dict) -> int:
    """Section `calls`: outbound HTTP calls — method, path, the env variable of the address (several — «one of»), file:line."""
    items = data.get("calls") or []
    lines = [f"## calls: {len(items)}" + ("" if items else " — none found (a stack part)")]
    for c in items:
        base = c.get("base") or ("one of " + ", ".join(c["bases"]) if c.get("bases") else "address not resolved")
        cred = "" if "cred" not in c else "; cred: " + (", ".join(
            f"{x['kind']} {x.get('header') or '?'}" + (f" ← {x['env']}" if x.get("env") else "") for x in c["cred"]) or "none")
        lines.append(f"- {c['method']} {c['path']} → {base}{cred} ({c['file']}:{c.get('line', '?')})")
    limit(lines, SECTION_LINES, "calls", "the client file — Read")
    return 0


def cmd_show(project: Path, arg: str) -> int:
    """Print a module section, within SECTION_LINES."""
    data, code = fresh(project)
    if not data:
        return code
    if arg in STORE and arg not in data["modules"]:
        return show_store(data, arg)
    if arg == "calls" and arg not in data["modules"]:
        return show_calls(data)
    mid, cand = find(data, arg)
    if not mid:
        print(f"«{arg}» not found in the map" + (f"; similar: {', '.join(cand[:15])}" if cand else " — index"))
        return 1
    m = data["modules"][mid]
    lines = [f"## {mid}" + (f" — {m['about']}" if m["about"] else "")]
    for layer, files in m["layers"].items():
        lines.append(f"### {layer or 'files'}: {os.path.commonpath(files) if len(files) > 1 else files[0]}")
        for f in files:
            u = data["units"][f]
            if u.get("parse_error"):
                lines.append(f"- {f}: not parsed — read the file ({u['parse_error']})")
                continue
            types = u.get("types", [])
            label = "; ".join(type_label(t, METHODS_IN_SECTION) for t in types) or ", ".join(u.get("funcs", [])[:6])
            lines.append(f"- {f}" + (f": {label}" if label else ""))
    if m["entries"]:
        lines.append("### entries")
        lines += [f"- {entry_label(e)} ({e['file']})" for e in m["entries"]]
    if m["uses"]:
        lines.append("### uses: " + ", ".join(m["uses"]))
    users = sorted(o for o, x in data["modules"].items() if mid in x["uses"])
    if users:
        lines.append("### used by: " + ", ".join(users))
    lines.append("string links (DI, route names, queues, config) are invisible to the map — grep (impact-analysis.md)")
    limit(lines, SECTION_LINES, "of the section", "files — Read by lines")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Project map: build | index | show")
    ap.add_argument("cmd", choices=["build", "index", "show"])
    ap.add_argument("project")
    ap.add_argument("target", nargs="?", help="show: map module, file or directory")
    ap.add_argument("--with", dest="extra", default=None,
                    help="build: modules added to the project's own, comma-separated (a component without a stack module "
                         "gets its direction's part); kept for rebuilds, empty — drop")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    if a.cmd == "build":
        return cmd_build(project, extra=None if a.extra is None else [x for x in a.extra.split(",") if x])
    if a.cmd == "index":
        return cmd_index(project)
    if not a.target:
        ap.error("show: give a module, file or directory")
    return cmd_show(project, a.target)


if __name__ == "__main__":
    sys.exit(main())
