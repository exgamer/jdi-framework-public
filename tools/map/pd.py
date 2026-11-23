#!/usr/bin/env python3
"""Personal data candidates from the project map: names matched by the core dictionary `core/pd-fields.json` (rule —
`approaches/process/security.md#personal-data`). A candidate is a name, not proof: a reviewer or an audit agent
confirms where the data is stored, sent, logged and encrypted.

  pd.py match NAME [NAME …]               — the category of each name («-» — none)
  pd.py fields <project>                   — the project's candidates (the map rebuilt when stale, `map.py`): the map's
                                             `fields` (a name or one of its `aliases` matched) and table columns
                                             (`tables`; the line — the first line of the table's file naming the column);
                                             JSON lines {file, line, name, type, category, source: field|column}
  pd.py system <system.json> [--out FILE]  — every node of a system map (`system.py build`; its saved project maps):
                                             per component — its candidates; per edge whose route is found — the
                                             candidates of the call's file and of the route's file, their folders, and
                                             the project files each imports (`units[].imports`, one level; a folder —
                                             not followed) —
                                             the request and response types where the map knows them; files `<id>/<path>`
                                             → FILE (default — stdout) as JSON {dictionary, categories, components: {id: {count,
                                             categories, candidates}}, edges: [{from, to, method, path, call, route,
                                             fields: [{side: caller|route, file, line, name, category}]}], not_mapped};
                                             with --out — a summary on stdout, up to LIMIT lines
Exit: 0; 1 — no map (a project, every node of the system); 2 — bad arguments, a broken dictionary.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DICT = HERE.parents[1] / "core" / "pd-fields.json"
WORD = re.compile(r"[A-Z]+(?=[A-Z][a-z]|\d|\b|_|$)|[A-Z]?[a-z]+|\d+")
LIMIT = 30


def load_dict(path: Path = DICT) -> dict:
    """{"entries": [(words, category)], "not_pd": set, "categories": [names in order]} of the dictionary; longer
    entries first."""
    d = json.loads(path.read_text(encoding="utf-8"))
    entries = [(tuple(words(e)), cat) for cat, names in d["categories"].items() for e in names]
    return {"entries": sorted(entries, key=lambda x: -len(x[0])), "not_pd": set(d.get("not_pd", [])),
            "categories": list(d["categories"])}


def words(name: str) -> list[str]:
    """`customerBirthDate`, `birth_date`, `IIN`, `e-mail` → lowercase words."""
    return [w.lower() for w in WORD.findall(str(name))]


def category(name: str, d: dict) -> str | None:
    """The category of a name: the first (longest) dictionary entry whose words stand next to each other in it and no
    `not_pd` word after them."""
    w = words(name)
    for entry, cat in d["entries"]:
        n = len(entry)
        for i in range(len(w) - n + 1):
            if tuple(w[i:i + n]) == entry and not set(w[i + n:]) & d["not_pd"]:
                return cat
    return None


def first_line(project: Path, file: str, name: str, cache: dict) -> int:
    """The first line of a file naming `name` as a whole word; 0 — not found or not read."""
    if file not in cache:
        try:
            cache[file] = (project / file).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            cache[file] = []
    rx = re.compile(rf"(?<![\w]){re.escape(name)}(?![\w])")
    return next((i for i, x in enumerate(cache[file], 1) if rx.search(x)), 0)


def candidates(project: Path, data: dict, d: dict) -> list[dict]:
    out, seen, cache = [], set(), {}
    for f in data.get("fields") or []:
        for n in [f.get("name", ""), *(f.get("aliases") or [])]:
            cat = category(n, d)
            if cat:
                key = (f["file"], f.get("line"), f["name"])
                if key not in seen:
                    seen.add(key)
                    out.append({"file": f["file"], "line": f.get("line") or 0, "name": f["name"], "type": f.get("type", ""),
                                "category": cat, "source": "field"})
                break
    for t in data.get("tables") or []:
        for c in t.get("columns") or []:
            cat = category(c, d)
            if cat and t.get("file"):
                out.append({"file": t["file"], "line": first_line(project, t["file"], c, cache), "name": c,
                            "type": t.get("name", ""), "category": cat, "source": "column"})
    return out


def imported(data: dict, file: str) -> set[str]:
    """The file, its folder (a package: the request and response types beside the handler) and the project files it
    imports (one level, as the map has them); an imported folder is not followed — a router file imports every
    handler's package."""
    unit = (data.get("units") or {}).get(file) or {}
    files = [x for x in unit.get("imports", []) if "." in x.rsplit("/", 1)[-1]]
    return {file, file.rsplit("/", 1)[0] if "/" in file else "", *files} - {""}


def within(file: str, places: set[str]) -> bool:
    return file in places or file.rsplit("/", 1)[0] in places


def system(sm: dict, d: dict) -> dict:
    import map as project_map  # noqa: PLC0415
    import system as sysmap  # noqa: PLC0415
    maps, comps, not_mapped = {}, {}, []
    for n in sm.get("nodes", []):
        data = project_map.load(Path(n["path"]))
        if not data:
            not_mapped.append(f"{n['id']}: no saved project map — `map.py build {n['path']}`")
            continue
        maps[n["id"]] = data
        found = candidates(Path(n["path"]), data, d)
        cats: dict = {}
        for c in found:
            cats[c["category"]] = cats.get(c["category"], 0) + 1
        comps[n["id"]] = {"count": len(found), "categories": dict(sorted(cats.items())),
                          "candidates": [{**c, "file": f"{n['id']}/{c['file']}"} for c in found], "_raw": found}
    edges = []
    for e in sm.get("edges", []):
        to, fr = e.get("to"), e.get("from")
        if not e.get("route") or to not in maps or fr not in maps:
            continue
        route = sysmap.route_of(e["method"], e["path"], sysmap.http_entries(maps[to]))
        sides = [("caller", fr, imported(maps[fr], e["file"]))]
        if route and route.get("file"):
            sides.append(("route", to, imported(maps[to], route["file"])))
        fields = [{"side": side, "file": f"{rid}/{c['file']}", "line": c["line"], "name": c["name"], "category": c["category"]}
                  for side, rid, places in sides for c in comps[rid]["_raw"] if within(c["file"], places)]
        if fields:
            edges.append({"from": fr, "to": to, "method": e["method"], "path": e["path"],
                          "call": f"{fr}/{e['file']}:{e.get('line', 0)}",
                          "route": f"{to}/{route['file']}" if route and route.get("file") else "", "fields": fields})
    for c in comps.values():
        c.pop("_raw")
    return {"dictionary": "core/pd-fields.json", "categories": d["categories"], "components": comps, "edges": edges,
            "not_mapped": not_mapped}


def summary(res: dict) -> list[str]:
    lines = [f"personal data candidates: {sum(c['count'] for c in res['components'].values())} in "
             f"{len(res['components'])} components, {len(res['edges'])} edges carry some"]
    lines += [f"- {k}: {c['count']}" + (" (" + ", ".join(f"{a} {b}" for a, b in c["categories"].items()) + ")"
                                        if c["categories"] else "") for k, c in res["components"].items()]
    lines += [f"- edge {e['from']} → {e['to']} {e['method']} {e['path']}: "
              + ", ".join(sorted({f['name'] for f in e['fields']}))[:160] for e in res["edges"]]
    lines += [f"- not mapped: {x}" for x in res["not_mapped"]]
    return lines if len(lines) <= LIMIT else lines[:LIMIT - 1] + [f"… {len(lines) - LIMIT + 1} more — the JSON file"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("match")
    m.add_argument("names", nargs="+")
    f = sub.add_parser("fields")
    f.add_argument("project")
    s = sub.add_parser("system")
    s.add_argument("system_json")
    s.add_argument("--out")
    a = ap.parse_args()
    try:
        d = load_dict()
    except (OSError, ValueError, KeyError, AttributeError) as e:
        print(f"pd: {DICT}: {e}", file=sys.stderr)
        return 2
    if a.cmd == "match":
        for n in a.names:
            print(f"{n}\t{category(n, d) or '-'}")
        return 0
    if a.cmd == "fields":
        import map as project_map  # noqa: PLC0415
        project = Path(a.project).resolve()
        with redirect_stdout(sys.stderr):  # the rebuild lines — not into the JSON lines
            data, _ = project_map.fresh(project)
        if not data:
            return 1
        for c in candidates(project, data, d):
            print(json.dumps(c, ensure_ascii=False))
        return 0
    try:
        sm = json.loads(Path(a.system_json).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"pd: {a.system_json}: {e}", file=sys.stderr)
        return 2
    res = system(sm, d)
    text = json.dumps(res, ensure_ascii=False, indent=1) + "\n"
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print("\n".join(summary(res)))
        print(f"→ {a.out}")
    else:
        sys.stdout.write(text)
    return 1 if sm.get("nodes") and not res["components"] else 0


if __name__ == "__main__":
    sys.exit(main())
