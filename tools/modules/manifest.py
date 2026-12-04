"""Module manifests and the project's module list — shared by slots.py and tools/modules/check.py (core/modules.md).

Contract slots and the contract version are read from the «Slots» table of `core/modules.md` — one list, none in code;
direction slots (kind=direction) come from the `declares` field of its manifest (`declared`): the core does not know them.
Directories `modules/_*` are module templates (`modules/_template/org/`), not modules: `manifests()` skips them.
Own modules of a project (made by `tools/modules/new.py --path`, outside the framework): a `.jdi/modules.json` line whose
`source` is not `{DF}/…` — a folder from the project root; `project_modules` loads them into the manifests.
Module packs (a repository with `pack.json` and `modules/<name>/`, core/modules.md, «Module packs»): at install time —
folders from `JDI_PACKS` (`tools/install/packs.py`) join the manifests, `_pack` — the pack name, `_pack_dir` — its folder;
in a project copy the pack's modules are copied into `modules/` and `VERSION` (field `packs`) names them — `_pack` too.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from workdir import work_path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "lang"))
from terms import en, forms, is_term, rx  # noqa: E402

MODULES = ROOT / "modules"
CONTRACT = ROOT / "core" / "contract.md"  # task chain line (chain_spec)
MODULES_DOC = ROOT / "core" / "modules.md"  # version and the «Slots» table
PROJECT_LIST = ".jdi/modules.json"
PACKS_ENV = "JDI_PACKS"  # install time: {"<pack>": {"dir": folder, "source": as given}} — tools/install/packs.py
LAYERS, REPLACE = en("modules.assembly.layers"), en("modules.assembly.replace")
FROM_LIST, FROM_DETECT = "list", "detection"  # project_modules: where the module names come from


def assembly(value):
    """Assembly of a slot in English («layers» | «replace»); Russian forms accepted; anything else — as is."""
    if isinstance(value, str):
        for key in ("modules.assembly.layers", "modules.assembly.replace"):
            if is_term(value, key):
                return en(key)
    return value


def missing(value):
    """«missing» cell of a slot: the mandatory-slot value («error») in English, other text as is."""
    return en("modules.missing.error") if isinstance(value, str) and is_term(value, "modules.missing.error") else value


NOT_PROGRAMS = frozenset("cd if then else fi for while do done case printf echo test [ export set true false exit command "
                         "exec sh bash env time".split())  # shell builtins and wrappers: not a program a module installs
PROBE = re.compile(r"\bprobe\s+\S+\s+--\s+(\S+)")
ASSIGN = re.compile(r"""[A-Za-z_]\w*=(?:"[^"]*"|'[^']*'|\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`|\S)*\s*""")


def uncomment(cmd: str) -> str:
    """The command without a ` # …` comment that starts outside quotes."""
    quote = None
    for i, c in enumerate(cmd):
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c == "#" and (i == 0 or cmd[i - 1].isspace()):
            return cmd[:i]
    return cmd


def command_program(cmd: str) -> tuple[str | None, bool]:
    """(program, from `probe`) of a slot command: `… probe <format> -- <prog> …` → (<prog>, True), a shell word
    (`sh -c …`) there → (None, True); otherwise the first
    word of the first simple command, `X=…` assignments skipped; a shell word (`NOT_PROGRAMS`), a path, a `{` word or a `<` placeholder →
    (None, False)."""
    cmd = uncomment(cmd)
    found = PROBE.search(cmd)
    if found:
        return (None if found.group(1) in NOT_PROGRAMS else found.group(1)), True  # `probe x -- sh -c …`: no program
    sys.path.insert(0, str(ROOT / "tools" / "guard"))
    from guard import split_commands  # noqa: PLC0415 — the stops' own line splitter
    parts, _ = split_commands(cmd)
    if not parts:
        return None, False
    first = parts[0]
    while (m := ASSIGN.match(first)):
        first = first[m.end():]
    words = first.split()
    if not words or words[0] in NOT_PROGRAMS or "/" in words[0] or "{" in words[0] or words[0].startswith("<"):
        return None, False  # `<project …>` — a template placeholder, not a program
    return words[0].strip("'\""), False


def contract():
    """(contract version, {slot: (kind, assembly, missing)}) from core/modules.md; assembly — «layers» or «replace»."""
    text = MODULES_DOC.read_text(encoding="utf-8")
    version = re.search(rx("modules.contract_version") + r": \*\*([\d.]+)\*\*", text).group(1)
    section = re.split(r"\n## " + rx("modules.slots") + r"(?!\w)", text, maxsplit=1)[1]
    assemblies = rx("modules.assembly.layers", "modules.assembly.replace")
    slots = {}
    for m in re.finditer(rf"^\| `([\w.-]+)` \| (\w+) \| ({assemblies}) \| [^|]+ \| ([^|]+) \|$", section, re.M):
        slots[m.group(1)] = (m.group(2), assembly(m.group(3)), missing(m.group(4).strip()))
    return version, slots


def chain_spec():
    """(core roles, check levels) for the `chain` slot — from the `<a id="chain"></a>` line of core/contract.md."""
    line = next(ln for ln in CONTRACT.read_text(encoding="utf-8").split("\n") if '<a id="chain"></a>' in ln)
    roles = re.findall(r"`([\w-]+)`", re.search(rx("contract.core_roles") + r":\s*((?:`[\w-]+`(?:,\s*|\s+and\s+)?)+)",
                                                 line).group(1))
    levels = re.findall(r"`(\w+)` — [«\"“]", re.split(rx("contract.levels"), line, maxsplit=1)[1])
    return roles, levels


EXTRA_KINDS = ("host", "nav", "test", "tracker", "design", "tool")  # the installer's extras step (`--extras`)
OFFER_KINDS = ("direction", "design", "tracker", "test", "tool")  # modules a task may need — `slots.py` names the missing ones


def role_names(value):
    """[(role name, path, is agent)] from the `roles` slot value: `skills/<name>/` and `agents/<name>.md`; other — name None."""
    out = []
    for v in value if isinstance(value, list) else [value]:
        m = re.fullmatch(r"skills/([\w-]+)/?|agents/([\w-]+)\.md", v) if isinstance(v, str) else None
        out.append(((m.group(1) or m.group(2)) if m else None, v, bool(m and m.group(2))))
    return out


def role_needed(skill_md, all_manifests, names):
    """Is a core role installed into a project of modules `names`: its `SKILL.md` frontmatter line `install-when:` —
    `chain <step>` (a project module's `chain` slot names the step), `slot <name>` (a project module fills the slot);
    no line — always. The agent of the same name follows its skill (core/modules.md#core-on-demand)."""
    try:
        head = Path(skill_md).read_text(encoding="utf-8").split("\n---", 1)[0]
    except OSError:
        return True
    m = re.search(r"^install-when:\s*(chain|slot)\s+([\w.-]+)\s*$", head, re.M)
    if not m:
        return True
    slots = [all_manifests[n].get("slots", {}) for n in names if n in all_manifests]
    if m.group(1) == "slot":
        return any(m.group(2) in s for s in slots)
    return any(isinstance(step, str) and step.split(":")[0] == m.group(2) for s in slots for step in s.get("chain") or [])


DECLARING = ("direction", "design", "tool")  # kinds whose manifest may declare its own slots


def declared(all_manifests, names=None):
    """{slot: (kind, assembly, missing)} — slots declared by direction modules from names (None — all)."""
    out = {}
    for n, m in all_manifests.items():
        if m.get("kind") in DECLARING and (names is None or n in names):
            for slot, d in m.get("declares", {}).items():
                if isinstance(d, dict):
                    out.setdefault(slot, (d.get("kind"), assembly(d.get("assembly")), missing(d.get("missing", ""))))
    return out


def owners(all_manifests):
    """{direction slot: [directions that declared it]}."""
    out = {}
    for n, m in all_manifests.items():
        if m.get("kind") in DECLARING:
            for slot in m.get("declares", {}):
                out.setdefault(slot, []).append(n)
    return out


def pack_sources() -> dict:
    """Packs fetched for this install run (`JDI_PACKS`): {name: {"dir", "source"}}; none or unparsable — empty."""
    try:
        data = json.loads(os.environ.get(PACKS_ENV) or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def installed_packs() -> dict:
    """Packs copied into this framework copy — field `packs` of `VERSION` (a project copy only; the clone has none):
    {name: {"version", "contract", "source", "modules"}}."""
    try:
        data = json.loads((ROOT / "VERSION").read_text(encoding="utf-8")).get("packs", {})
    except (OSError, ValueError, AttributeError):
        return {}
    return data if isinstance(data, dict) else {}


def read_manifest(path, tolerant):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("name", ""), str):
            raise ValueError("expected a manifest object with a string name")
        return data
    except (OSError, ValueError) as exc:
        if not tolerant:
            raise
        return {"_read_error": str(exc)}


def read(folder):
    """Manifest of one module folder; {} when it is missing or broken (a reader that skips such a module)."""
    try:
        return read_manifest(Path(folder) / "module.json", tolerant=False)
    except (OSError, ValueError):
        return {}


def manifests(*, tolerant=False, root=None):
    """{name: manifest} of all modules/*/module.json except templates modules/_*; the manifest gets a `_dir` key.
    Pack modules: copied ones (`installed_packs`) get `_pack`; fetched ones (`pack_sources`) are added with `_pack` and
    `_pack_dir` — a module the framework also has is taken from the pack.
    `root` — another framework tree (a checked root, a git ref): its `modules/` only, no packs."""
    out = {}
    copied = {} if root else {m: p for p, v in installed_packs().items() if isinstance(v, dict) for m in v.get("modules", [])}
    for path in sorted((Path(root) / "modules" if root else MODULES).glob("*/module.json")):
        if path.parent.name.startswith("_"):
            continue
        data = read_manifest(path, tolerant)
        data["_dir"] = path.parent
        name = data.get("name", path.parent.name)
        if name in copied:
            data["_pack"] = copied[name]
        out[name] = data
    for pack, spec in ({} if root else pack_sources()).items():
        folder = Path(spec.get("dir", "")) if isinstance(spec, dict) else Path()
        for path in sorted((folder / "modules").glob("*/module.json")) if spec else []:
            if path.parent.name.startswith("_"):
                continue
            data = read_manifest(path, tolerant)
            data["_dir"], data["_pack"], data["_pack_dir"] = path.parent.resolve(), pack, folder.resolve()
            out[data.get("name", path.parent.name)] = data
    return out


def fillers(all_manifests, slot):
    """[(name, manifest, value)] of the modules filling `slot`, by name (`core/modules.md`, «Core reference to a module»)."""
    return [(n, m, (m.get("slots") or {})[slot]) for n, m in sorted(all_manifests.items())
            if isinstance(m.get("slots"), dict) and slot in m["slots"]]


def source_dir(project, source):
    """Folder of a project list line: `{DF}/…` — in the framework; otherwise from the project root (an absolute or `~/…`
    path still loads — the installer refuses a module outside the project: it would not travel with the project)."""
    if source.startswith("{DF}/"):
        return ROOT / source.removeprefix("{DF}/")
    p = Path(os.path.expanduser(source))
    return p if p.is_absolute() else Path(project) / p


def load(folder, source):
    """Manifest of a module outside `modules/` (`_dir` — its folder, `_source` — as the project list writes it)."""
    data = read_manifest(Path(folder) / "module.json", tolerant=False)
    data["_dir"], data["_source"] = Path(folder).resolve(), source
    return data


def module_root(m):
    """Module folder for a role: `{DF}/modules/<dir>` or the project's own module `source`."""
    return m.get("_source") or f"{{DF}}/modules/{m['_dir'].name}"


def org_modules(all_manifests):
    """Names of organization modules (kind=org): connected only by the project list."""
    return [n for n, m in all_manifests.items() if m.get("kind") == "org"]


def detected(manifest, project):
    """The module's `detect` rule matches the project."""
    for rule in manifest.get("detect", []):
        f = Path(project) / rule["file"]
        if f.is_file() and rule.get("contains", "") in f.read_text(encoding="utf-8", errors="replace"):
            return True
    return False


def suggested(manifest, project):
    """A `suggest` glob of the module (a direction or a design module — the wizard's preselect) matches in the project root."""
    return any(any(Path(project).glob(r["file"])) for r in manifest.get("suggest", [])
               if isinstance(r, dict) and r.get("file"))


def compatible(module_contract, core_contract):
    """None — a module built for `module_contract` works on a core with `core_contract`, else the reason (one line).
    The one compatibility rule (core/modules.md, «Contract version»): 0.x — only the same version (0.x may break in any
    version); from 1.0 — the same major and the module's minor not above the core's (a module needing a newer core — not)."""
    try:
        mod = [int(x) for x in str(module_contract).split(".")[:2]]
        core = [int(x) for x in str(core_contract).split(".")[:2]]
    except ValueError:
        return f"contract {module_contract!r} is not a version"
    if len(mod) < 2 or len(core) < 2:
        return f"contract {module_contract!r} is not major.minor"
    if core[0] == 0 or mod[0] == 0:
        return None if mod == core else f"built for contract {module_contract}, the core has {core_contract} (0.x — only the same)"
    if mod[0] != core[0]:
        return f"built for contract {module_contract}, the core has {core_contract} (another major)"
    if mod[1] > core[1]:
        return f"built for contract {module_contract}, the core has {core_contract} (needs a newer core)"
    return None


def pack_info(folder) -> dict:
    """`pack.json` of a pack folder: {name, version, contract, framework, modules}; ValueError — missing or unparsable."""
    try:
        data = json.loads((Path(folder) / "pack.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"{folder}: no readable pack.json ({type(e).__name__})") from None
    if not isinstance(data, dict) or not data.get("name"):
        raise ValueError(f"{folder}/pack.json: no name")
    return data


def incompatible(all_manifests, names):
    """Lines «module: reason» for modules of another source among `names` whose contract does not fit the core: an own
    project module (`_source`) by its contract; a fetched pack module (`_pack_dir`) by its contract and the pack's."""
    core = contract()[0]
    out = []
    for n in names:
        m = all_manifests.get(n, {})
        if "_source" not in m and "_pack_dir" not in m:
            continue
        why = compatible(m.get("contract"), core)
        if not why and "_pack_dir" in m:
            try:
                why = compatible(pack_info(m["_pack_dir"]).get("contract"), core)
            except ValueError as e:
                why = str(e)
            why = why and f"pack {m['_pack']}: {why}"
        if why:
            out.append(f"{n} ({m.get('_source') or 'pack ' + m['_pack']}): {why}")
    return out


def list_path(project) -> Path:
    """The project's module list `.jdi/modules.json` (an older install — its old place)."""
    return work_path(project, Path(PROJECT_LIST).name)


def write_list(project, rows) -> Path:
    """Writes the project's module list `.jdi/modules.json` (`{"modules": rows}`; the folder is created); its path."""
    path = Path(project) / PROJECT_LIST
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"modules": rows}), encoding="utf-8")
    return path


def list_rows(project) -> list:
    """Rows of the project's module list (`name` or `{name, source, pack}`); missing or broken — []."""
    try:
        rows = json.loads(list_path(project).read_text(encoding="utf-8")).get("modules", [])
    except (OSError, ValueError, AttributeError):
        return []
    return rows if isinstance(rows, list) else []


def always_modules(all_manifests) -> list:
    """Names of the modules with `always: true` (installed with every project, not written to its list), by name."""
    return sorted(n for n, m in all_manifests.items() if m.get("always") is True)


def with_always(names, all_manifests) -> list:
    """`names` plus the always modules not in them (the sign is `always`; an empty `detect` is no detection sign)."""
    return list(names) + [n for n in always_modules(all_manifests) if n not in names]


def project_modules(project, all_manifests):
    """(project module names, source: 'list' | 'detection'); always modules are appended on both paths; own modules of the list (`source` not `{DF}/…`) are added to
    all_manifests (a name taken by a framework module — the framework one stays)."""
    lst = list_path(project)
    if lst.is_file():
        rows = [r if isinstance(r, dict) else {"name": r} for r in json.loads(lst.read_text(encoding="utf-8"))["modules"]]
        for r in rows:
            src = r.get("source") or ""
            if r.get("name") not in all_manifests and src and not src.startswith("{DF}/"):
                folder = source_dir(project, src)
                if (folder / "module.json").is_file():
                    all_manifests[r["name"]] = load(folder, src)
        return with_always([m["name"] for m in rows], all_manifests), FROM_LIST
    names = [n for n, m in all_manifests.items() if detected(m, project) or m.get("default")]
    return with_always(names, all_manifests), FROM_DETECT


def chain(name, all_manifests):
    """Module chain from general to specific: transitive requires, then the module itself.
    ValueError — a cycle or a dependency without a module."""
    out = []

    def visit(n, path):
        if n in path:
            raise ValueError(f"dependency cycle: {' → '.join(path + [n])}")
        if n not in all_manifests:
            raise ValueError(f"dependency {n} — no such module (chain {' → '.join(path)})")
        requires = all_manifests[n].get("requires", [])
        if not isinstance(requires, list) or not all(isinstance(r, str) for r in requires):
            raise ValueError(f"{n}: requires — expected a list of module names")
        for r in requires:
            visit(r, path + [n])
        if n not in out:
            out.append(n)

    visit(name, [])
    return out


def chain_tops(names, all_manifests, chains):
    """Stack and direction table owners in project order. Inherited directions share the stack table."""
    stacks = [name for name in names if all_manifests[name]["kind"] == "stack"]
    inherited = {name for stack in stacks for name in chains[stack][:-1]}
    return [name for name in stacks if name not in inherited] + [
        name for name in names if all_manifests[name]["kind"] == "direction" and name not in inherited
    ]


def split_ref(value):
    """'file.md#anchor' → ('file.md', 'anchor' | None)."""
    path, _, anchor = value.partition("#")
    return path, anchor or None


def lint_engines(all_manifests):
    """{name: (module, file path)} — `lint.engine` slot (`tools/lint/lint.py`): name — a stack or a profile (`lint_profile`)."""
    out = {}
    for n, m in all_manifests.items():
        for key, path in m.get("slots", {}).get("lint.engine", {}).items():
            out[key] = (n, m["_dir"] / path)
    return out


def example_owner(all_manifests, project):
    """Module whose `example` folder holds `project` (a module example inside the framework), else None."""
    p = Path(project).resolve()
    for n, m in sorted(all_manifests.items()):
        ex = m.get("slots", {}).get("example")
        if not ex or "_dir" not in m:
            continue
        d = (m["_dir"] / (ex[0] if isinstance(ex, list) else ex).split("#")[0].rstrip("/")).resolve()
        if p == d or d in p.parents:
            return n
    return None


def lint_modules(project, all_manifests):
    """Module names the analyzer profile is chosen by (`tools/lint/lint.py`): a module example folder — the owner module's
    chain (an example carries no module list of its own); else the nearest `.jdi/modules.json` up to the git root (a
    subproject of a repository); else detection in the folder itself."""
    owner = example_owner(all_manifests, project)
    if owner:
        return chain(owner, all_manifests)
    p = Path(project).resolve()
    for d in [p, *p.parents]:
        if list_path(d).is_file():
            return project_modules(d, all_manifests)[0]
        if (d / ".git").exists():
            break
    return project_modules(p, all_manifests)[0]


def lint_profile(project, stack, all_manifests):
    """`lint.engine` key of the most specific analyzer profile of `stack` among the project's modules (`laravel`, a package set over
    it, `gosdk-github`…); None — the stack engine only (plain PHP, Go without SDK). ValueError — two profiles not on one chain
    (two SDK modules of one stack): the project list must keep one."""
    entries = lint_engines(all_manifests)
    if stack not in entries:
        return None
    engine = entries[stack][0]
    names = set(lint_modules(project, all_manifests))
    own = {}
    for key, (m, _) in entries.items():
        try:
            if m != engine and m in names and engine in chain(m, all_manifests):
                own[m] = key
        except ValueError:
            continue
    leaves = [m for m in own if not any(m != o and m in chain(o, all_manifests) for o in own)]
    if len(leaves) > 1:
        raise ValueError(f"two analyzer profiles of stack {stack} in the project modules: {', '.join(sorted(leaves))} — "
                         f"keep one in {PROJECT_LIST}")
    return own[leaves[0]] if leaves else None


def stack_modules(all_manifests, stack):
    """Modules whose chain has the module `stack` (`go` → go and its SDK modules), sorted by name."""
    out = []
    for n in sorted(all_manifests):
        try:
            if stack in chain(n, all_manifests):
                out.append(n)
        except ValueError:
            continue
    return out


def stack_examples(all_manifests, stack):
    """{example folder from the repository root: (analyzer profile, modules of its chain from `stack` on)} — every module
    of the stack that fills `example` and `lint`; profile — `lint_profile` of the folder (the owner module's chain; the
    stack's own example — None). The one place maintenance tools take a stack's examples from: a new SDK module plugs in by
    its folder."""
    out = {}
    for n in stack_modules(all_manifests, stack):
        slots = all_manifests[n].get("slots", {})
        ex, cmds = slots.get("example"), slots.get("lint")
        if not ex or not cmds:
            continue
        folder = (ex[0] if isinstance(ex, list) else ex).split("#")[0].rstrip("/")
        path = all_manifests[n]["_dir"] / folder
        if not path.is_dir():
            continue
        ch = chain(n, all_manifests)
        out[path.relative_to(ROOT).as_posix()] = (lint_profile(path, stack, all_manifests), set(ch[ch.index(stack):]))
    return out


def stack_lint_dirs(all_manifests, stack):
    """Analyzer folders of the stack's modules (from the repository root, with a trailing «/»): the folders of their
    `lint.engine` files and their `lint/` (line rules, silence profiles live there without an engine)."""
    out = []
    for n in stack_modules(all_manifests, stack):
        m = all_manifests[n]
        dirs = [(m["_dir"] / path).parent for path in m.get("slots", {}).get("lint.engine", {}).values()]
        dirs += [m["_dir"] / "lint"] if (m["_dir"] / "lint").is_dir() else []
        out += [d.relative_to(ROOT).as_posix() + "/" for d in dirs]
    return list(dict.fromkeys(out))


def project_chains(project, add=(), strict=False):
    """(manifests, module names): every project module and its chain, general to specific, each once — the one walk of a
    project's slots (`project_slot`, `project_slot_entries`). A broken chain — that module skipped; `strict` — ValueError
    instead (the stops: a lost module's stops must be named, not dropped); a listed name without a manifest — skipped.
    `add` — modules beyond the found ones (an audit component's direction by its role: a direction has no detection)."""
    allm = manifests()
    names, _ = project_modules(project, allm)
    names = [*names, *(n for n in add if n in allm and n not in names)]
    out = []
    for n in names:
        if strict and n not in allm:
            continue
        try:
            ch = chain(n, allm)
        except ValueError:
            if strict:
                raise
            continue
        out += [m for m in ch if m not in out]
    return allm, out


def project_slot(project, slot, add=()):
    """Values of a list slot (commands, markers) over every project module and its chain, general to specific, each once —
    a «layers» slot of a mixed project (a web client next to a service); walk and `add` — `project_chains`."""
    allm, names = project_chains(project, add)
    out = []
    for m in names:
        v = allm[m].get("slots", {}).get(slot) or []
        out += [x for x in (v if isinstance(v, list) else [v]) if x not in out]
    return out


def project_slot_entries(project, slot, add=(), strict=False):
    """[(file, module name, module folder)] of a file slot (one file or a list) over the project modules and their chains,
    general to specific, each file once; walk, `add`, `strict` — `project_chains`. The folder — where the module's
    relative paths start (a stop's `check`)."""
    allm, names = project_chains(project, add, strict)
    out, seen = [], set()
    for m in names:
        v = allm[m].get("slots", {}).get(slot)
        for x in (v if isinstance(v, list) else [v] if v else []):
            f = Path(allm[m]["_dir"]) / x
            if f not in seen:
                seen.add(f)
                out.append((f, m, Path(allm[m]["_dir"])))
    return out


def project_slot_files(project, slot, add=(), strict=False):
    """Files of a file slot over the project modules and their chains (`project_slot_entries`), each once; existence is
    the caller's: a missing file may be an error (`route`) or a skip (`backlog.*`)."""
    return [f for f, _, _ in project_slot_entries(project, slot, add, strict)]
