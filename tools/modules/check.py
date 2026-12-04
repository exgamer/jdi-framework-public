#!/usr/bin/env python3
"""Module manifests against the contract core/modules.md.

Run from the repository root: python3 tools/modules/check.py [--module <folder>]… [--project <project root>]
Exit code: 0 — clean, 1 — findings.
`--chain <name>` checks only that module and its transitive requires; a name not in the catalog — also looked up among
the own modules of the current folder's project list (the workshop's `workshop` without `--project .`). The module
catalog remains available for reference checks. Omit it to check templates, shared configuration, and graph-wide invariants.
`--module` — also an own module outside `modules/` (`tools/modules/new.py --path`), `--project` — also the own modules of
the project list (`.jdi/modules.json`, `source` not `{DF}/…`); a name taken by a framework module — a finding.

Checks: manifest fields, contract version, module kind, README.md; `signs` (direction or stack: form, `with` — a plain
root file name, `sign_problem`); slot names — from the contract table, value form —
by slot kind; files and anchors (`<a id="…">`) exist; dependencies exist, no cycle; mandatory slots (stack — checklist
and structure in the module chain, runtime — runtime.ops); overrides: the core anchor exists, is marked «overridable by
a module», has no [SECURITY], own anchor exists; a «replace» slot in two default modules; `ab` paths hit something;
path references to modules outside the own chain (`modules/<name>/`, `../<name>/`) in any text file of a module —
a finding; a task artifact `{TASKS}/<key>/report*|summary*|findings*.md` or a module file `results/` so named — a finding
(a runtime may refuse a subagent writing such files: `runtime.ops`, «role writes its artifact»). Direction module (kind=direction, «Direction module»): no `detect` and `default`; own slots in `declares`
(kind, assembly, missing; name — not a core slot and not another direction's slot); filled by modules with the
direction in their chain and by the organization module. Override `<module>:<file>#<anchor>` — rules of a module of
the own chain, same conditions as the core.
Organization module (kind=org, core/modules.md, «Organization module»): no `detect`, `default` and `requires`; slots —
`org.*` and «layers» slots (a stack «replace» slot — finding); an `org.*` slot in a module of another kind — finding;
all stack modules are outside its chain. Tool module (kind=tool, «Tool module»): no `detect` and `default`, `requires` —
tool modules only, own slots named `<module>.<what>`. Hosting module (kind=host, «Hosting module»): no `requires`, slots — only
`host.*` and `guard`; a `host.*` slot in a module of another kind — finding. Tracker module (kind=tracker,
«Tracker module») — the same with `tracker.*`. Stop files (`guard` slot and
`core/guard.json`): fields, kind, regular expressions (and `agent`), `setting` and `check` conditions. Model cards (`model.cards` slot): JSON, fields and
name — `tools/models/models.py`; the runtime default (`model.default`, kind=runtime only): the config fields, models —
the module's own cards (`default_problems`). Templates `modules/_*/*/module.json`: JSON parses, fields, contract version, slots
from the contract or declared by directions, slot files exist (anchors are not checked).
Own roles and chain (`roles`, `chain` slots): a skill with SKILL.md or an agent, name not from the core; a step — a core
role or an agent of the chain's `roles` slot, level — from the contract.
`recommends` — a direction or a stack: names of extras modules (`host`…`tool`, the wizard preselects them);
`title` (wizard label) — required for a direction, a short string; `suggest` — a direction or a design module (wizard preselect) or a test module (folders of its side analyzer run), file name globs; a glob may
carry a fixed folder up to two levels (`.github/workflows/*.yml`).
`tools` (machine requirements, `tools/install/doctor.py`) — when present: a list of objects with `name`, `why`, `required`
(bool), optional `check`, `version` (regex with a group, needs `check`), `min` (needs `version`), `ready` {check, fix},
`install` {macos, linux, url}; the same for `core/tools.json` and `maintain/tools.json`.
Prints the level of each stack module by its chain (incomplete / basic / full; full of a chain with layer rules —
`structure.layers` or `structure.layer-contents` — also needs `layers.check`); an organization has no level.
"""
from __future__ import annotations

import argparse
import ast
import json
import fnmatch
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest import (ROOT, MODULES, LAYERS, REPLACE, DECLARING, EXTRA_KINDS, assembly, chain, chain_spec, command_program, compatible, contract, declared, load,  # noqa: E402
                      manifests, missing, module_root, owners, project_modules, role_names, split_ref)
from terms import en, find  # noqa: E402
from workdir import LEGACY_PARALLEL, LEGACY_TASKS, PARALLEL_REL, TASK_REF, TASKS, TASKS_REL  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "models"))
from models import DEFAULT_SLOT as MODEL_DEFAULT, SLOT as MODEL_CARDS, card_problems, default_problems  # noqa: E402

TASKS_TOKEN = "{" + TASKS.upper() + "}"  # the rule-text form of the task folders (core/contract.md#task-folder)
BLOCKED_NAME = re.compile(TASK_REF.replace("(?:", "(?:" + re.escape(TASKS_TOKEN) + "|", 1).replace("[A-Za-z0-9._-]+", r"[^/\s`]+")
                          + r"/(?:[\w.-]+/)*((?:report|summary|findings)[\w.-]*\.md)\b", re.I)  # also `{TASKS}/…` and a placeholder key; group 1 — key, 2 — name
BLOCKED_FILE = re.compile(r"(?:^|/)results/(?:report|summary|findings)[\w.-]*\.md$", re.I)

KINDS = {"direction", "stack", "runtime", "nav", "test", "host", "tracker", "org", "design", "tool"}
SLOT_KINDS = ("file", "map", "commands", "markers")
TEXT = (".md", ".py", ".json", ".sh", ".go", ".neon", ".yml", ".yaml", ".txt", ".php", "")  # where to look for path refs to modules
FIELDS = ("name", "version", "contract", "kind", "description", "requires", "detect", "slots", "ab")
REQUIRED = ("checklist", "structure")
BASIC = REQUIRED + ("review.tags", "example")
OVERRIDABLE = en("modules.overridable")
GUARD = "guard"  # stops before action: a slot of any module kind, for hosting — next to host.*
FULL = BASIC + ("lint", "module.selfcheck", "ab.task")
# a stack with layer rules (its chain declares the layout's layers) — full only with their program check (an audit runs it)
LAYERED = ("structure.layers", "structure.layer-contents")
LAYERS_CHECK = "layers.check"
MAINTENANCE = ("module.selfcheck", "ab.task")  # run from the framework repository; slots.py hides them from roles
TITLE_MAX = 40


def check_condition(r, name, module_dir):
    """A stop's `setting` (an object of `settings.CHOICES` fields with listed values) and `check` (`<file>.py:<function>`
    inside the module folder, the file has `def <function>`) — findings."""
    out = []
    if "setting" in r:
        from settings import CHOICES  # noqa: PLC0415 — the one reader of `.jdi/settings.json`
        cond = r["setting"]
        if not isinstance(cond, dict) or not cond:
            out.append(f"rule {name}: setting — an object of .jdi/settings.json fields")
        else:
            out += [f"rule {name}: setting — {k}: not a field with fixed values (settings.CHOICES)" for k in cond if k not in CHOICES]
            out += [f"rule {name}: setting — {k}: {v!r} not in {', '.join(CHOICES[k])}" for k, v in cond.items()
                    if k in CHOICES and v not in CHOICES[k]]
    if "check" in r:
        spec = r["check"]
        rel, sep, fn = spec.rpartition(":") if isinstance(spec, str) else ("", "", "")
        root = Path(module_dir).resolve()
        target = (root / rel).resolve() if sep and rel and not Path(rel).is_absolute() else None
        if not sep or not rel.endswith(".py") or not fn.isidentifier():
            out.append(f"rule {name}: check — <file>.py:<function> from the module folder")
        elif target is None or root not in target.parents:
            out.append(f"rule {name}: check — {rel} is outside the module folder")
        elif not target.is_file():
            out.append(f"rule {name}: check — no file {rel}")
        else:
            try:
                tree = ast.parse(target.read_text(encoding="utf-8"))
            except (OSError, SyntaxError, ValueError) as e:
                out.append(f"rule {name}: check — {rel} does not parse: {e}")
            else:
                if not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == fn for n in tree.body):
                    out.append(f"rule {name}: check — no def {fn} in {rel}")
    return out


def check_guard(path, module_dir=None):
    """Stop file (core/modules.md, «Stops file»): fields, kind, regular expressions, conditions (`check` paths — from
    `module_dir`, default the file's folder); missing file — check_path."""
    try:
        rules = json.loads(path.read_text(encoding="utf-8"))["rules"]
    except OSError:
        return [] if path.parent.name != "core" else [f"no file {path.name}"]  # for a module — check_path finding
    except (ValueError, KeyError, TypeError) as e:
        return [f"cannot parse {path.name} — need an object with rules: {e}"]
    out, ids = [], set()
    for i, r in enumerate(rules if isinstance(rules, list) else [None]):
        if not isinstance(r, dict):
            out.append(f"rule {i}: not an object")
            continue
        field = {"Bash": "write" if "write" in r and "command" not in r and "line" not in r else
                 "line" if "line" in r and "command" not in r else "command", "Sql": "query", "Edit": "path", "Tool": "name"}.get(r.get("tool"))
        if field is None:
            out.append(f"rule {r.get('id', i)}: tool — Bash, Sql, Edit or Tool")
        elif not isinstance(r.get(field), str):
            out.append(f"rule {r.get('id', i)}: no field {field}")
        else:
            try:
                re.compile(r[field], re.I)
            except re.error as e:
                out.append(f"rule {r.get('id', i)}: regular expression does not parse — {e}")
        if "agent" in r:
            try:
                re.compile(r["agent"]) if isinstance(r["agent"], str) else out.append(f"rule {r.get('id', i)}: agent — a string")
            except re.error as e:
                out.append(f"rule {r.get('id', i)}: agent — regular expression does not parse — {e}")
        if "shell" in r:
            try:
                re.compile(r["shell"]) if isinstance(r["shell"], str) else out.append(f"rule {r.get('id', i)}: shell — a string")
            except re.error as e:
                out.append(f"rule {r.get('id', i)}: shell — regular expression does not parse — {e}")
        out += check_condition(r, r.get("id", i), module_dir or path.parent)
        if isinstance(r.get(field), str):
            old = [p for p in (LEGACY_TASKS, LEGACY_PARALLEL) if p in r[field]]
            if old:
                out.append(f"rule {r.get('id', i)}: old path {', '.join(old)} in the stop — the folders moved to {TASKS_REL}, {PARALLEL_REL}")
        if r.get("decision") not in ("ask", "deny"):
            out.append(f"rule {r.get('id', i)}: decision — ask or deny")
        if not r.get("id") or not r.get("reason"):
            out.append(f"rule {i}: id and reason required")
        if r.get("id") in ids:
            out.append(f"rule {r['id']}: duplicate id")
        ids.add(r.get("id"))
    return out


def check_cards(value, mdir):
    """`model.cards` slot: card file — JSON, fields — `tools/models/models.py` (`card_problems`), name — the slot key."""
    out = []
    for name, rel in value.items():
        try:
            card = json.loads((mdir / rel).read_text(encoding="utf-8"))
        except OSError:
            continue  # no file — check_path finding
        except ValueError as e:
            out.append(f"{rel}: JSON does not parse — {e}")
            continue
        out += card_problems(name, card)
    return out


def check_path(value, mdir, problems, where, anchors=True):
    """Slot path: from the module directory or {DF}/; commands and templates with <…> are not checked."""
    if " " in value or "<" in value:
        return
    path, anchor = split_ref(value)
    base = ROOT if path.startswith("{DF}/") else mdir
    if path.startswith("{DF}/maintain/") and not (ROOT / "maintain").is_dir():
        return  # a copy without the maintenance folder (published base, project copy): maintenance slots point there
    target = base / path.removeprefix("{DF}/")
    if not target.exists():
        problems.append(f"{where}: no file {value}")
        return
    if anchors and anchor and f'<a id="{anchor}"></a>' not in target.read_text(encoding="utf-8"):
        problems.append(f"{where}: no anchor #{anchor} in {path}")


def slot_values(slot, value, kind, problems, w):
    """Paths of a slot value by kind (map — values, file — a path or a list); wrong form — finding, None."""
    if kind == "map":
        if not isinstance(value, dict):
            problems.append(f"{w}: kind map — need an object")
            return None
        if slot == "structure.sample":  # the generator's sample (tools/gen/gen.py): only `root` is a path
            if not {"root", "module", "name"} <= set(value):
                problems.append(f"{w}: structure.sample — need root, module, name")
                return None
            return [value["root"]]
        return list(value.values())
    if kind == "file":
        return value if isinstance(value, list) else [value]
    if not isinstance(value, list):
        problems.append(f"{w}: kind {kind} — need a list")
        return None
    return []  # commands and markers — not paths


def check_template(path, version, slots, problems, directions=None):
    """Module template modules/_*/*/module.json: a blank, not a module — no anchors, level or chain; slots — from the
    contract, own `declares` or declared by directions (`directions`: slot → (kind, assembly, missing))."""
    where = path.relative_to(ROOT).as_posix()
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        problems.append(f"{where}: JSON does not parse — {e}")
        return
    problems += [f"{where}: no field {f}" for f in FIELDS if f not in m]
    problems += [f"{where}: {x}" for x in check_title(m)]
    problems += [f"{where}: {x}" for x in check_tools(m.get("tools", []))]
    if m.get("contract") != version:
        problems.append(f"{where}: contract {m.get('contract')}, core has {version}")
    own = {**(directions or {}), **{k: (d.get("kind"), assembly(d.get("assembly")), missing(d.get("missing")))
                                     for k, d in m.get("declares", {}).items() if isinstance(d, dict)}}
    check_declares(m.get("name"), m, slots, {k: [m.get("name")] for k in m.get("declares", {})}, problems, where)
    for slot, value in m.get("slots", {}).items():
        w = f"{where} {slot}"
        if slot not in slots and slot not in own:
            problems.append(f"{w}: slot not in core/modules.md")
            continue
        for v in slot_values(slot, value, (slots.get(slot) or own[slot])[0], problems, w) or []:
            if isinstance(v, str):
                check_path(v, path.parent, problems, w, anchors=False)


TOOL_KEYS = {"name", "why", "required", "check", "version", "min", "ready", "install", "slots"}


def check_tools(value):
    """`tools` field (core/modules.md, «Module»): list of tool objects; [] — none."""
    if not isinstance(value, list):
        return ["tools: need a list ([] — none)"]
    out = []
    for i, x in enumerate(value):
        w = f"tools[{x.get('name', i) if isinstance(x, dict) else i}]"
        if not isinstance(x, dict):
            out.append(f"{w}: not an object")
            continue
        out += [f"{w}: unknown field {k}" for k in sorted(set(x) - TOOL_KEYS)]
        if not (isinstance(x.get("name"), str) and x["name"]) or not (isinstance(x.get("why"), str) and x["why"]):
            out.append(f"{w}: name and why — non-empty strings")
        if not isinstance(x.get("required"), bool):
            out.append(f"{w}: required — true or false")
        for k in ("check", "version", "min"):
            if k in x and not (isinstance(x[k], str) and x[k]):
                out.append(f"{w}: {k} — a non-empty string")
        if "version" in x and "check" not in x or "min" in x and "version" not in x:
            out.append(f"{w}: version needs check, min needs version")
        if isinstance(x.get("version"), str):
            try:
                if re.compile(x["version"]).groups != 1:
                    out.append(f"{w}: version — one capture group")
            except re.error as e:
                out.append(f"{w}: version — regular expression does not parse — {e}")
        if isinstance(x.get("min"), str) and not re.fullmatch(r"\d+(\.\d+){0,2}", x["min"]):
            out.append(f"{w}: min — a version like 3.10")
        if "slots" in x and not (isinstance(x["slots"], list) and x["slots"]
                                 and all(isinstance(v, str) and v for v in x["slots"])):
            out.append(f"{w}: slots — a list of slot names")
        ready = x.get("ready")
        if ready is not None and not (isinstance(ready, dict) and set(ready) <= {"check", "fix"}
                                      and all(isinstance(ready.get(k), str) and ready[k] for k in ("check", "fix"))):
            out.append(f"{w}: ready — {{\"check\", \"fix\"}} strings")
        inst = x.get("install")
        if not (isinstance(inst, dict) and inst and set(inst) <= {"macos", "linux", "url"}
                and all(isinstance(v, str) and v for v in inst.values())):
            out.append(f"{w}: install — an object with macos, linux (commands) and/or url")
    return out


def suggest_glob(g):
    """A file name glob, or a fixed folder (no glob characters, up to two levels) and a name glob (`.github/workflows/*.yml`):
    no root, no `..`, no empty part."""
    parts = g.split("/")
    return len(parts) <= 3 and all(parts) and ".." not in parts and not any(c in x for x in parts[:-1] for c in "*?[")


def check_title(m):
    """`title` — wizard label (`tools/install/wizard.py`): a direction needs one; `suggest` — a direction or a design module
    (wizard preselect) or a test module (its side check folders), file globs."""
    out = []
    t = m.get("title")
    if m.get("kind") == "direction" and not (isinstance(t, str) and 0 < len(t) <= TITLE_MAX):
        out.append(f"title: direction needs a wizard label, a string up to {TITLE_MAX} chars")
    elif t is not None and not (isinstance(t, str) and 0 < len(t) <= TITLE_MAX):
        out.append(f"title: a string up to {TITLE_MAX} chars")
    sug = m.get("suggest")
    if sug is not None:
        if m.get("kind") not in ("direction", "test", "design"):
            out.append("suggest: direction or design (wizard preselect) or test (side check folders of its analyzer, tools/selfcheck/selfcheck.py) only")
        elif not (isinstance(sug, list) and all(isinstance(r, dict) and set(r) == {"file"} and isinstance(r["file"], str)
                                                 and suggest_glob(r["file"]) for r in sug)):
            out.append('suggest: list of {"file": "<file name glob>"} (a fixed folder up to two levels at most: «.github/workflows/*.yml»)')
    return out


def check_recommends(m, allm):
    """`recommends` — a direction or a stack: a list of extras module names (the wizard preselects them on a first setup)."""
    rec = m.get("recommends")
    if rec is None:
        return []
    if m.get("kind") not in ("direction", "stack"):
        return ["recommends: direction or stack only"]
    if not (isinstance(rec, list) and all(isinstance(r, str) for r in rec)):
        return ["recommends: a list of module names"]
    return [f"recommends: {r} — not an extras module ({', '.join(EXTRA_KINDS)})" for r in rec
            if allm.get(r, {}).get("kind") not in EXTRA_KINDS]


SIGN_FILES = ("package.json",)  # files a role sign reads: the root `dependencies` and `devDependencies` keys
SIGN_KEYS = {"file", "dependency", "with"}


def sign_problem(sign) -> str | None:
    """One role sign of `signs` (core/modules.md, «Module»): None — valid. `with` — a plain file name in the clone root,
    so a sign never probes a path outside the clone; a reader of signs skips a sign with a problem."""
    if not isinstance(sign, dict):
        return "not an object"
    extra = sorted(set(sign) - SIGN_KEYS)
    if extra:
        return f"unknown field {', '.join(extra)}"
    if sign.get("file") not in SIGN_FILES:
        return f"file — one of {', '.join(SIGN_FILES)}"
    if not (isinstance(sign.get("dependency"), str) and sign["dependency"].strip()):
        return "dependency — a non-empty string"
    w = sign.get("with")
    if w is not None and not (isinstance(w, str) and w.strip() and w not in (".", "..")
                              and not any(c in w for c in "/\\")):
        return "with — a file name in the clone root (no / or \\, not . or ..)"
    return None


def check_signs(m) -> list[str]:
    """`signs` — a direction or a stack: role signs a system audit reads from a clone's root files."""
    signs = m.get("signs")
    if signs is None:
        return []
    if m.get("kind") not in ("direction", "stack"):
        return ["signs: direction or stack only"]
    if not isinstance(signs, list):
        return ['signs: a list of {"file": "package.json", "dependency": "<name>", "with": "<root file>"?}']
    out = []
    for i, s in enumerate(signs):
        why = sign_problem(s)
        if why:
            out.append(f"signs[{i}]: {why}")
    return out


def check_programs(commands, mychain, allm) -> list[str]:
    """Slot of kind `commands`: the program of each command (`command_program`) is in `tools` of a module of the chain
    or in `core/tools.json` — else the machine check never asks for it."""
    have = {t.get("name") for n in mychain if n in allm for t in allm[n].get("tools", []) if isinstance(t, dict)}
    try:
        have |= {t["name"] for t in json.loads((ROOT / "core" / "tools.json").read_text(encoding="utf-8"))["tools"]}
    except (OSError, ValueError, KeyError, TypeError):
        pass  # core/tools.json is checked on its own
    out = []
    for c in commands:
        prog = command_program(c)[0] if isinstance(c, str) else None
        if prog and prog not in have:
            out.append(f"program {prog} is not in tools of its chain")
    return out


def check_declares(name, m, core_slots, owned, problems, where):
    """Slots declared by a direction module: form, name not from the core and not of another direction."""
    decl = m.get("declares", {})
    if decl and m.get("kind") not in DECLARING:
        problems.append(f"{where}: declares — only in a kind=direction, design or tool module")
        return
    if not isinstance(decl, dict):
        problems.append(f"{where}: declares — need an object")
        return
    for slot, d in decl.items():
        w = f"{where} declares {slot}"
        if slot in core_slots:
            problems.append(f"{w}: slot already in core/modules.md")
        if len(owned.get(slot, [])) > 1:
            problems.append(f"{w}: slot declared by several directions: {', '.join(owned[slot])}")
        if not isinstance(d, dict) or d.get("kind") not in SLOT_KINDS or assembly(d.get("assembly")) not in (LAYERS, REPLACE) \
                or not d.get("missing") or not d.get("about"):
            problems.append(f"{w}: need kind ({'/'.join(SLOT_KINDS)}), assembly ({LAYERS}/{REPLACE}), about, missing")


def check_roles(name, m, mychain, allm, where):
    """`roles` and `chain` slots («Direction module»): own roles — a skill with SKILL.md or an agent, name not from the
    core; a chain step — a core role or an own role of the chain with an agent, level — from the contract."""
    core_roles, levels = chain_spec()
    out, agents, skills = [], set(), set()
    for n in mychain:
        for role, path, is_agent in role_names(allm.get(n, {}).get("slots", {}).get("roles", [])):
            if role is None:
                if n == name:
                    out.append(f"{where} roles: {path} — need skills/<name>/ or agents/<name>.md")
                continue
            (agents if is_agent else skills).add(role)
            if n != name:
                continue
            if is_agent is False and not (m["_dir"] / path / "SKILL.md").is_file():
                out.append(f"{where} roles: no {path.rstrip('/')}/SKILL.md")
            core = ROOT / ("agents" if is_agent else "skills") / (f"{role}.md" if is_agent else role)
            if role in core_roles or core.exists():
                out.append(f"{where} roles: name {role} is taken by a core role")
            other = [o for o in allm if o != name and any(r == role and a == is_agent for r, _, a in
                                                          role_names(allm[o].get("slots", {}).get("roles", [])))]
            if other:  # roles go into one project folder — the second module would overwrite the first
                out.append(f"{where} roles: name {role} — also in module {', '.join(other)}")
            if is_agent and (m["_dir"] / path).is_file():
                fm = re.search(r"^name:\s*(\S+)", (m["_dir"] / path).read_text(encoding="utf-8").split("\n---", 1)[0], re.M)
                if not fm or fm.group(1) != role:
                    out.append(f"{where} roles: {path} — name: in frontmatter {fm.group(1) if fm else 'none'}, need {role}")
    if "chain" in m.get("slots", {}) and m.get("kind") != "direction":
        out.append(f"{where} chain: task chain — only in a kind=direction module (in a stack it would replace the /jdi chain)")
    for step in m.get("slots", {}).get("chain", []) if isinstance(m.get("slots", {}).get("chain"), list) else []:
        role, _, level = str(step).partition(":")
        if role not in core_roles and role not in agents:
            out.append(f"{where} chain: role {role} — not a core role ({', '.join(core_roles)}) and not an agent of the chain's roles slot"
                       + (" (only a skill exists)" if role in skills else ""))
        if level and level not in levels:
            out.append(f"{where} chain: level {level} of step {role} — not one of {', '.join(levels)}")
    return out


def rule_problem(target, name, mychain, allm):
    """(why rule `target` — `file#anchor` of the core or `module:file#anchor` — is not overridable by module `name` with
    chain `mychain`, the module is outside the chain); (None, False) — overridable."""
    owner, _, ref = target.rpartition(":")
    path, anchor = split_ref(ref)
    if owner:
        if owner == name or owner not in mychain:
            return f"module {owner} is not in the chain {' → '.join(mychain)}", True
        base, kind = allm[owner]["_dir"], f"module {owner}"
    else:
        base, kind = ROOT, "core"
    file = base / path
    line = next((ln for ln in file.read_text(encoding="utf-8").split("\n") if f'<a id="{anchor}"></a>' in ln),
                None) if file.is_file() and anchor and not (not owner and path.startswith("modules/")) else None
    if line is None:
        return f"no anchor in the {kind} file", False
    if find(line, "modules.overridable") < 0:
        return f"rule not marked «{OVERRIDABLE}»", False
    if find(line, "level.security") >= 0:
        return f"{en('level.security')} is not overridable", False
    return None, False


def check_override(target, mine, name, mychain, allm, mdir, problems, where):
    """Override of a core rule (`file#anchor`) or of a chain module rule (`module:file#anchor`)."""
    w = f"{where} overrides {target}"
    why, outside = rule_problem(target, name, mychain, allm)
    if why:
        problems.append(f"{w}: {why}")
    if not outside:
        check_path(mine, mdir, problems, w)


def full_slots(inchain) -> tuple:
    """Slots of the full level for this chain: `FULL`, plus `layers.check` when the chain has layer rules (`LAYERED`)."""
    return FULL + ((LAYERS_CHECK,) if any(s in inchain for s in LAYERED) else ())


def level_low(inchain) -> bool:
    """The chain's slots give a level below full (`full_slots`)."""
    return not all(s in inchain for s in full_slots(inchain))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", action="append", default=[], help="own module folder outside modules/")
    ap.add_argument("--project", help="project root: also its own modules from .jdi/modules.json")
    ap.add_argument("--chain", metavar="NAME", help="check one module and its transitive dependencies")
    a = ap.parse_args(argv)
    version, slots = contract()
    allm = manifests(tolerant=True)
    problems, info = [], []
    if a.project:
        project_modules(a.project, allm)
    elif a.chain and a.chain not in allm and not a.module:  # an own module of the current project (the workshop's `workshop`)
        try:
            project_modules(Path.cwd(), allm)
        except (OSError, ValueError, KeyError, TypeError):
            pass  # an unreadable list — the chain error below names the module
    for folder in a.module:
        try:
            m = load(folder, str(folder))
        except (OSError, ValueError) as e:
            problems.append(f"{folder}: no readable module.json — {e}")
            continue
        if m.get("name") in allm:
            problems.append(f"{folder}/module.json: name {m.get('name')} is taken by module {module_root(allm[m['name']])}")
            continue
        allm[m.get("name", Path(folder).name)] = m
    selected = list(allm)
    if a.chain:
        try:
            selected = chain(a.chain, allm)
            info.append("chain: " + " → ".join(selected))
        except ValueError as e:
            problems.append(str(e))
            selected = [a.chain] if a.chain in allm else []
    invalid_objects = {}
    for name, m in allm.items():
        invalid = [field for field in ("slots", "overrides", "ab", "declares")
                   if not isinstance(m.get(field, {}), dict)]
        if invalid:
            invalid_objects[name] = invalid
            allm[name] = {**m, **dict.fromkeys(invalid, {})}
    owned = owners(allm)
    if not a.chain:
        extra_slots = declared(allm)
        for d in sorted(p for p in MODULES.iterdir() if p.is_dir()):
            if d.name.startswith("_"):  # module templates
                for t in sorted(d.glob("*/module.json")):
                    check_template(t, version, slots, problems, extra_slots)
            elif not (d / "module.json").is_file():
                problems.append(f"modules/{d.name}: no module.json")
    for name in selected:
        m = allm[name]
        mdir = m["_dir"]
        where = f"{m['_source'] if '_source' in m else 'modules/' + mdir.name}/module.json"
        if "_read_error" in m:
            problems.append(f"{where}: no readable module.json — {m['_read_error']}")
            continue
        problems.extend(f"{where}: {field} — need an object" for field in invalid_objects.get(name, []))
        problems += [f"{where}: no field {f}" for f in FIELDS if f not in m]
        if name != mdir.name:
            problems.append(f"{where}: name {name} does not match the directory")
        if "_source" in m or "_pack" in m:  # a module of another source or pack — by the compatibility rule (manifest.compatible)
            why = compatible(m.get("contract"), version)
            if why:
                problems.append(f"{where}: {why}")
        elif m.get("contract") != version:  # framework modules — fixed in the same commit as the contract
            problems.append(f"{where}: contract {m.get('contract')}, core has {version}")
        if m.get("kind") not in KINDS:
            problems.append(f"{where}: kind {m.get('kind')} not one of {sorted(KINDS)}")
        if not (mdir / "README.md").is_file():
            problems.append(f"{where}: no module README.md")
        try:
            mychain = chain(name, allm)
        except ValueError as e:
            problems.append(f"{where}: {e}")
            mychain = [name]
        for target, mine in m.get("overrides", {}).items():
            check_override(target, mine, name, mychain, allm, mdir, problems, where)
        check_declares(name, m, slots, owned, problems, where)
        if m.get("kind") == "direction":
            problems += [f"{where}: a direction module has no {f} — it is connected by a stack's requires or by the project list"
                         for f in ("detect", "default") if m.get(f)]
        problems += [f"{where}: {x}" for x in check_title(m)]
        problems += [f"{where}: {x}" for x in check_recommends(m, allm)]
        problems += [f"{where}: {x}" for x in check_signs(m)]
        problems += [f"{where}: {x}" for x in check_tools(m.get("tools", []))]
        for slot, value in m.get("slots", {}).items():
            w = f"{where} {slot}"
            if slot in owned:
                mine_dirs = [d for d in owned[slot] if d in mychain]
                if not mine_dirs and m.get("kind") != "org":
                    problems.append(f"{w}: slot of direction {', '.join(owned[slot])} — not in the chain {' → '.join(mychain)}")
                    continue
                d = allm[(mine_dirs or owned[slot])[0]]["declares"][slot]
                kind, asm = (d.get("kind"), assembly(d.get("assembly"))) if isinstance(d, dict) else (None, None)
            elif slot not in slots:
                problems.append(f"{w}: slot not in core/modules.md nor in directions")
                continue
            else:
                kind, asm, _ = slots[slot]
            is_org = m.get("kind") == "org"
            if slot.startswith("org.") and not is_org:
                problems.append(f"{w}: organization slot — only in a kind=org module")
            elif is_org and not slot.startswith("org.") and asm != LAYERS:
                problems.append(f"{w}: an organization module fills only org.* and «{LAYERS}» slots")
            if slot.startswith("host.") != (m.get("kind") == "host") and slot != GUARD:
                problems.append(f"{w}: host.* slots — only in a kind=host module, and it fills only them and {GUARD}")
            if slot.startswith("tracker.") != (m.get("kind") == "tracker") and slot != GUARD:
                problems.append(f"{w}: tracker.* slots — only in a kind=tracker module, and it fills only them and {GUARD}")
            if slot == GUARD and isinstance(value, str):
                problems += [f"{w}: {p}" for p in check_guard(mdir / value, mdir)]
            if slot == MODEL_CARDS and isinstance(value, dict):
                problems += [f"{w}: {p}" for p in check_cards(value, mdir)]
            if slot == MODEL_DEFAULT and isinstance(value, str):
                if m.get("kind") != "runtime":
                    problems.append(f"{w}: only in a kind=runtime module")
                try:
                    cfg = json.loads((mdir / value).read_text(encoding="utf-8"))
                except OSError:
                    cfg = None  # no file — check_path finding
                except ValueError as e:
                    problems.append(f"{w}: JSON does not parse — {e}")
                    cfg = None
                if cfg is not None:
                    cards = m.get("slots", {}).get(MODEL_CARDS, {})
                    problems += [f"{w}: {p}" for p in default_problems(cfg, cards if isinstance(cards, dict) else {})]
            values = slot_values(slot, value, kind, problems, w)
            if values is None:
                continue
            if kind == "commands":
                problems += [f"{w}: {x}" for x in check_programs(value, mychain, allm)]
            for v in values:
                if not isinstance(v, str):
                    problems.append(f"{w}: value is not a string")
                    continue
                check_path(v, mdir, problems, w)
            raw = value if isinstance(value, list) else list(value.values()) if isinstance(value, dict) else [value]
            if slot not in MAINTENANCE and any(isinstance(v, str) and "{DF}/maintain/" in v for v in raw):
                problems.append(f"{w}: points into maintain/ — absent from a project copy (only maintenance slots "
                                f"{', '.join(MAINTENANCE)} may)")
        have = set(m.get("slots", {}))
        if m.get("kind") == "stack":
            inchain = {s for n in mychain if n in allm for s in allm[n].get("slots", {})}
            lack = [s for s in REQUIRED if s not in inchain]
            if lack:
                problems.append(f"{where}: no mandatory slots in the chain {' → '.join(mychain)}: {', '.join(lack)}")
            else:
                level = "full" if all(s in inchain for s in full_slots(inchain)) else "basic" if all(
                    s in inchain for s in BASIC) else "incomplete"
                info.append(f"{name}: level {level} (chain {' → '.join(mychain)})")
            mine = m.get("slots", {})
            if level_low(inchain) and "lint" not in mine and "lint.engine" not in mine:
                kids = sorted(o for o in allm if o != name and allm[o].get("slots", {}).get("lint.engine")
                              and isinstance(req := allm[o].get("requires"), list) and name in req)
                if kids:
                    info.append(f"warning: {name}: level below full, the analyzer only in the module(s) over it "
                                f"({', '.join(kids)}) — check whether its mechanics are shared and belong in {name}")
        if m.get("kind") == "org":
            problems += [f"{where}: an organization module has no {f} — it is connected only by the project list"
                         for f in ("detect", "default") if m.get(f)]
            if m.get("requires"):
                problems.append(f"{where}: an organization module has empty requires — it does not sit on a stack")
        if m.get("kind") == "host" and m.get("requires"):
            problems.append(f"{where}: a hosting module has empty requires — it does not sit on a stack")
        if m.get("kind") == "tracker" and m.get("requires"):
            problems.append(f"{where}: a tracker module has empty requires — it belongs to no direction")
        if "always" in m:  # R18: installed with every project — a tool module without detection, on «always» modules only
            if not isinstance(m["always"], bool):
                problems.append(f"{where}: always — need true or false")
            elif m["always"]:
                if m.get("kind") != "tool":
                    problems.append(f"{where}: always — only a tool module is installed with every project")
                problems += [f"{where}: an always module has no {f} — it is installed with every project"
                             for f in ("detect", "default") if m.get(f)]
                dependencies = m.get("requires", [])
                if isinstance(dependencies, list):
                    problems += [f"{where}: always module requires {r} — it must be always too"
                                 for r in dependencies if isinstance(r, str) and r in allm and allm[r].get("always") is not True]
        if m.get("kind") == "tool":  # core/modules.md, «Tool module»
            problems += [f"{where}: a tool module has no {f} — it comes by the project list or a chain"
                         for f in ("detect", "default") if m.get(f)]
            dependencies = m.get("requires", [])
            if isinstance(dependencies, list):
                problems += [f"{where}: requires {r} — a tool module stands on tool modules only"
                             for r in dependencies if isinstance(r, str)
                             and allm.get(r, {}).get("kind") not in (None, "tool")]
            problems += [f"{where} declares {s}: a tool module's slot is named «{name}.<what>»"
                         for s in m.get("declares", {}) if not s.startswith(f"{name}.")]
        if m.get("kind") == "direction":
            lack = [s for s in ("checklist", "review.tags") if s not in have]
            if lack:
                problems.append(f"{where}: the direction lacks mandatory slots: {', '.join(lack)}")
        problems += check_roles(name, m, mychain, allm, where)
        engines = m.get("slots", {}).get("lint.engine", {})
        if isinstance(engines, dict) and len(engines) > 1:
            problems.append(f"{where} lint.engine: one engine or profile per module, keys — {len(engines)}")
        if m.get("kind") == "runtime" and "runtime.ops" not in have:
            problems.append(f"{where}: no runtime.ops slot")
        files = [p.relative_to(mdir).as_posix() for p in mdir.rglob("*") if p.is_file()]
        for group, pats in m.get("ab", {}).items():
            for pat in pats:
                if not any(fnmatch.fnmatch(f, pat) or f.startswith(pat.removesuffix("**")) for f in files):
                    problems.append(f"{where} ab.{group}: {pat} matches no file")
        others = [o for o in allm if o not in mychain]
        for f in mdir.rglob("*"):
            if not f.is_file() or f.suffix not in TEXT or any(x in f.as_posix() for x in ("/reference/", "/official/", "/vendor/")):
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
            rel = f.relative_to(mdir).as_posix()
            bad = sorted({m[1] for m in BLOCKED_NAME.findall(text)})
            if BLOCKED_FILE.search(rel):
                bad.append(rel)
            if bad:
                problems.append(f"modules/{name}/{rel}: artifact name refused to a subagent (report/summary/findings): {', '.join(bad)}")
            for o in others:
                n = len(re.findall(rf"(?:modules/|\.\./){re.escape(o)}/", text))
                if n:
                    problems.append(f"modules/{name}/{f.relative_to(mdir)}: path references to module {o} outside the chain — {n}")
    if not a.chain:
        keys = {}
        for n, m in allm.items():
            for k in (m.get("slots", {}).get("lint.engine") or {}):
                keys.setdefault(k, []).append(n)
        problems += [f"lint.engine: key {k} in several modules: {', '.join(ns)}" for k, ns in keys.items() if len(ns) > 1]
        defaults = [n for n, m in allm.items() if m.get("default")]
        for slot, (_, asm, _) in slots.items():
            fill = [n for n in defaults if slot in allm[n].get("slots", {})]
            if asm == REPLACE and len(fill) > 1:
                problems.append(f"«{REPLACE}» slot {slot} in several default modules: {', '.join(fill)}")
        problems += [f"core/guard.json: {p}" for p in check_guard(ROOT / "core" / "guard.json", ROOT)]
        for rel in ("core/tools.json", "maintain/tools.json"):
            f = ROOT / rel
            if f.is_file():
                try:
                    problems += [f"{rel}: {p}" for p in check_tools(json.loads(f.read_text(encoding="utf-8"))["tools"])]
                except (OSError, ValueError, KeyError, TypeError) as e:
                    problems.append(f"{rel}: need an object with tools — {e}")
        if not any(m.get("kind") == "runtime" and m.get("default") for m in allm.values()):
            problems.append("no runtime module with default: true")
    for line in info:
        print(f"  {line}")
    for p in problems:
        print(f"  {p}")
    print(f"modules: {len(selected)}; contract {version}, slots {len(slots)}; {en('modules.findings')} {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
