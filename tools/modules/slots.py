#!/usr/bin/env python3
"""Project module slots: the table «slot → file#anchor» for a role (core/contract.md, «How a role takes a slot»).

  slots.py --project <project root>           — modules from .jdi/modules.json, no list — by detect of manifests
  slots.py --project <project root> --add <name> [--add <name> …]
                                              — the table with these modules added to the found ones, nothing written
                                                (a system audit: the direction of a component's confirmed role, the
                                                workspace's organization module — `/jdi-audit` `pin`)
  slots.py --project <project root> --write [--org <name>]
                                              — write the modules found by detect to .jdi/modules.json;
                                                --org — add an organization module (kind=org: not found by
                                                detection); without --org — prints which organization modules exist

Paths are printed from {DF}; an own project module (list `source` not `{DF}/…`) — from its `source`. One table per stack chain (the most specific kind=stack module and transitively all of its
requires, the direction first); a direction without a stack in the project list gets its own table; then runtime,
navigation, test and hosting modules, the organization module (kind=org) last: «layers» are read from general to
specific, the organization — before the project rules. When several runtimes fill a replace slot, each runtime has its own row. A slot is assembled by the contract's «assembly» column:
«layers» — all modules of the table in order, «replace» — the most specific one. An unfilled slot — with what to do
(the «missing» column; a mandatory slot in a project without a stack module — «by the project», core/contract.md,
«No stack module»); slots declared by the table's directions (`declares`) are added to the core slots. Below the
table — overrides of core and chain module rules (overrides) of the table's modules. A project list exists and a
hosting module is found by its signs but not listed — a hint to add it. «not connected» — direction, design, tracker, test and
tool modules of the framework outside the project's chains (a copy — `available` of its `VERSION`). A model config `.jdi/models.json` exists — a
«Models» block at the end: role → model, for a role on a rules pack — a line about `pack.py` (`tools/models/models.py`);
the `model.cards` and `model.default` slots are not printed in the table — that block and `models.py show` read them; maintenance slots (`module.selfcheck`,
`ab.task` — run from the framework repository, may point into `{DF}/maintain/`, absent from a project copy) — neither.
Exit code: 0; 1 — the project list names a module missing from modules/, a cycle or a missing dependency in a chain,
a «replace» slot in two unrelated modules of one table (incl. two hosting modules), two organization modules;
2 — --org is not an organization module, or --project is not an existing folder (the line `slots: <P> — no such folder`, no table).
"""
import argparse
import json
import sys
from pathlib import Path

from manifest import (chain_tops, EXTRA_KINDS, OFFER_KINDS, FROM_DETECT, FROM_LIST, LAYERS, chain, list_path, contract, declared, detected, manifests, module_root,
                      org_modules, project_modules, split_ref, PROJECT_LIST)
from terms import en
from workdir import work_path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
from models import DEFAULT_SLOT as MODEL_DEFAULT, SLOT as MODEL_CARDS, slots_block  # noqa: E402

MAINTENANCE = ("module.selfcheck", "ab.task")  # core/modules.md, slot table: framework maintenance, not roles


def show(value, root):
    """Slot value for the table: module paths from {DF} (own project module — from its `source`); commands, markers and
    core paths as is."""
    def one(v):
        if not isinstance(v, str):  # nested slot data (`structure.sample`: package, import…) — as data
            return json.dumps(v, ensure_ascii=False)
        if v.startswith("{DF}/") or " " in v or not ("." in v or v.endswith("/")):
            return v  # a command, a marker or a core path
        path, anchor = split_ref(v)
        return f"{root}/{path}" + (f"#{anchor}" if anchor else "")
    if isinstance(value, dict):
        return "; ".join(f"{k} → {one(v)}" for k, v in value.items())
    if isinstance(value, list):
        return "; ".join(one(v) for v in value)
    return one(value)




def not_connected(names, allm) -> list:
    """Framework modules a task may need but the project lacks: a copy — `available` of its `VERSION` (the installer
    writes it; the copy holds only the project's modules), the source repository — its own manifests."""
    version = Path(__file__).resolve().parents[2] / "VERSION"
    if version.is_file():
        try:
            got = json.loads(version.read_text(encoding="utf-8")).get("available", [])
        except (OSError, ValueError):
            got = []
        return [x for x in got if isinstance(x, dict) and x.get("name") not in names]
    have = set(names)
    for n in names:
        try:
            have |= set(chain(n, allm))
        except ValueError:
            pass
    return [{"name": n, "kind": m.get("kind"), "title": m.get("title", n)} for n, m in sorted(allm.items())
            if n not in have and m.get("kind") in OFFER_KINDS and "_source" not in m]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--org", help="with --write: organization module (kind=org) to add to the list")
    ap.add_argument("--add", action="append", default=[], help="without --write: a module added to the found ones")
    a = ap.parse_args()
    if not Path(a.project).is_dir():
        print(f"slots: {a.project} — no such folder")
        return 2
    _, slots = contract()
    allm = manifests()
    names, how = project_modules(a.project, allm)  # adds the project's own modules to allm
    if a.add and not a.write:
        names = names + [n for n in a.add if n not in names]
        how = f"{how} + {', '.join(a.add)}"
    orgs = org_modules(allm)
    if a.write:
        lst = Path(a.project) / PROJECT_LIST
        if list_path(a.project).exists():
            print(f"{list_path(a.project).relative_to(Path(a.project))} already exists — not changing it")
            return 0
        if a.org and a.org not in orgs:
            print(f"--org {a.org}: not an organization module (available: {', '.join(orgs) or 'none'})")
            return 2
        if a.org:
            names = [n for n in names if n not in orgs] + [a.org]
        lst.parent.mkdir(parents=True, exist_ok=True)
        lst.write_text(json.dumps({"modules": [{"name": n, "source": f"{{DF}}/modules/{n}"} for n in names]},
                                  ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"written {PROJECT_LIST}: {', '.join(names)}")
        if not a.org and orgs:
            print(f"organization module not connected — not found by detection, only by the list; available: {', '.join(orgs)} "
                  f"(--write --org <name> or a line in {PROJECT_LIST})")
        return 0
    missing = [n for n in names if n not in allm]
    if missing:
        print(f"no such modules: {', '.join(missing)} (in {PROJECT_LIST}; available: {', '.join(allm)}; an own module — "
              "`source` with its folder from the project root)")
        return 1
    print(f"project modules ({how}): {', '.join(names) or 'none'}")
    absent = not_connected(names, allm)
    if absent:
        group = {"--directions": [n for n in names if allm.get(n, {}).get("kind") == "direction"],
                 "--extras": [n for n in names if allm.get(n, {}).get("kind") in EXTRA_KINDS]}
        flag = lambda x: "--directions" if x.get("kind") == "direction" else "--extras"  # noqa: E731
        print("not connected (a task in its area — offer it; the flag replaces its whole list): "
              + "; ".join(f"{x['name']} — {x['title']} (install.sh --update <project> {flag(x)} "
                          f"{','.join(group[flag(x)] + [x['name']])})" for x in absent))
    hosts = [n for n, m in allm.items() if m.get("kind") == "host" and n not in names and detected(m, a.project)]
    if how == FROM_LIST and hosts and not any(allm[n].get("kind") == "host" for n in names):
        print(f"hosting module {', '.join(hosts)} found by its signs but missing from {PROJECT_LIST} — suggest "
              f"the user add the line {{\"name\": \"{hosts[0]}\", \"source\": \"{{DF}}/modules/{hosts[0]}\"}}")
    if how == FROM_DETECT:
        print(f"no {PROJECT_LIST} list — suggest the user write it (committed to the project): "
              f"python3 {{DF}}/tools/modules/slots.py --project <project root> --write"
              + (f" [--org <name>] (organization module — only by the list; available: {', '.join(orgs)})" if orgs else ""))
    mine = [n for n in names if n in orgs]
    if len(mine) > 1:
        print(f"collision: organization modules {', '.join(mine)} — keep one in {PROJECT_LIST}")
        return 1
    used = [allm[n] for n in names]
    chains = {}
    for m in used:
        try:
            chains[m["name"]] = chain(m["name"], allm)
        except ValueError as e:
            print(f"module {m['name']}: {e}")
            return 1
    stacks = [m["name"] for m in used if m["kind"] == "stack"]
    tops = chain_tops(names, allm, chains) or [None]
    shared = [m["name"] for m in used if m["kind"] not in ("stack", "org", "direction")] + mine  # organization last
    if not stacks and not any("chain" in m["slots"] for m in used if m["kind"] == "direction"):  # own chain — not code
        print("no stack module — level «no stack module» (core/contract.md, «No stack module»): core and direction "
              "checklists, form — by the project, gates — verify.commands of the project list, «no reference»; tell the user"
              + ("" if tops != [None] else "; no direction — ask the user (a line in " + PROJECT_LIST + ")"))
    code = 0
    for top in tops:
        mods = (chains[top] if top else []) + [n for n in shared if not top or n not in chains[top]]
        related = lambda a, b: a in chains.get(b, [b]) or b in chains.get(a, [a])
        title = " → ".join(chains[top]) + " — " + allm[top]["description"] if top else "no stack"
        if top and allm[top]["kind"] == "direction":
            title += " " + en("slots.no_stack")
        table = {**slots, **declared(allm, mods)}
        print(f"\n## {title}\n")
        print(f"Value «A + B + C» (a «{LAYERS}» slot) — read **all** files in order, from the general module to the "
              "specific one; on conflict the right one wins (core/contract.md, «How a role takes a slot»).\n")
        print("| slot | value | module |\n|---|---|---|")
        for slot, (kind, assembly, fallback) in table.items():
            if slot in (MODEL_CARDS, MODEL_DEFAULT) or slot in MAINTENANCE:  # cards, the runtime default — `models.py show`; maintenance — not for roles
                continue
            have = [n for n in mods if slot in allm[n]["slots"]]
            if not have:
                if not stacks and fallback == en("modules.missing.error"):  # mandatory stack slot: project without a stack module
                    fallback = "no stack module: by the project (`#no-stack`)"
                print(f"| `{slot}` | {en('slots.none')}: {fallback} | |")
                continue
            if kind == "map" and len(have) > 1:  # «replace» by key: topics of the general module + of the specific one
                merged = {k: (v, n) for n in have for k, v in allm[n]["slots"][slot].items()}
                value = "; ".join(f"{k} → {show(v, module_root(allm[n]))}" for k, (v, n) in merged.items())
                print(f"| `{slot}` | {value} | {' + '.join(have)} |")
                continue
            if assembly == LAYERS:
                value = " + ".join(show(allm[n]["slots"][slot], module_root(allm[n])) for n in have)
                print(f"| `{slot}` | {value} | {' + '.join(have)} |")
                continue
            last = [n for n in have if not any(o != n and n in chains.get(o, [o]) for o in have)]
            if len(last) > 1 and all(allm[n]["kind"] == "runtime" for n in last):
                for n in last:
                    print(f"| `{slot}` | {show(allm[n]['slots'][slot], module_root(allm[n]))} | {n} |")
                continue
            if len(last) > 1 and not all(related(a, b) for a in last for b in last):
                print(f"| `{slot}` | — collision: {', '.join(last)} — keep one in {PROJECT_LIST} | |")
                code = 1
                continue
            n = last[-1]
            print(f"| `{slot}` | {show(allm[n]['slots'][slot], module_root(allm[n]))} | {n} |")
        over = [(core, show(mine, module_root(allm[n])), n) for n in mods
                for core, mine in allm[n].get("overrides", {}).items()]
        if over:
            print("\nOverrides of core and chain module rules (core/contract.md, «Rule override»): code follows the "
                  "replacement, the reviewer does not count it as a violation of the overridden rule.\n")
            for core, mine, n in over:
                print(f"- `{core}` → {mine} ({n})")
    for line in slots_block(Path(a.project)):
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
