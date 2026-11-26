#!/usr/bin/env python3
"""New framework part from a template, then its check and readiness list (`core/modules.md`).

  new.py direction|stack|org|host|runtime|tool <name> [--title T] [--description D] [--requires a,b] [--path <folder>]
         [--project <root>]
  new.py role <module name or folder> <role> [--project <root>]
  new.py override <file#anchor | module:file#anchor> --project <root> [--module <folder>] [--reason TEXT]

Module: files of `modules/_template/<kind>/` with the name and title put in (placeholders `<…>` left — what `ready.py`
lists), own README stub; direction — slot `area.result` renamed `<name>.result`, tool — `tool.main` → `<name>.main`. Folder — `modules/<name>/` of the
framework (maintainer; in a project copy — `<project>/.jdi/modules/<name>`), `--path` — an own module outside the
framework (the folder must not exist or be empty);
`--project` — a line `{"name", "source"}` in `<root>/.jdi/modules.json` (no list — first the modules found by detection);
`source` — from the project root (a folder outside the project — refused: a shared module goes into a pack).
Role: a skill ↔ agent pair `skills/<role>/SKILL.md` + `agents/<role>.md` (the agent reads `subagent.md` and follows the
skill), registered in slot `roles`; name `jdi-…`, not a core role.
Override: a rule marked «overridable by a module» (`core/modules.md`, «Rule override»), not [SECURITY] — into an own
module of the project: `--module`, else an own module of the list whose chain has the rule's module, else a new one
`.jdi/modules/<project>-rules` (kind stack on the most specific project stack with the rule's module; a core rule without a
stack — kind org, if the list has no organization module); the replacement — a section with the rule's anchor in its
`overrides.md` (`--reason`, else a stub). Not overridable — the reason and what to do instead; nothing is written.
After writing: `check.py` (findings of this module) and `ready.py` (what is left to fill).
Exit: 0 — written, check.py clean; 1 — check.py findings or an override refused; 2 — wrong arguments.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest import PROJECT_LIST, ROOT, chain, chain_spec, contract, load, manifests, project_modules  # noqa: E402
import ready  # noqa: E402
from check import rule_problem  # noqa: E402

KINDS = ("direction", "stack", "org", "host", "runtime", "tool")
NAME = re.compile(r"[a-z][a-z0-9-]{1,39}")
LIST = Path(PROJECT_LIST)  # the module list (tools/modules/manifest.py — its owner)


def fail(msg, code=2):
    print(msg)
    sys.exit(code)


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def source_of(folder, project):
    """`source` of a project list line: `{DF}/modules/<name>` or a path from the project root; a folder outside the project —
    refused: the installer does not take it (it would not travel with the project) — a pack does that (`--pack`)."""
    folder = folder.resolve()
    if folder.parent == (ROOT / "modules").resolve():
        return f"{{DF}}/modules/{folder.name}"
    try:
        return folder.relative_to(Path(project).resolve()).as_posix()
    except ValueError:
        fail(f"{folder}: outside the project — an own module lives inside it (no --path: .jdi/modules/<name>); modules "
             f"shared by projects — a pack (pack.json, install.sh --pack, core/modules.md «Module packs»)")


def connect(project, name, folder):
    """Line of the module in `<project>/.jdi/modules.json`; no list — first the modules found by detection."""
    lst = Path(project) / LIST
    if lst.is_file():
        doc = json.loads(lst.read_text(encoding="utf-8"))
    else:
        names, _ = project_modules(project, manifests())
        doc = {"modules": [{"name": n, "source": f"{{DF}}/modules/{n}"} for n in names]}
    row = {"name": name, "source": source_of(folder, project)}
    doc["modules"] = [r for r in doc.get("modules", []) if r.get("name") != name] + [row]
    lst.parent.mkdir(parents=True, exist_ok=True)
    dump(lst, doc)
    print(f"connected: {LIST} ← {json.dumps(row, ensure_ascii=False)}")


def target_folder(name, path, project=None):
    """Module folder: `--path`; none — `modules/<name>` of the framework repository or, in a project copy (no
    `maintain/`), `<project>/.jdi/modules/<name>`."""
    if not path and not (ROOT / "maintain").is_dir():
        if not project:
            fail("framework copy in a project: give --path <folder> or --project <root> (module in .jdi/modules/<name>)")
        path = str(Path(project) / ".jdi" / "modules" / name)
    folder = Path(path) if path else ROOT / "modules" / name
    if project and path:
        source_of(folder, project)  # outside the project — refused before anything is written
    if folder.exists() and any(folder.iterdir()):
        fail(f"{folder}: exists and is not empty — choose another --path or name")
    return folder


def readme(name, description):
    return f"# {name}\n\n{description}\n\n{ready.README_STUB}\n"


def new_module(kind, name, a):
    allm = manifests()
    if name in allm:
        fail(f"name {name} is taken by module {allm[name]['_dir']}")
    for r in a.requires:
        if r not in allm:
            fail(f"--requires {r}: no such framework module")
    folder = target_folder(name, a.path, a.project)
    tm, files = ready.template(kind)
    title = a.title or (name.replace("-", " ").capitalize() if kind in ("direction", "runtime", "tool") else None)
    m = json.loads(json.dumps(tm))
    m["name"] = name
    if title:
        m["title"] = title
    else:
        m.pop("title", None)
    m["description"] = a.description or ready.fill(tm["description"], kind, name, title or name)
    m["requires"] = a.requires
    prefix = {"direction": "area.", "tool": "tool."}.get(kind)
    if prefix:  # template slot area.result → <name>.result, tool.main → <name>.main
        m["declares"] = {k.replace(prefix, f"{name}.", 1): v for k, v in m.get("declares", {}).items()}
        m["slots"] = {k.replace(prefix, f"{name}.", 1): v for k, v in m["slots"].items()}
    folder.mkdir(parents=True, exist_ok=True)
    for rel, text in files.items():
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_text(ready.fill(text, kind, name, title or name), encoding="utf-8")
    ordered = {k: m[k] for k in ("name", "version", "contract", "kind", "title", "description", "requires") if k in m}
    dump(folder / "module.json", {**ordered, **{k: v for k, v in m.items() if k not in ordered}})
    (folder / "README.md").write_text(readme(name, m["description"]), encoding="utf-8")
    print(f"written: {folder} (kind {kind}, from modules/_template/{kind}/)")
    if a.project:
        connect(a.project, name, folder)
    return folder


def module_folder(module):
    p = Path(module)
    if (p / "module.json").is_file():
        return p
    if (ROOT / "modules" / module / "module.json").is_file():
        return ROOT / "modules" / module
    fail(f"{module}: no module.json (a framework module name or an own module folder)")


SKILL = """---
name: {role}
description: "JDI {title} ({module} module): {stub}"
trigger: /{role}
---

# /{role}

`{{DF}}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop.

## Step 1 — Rules

Checklist (slot `checklist`), tags (slot `review.tags`) — slot table from the brief; without a brief — `python3 {{DF}}/tools/modules/slots.py --project <project root>`. Also `{{DF}}/core/principles.md`: «Gaps and disputes», «Honest result». The project rules («Project rules» of `AGENTS.md`) take precedence (except what is not overridable — `core/contract.md`, «Rule override»).

## Step 2 — Result

{stub}

## Step 3 — Check

`python3 {{DF}}/tools/selfcheck/selfcheck.py <project root> --task <key> --full` (slot `verify.commands`) until green, then go through the checklist yourself.

## Step 4 — Summary

Per `{{DF}}/approaches/process/subagent.md`, «Summary to the orchestrator»: what was written (files), how it was checked, questions, what was not done.
"""

AGENT = """---
name: {role}
description: For /jdi ({module} module). {stub} Launched by the /jdi orchestrator.
tools: Read, Grep, Glob, Bash, Write, Edit
model: inherit
---
`{{DF}}` — `.jdi/framework` in the project root; if missing, the framework is not installed in the project: tell the user `install.sh <project>` and stop.

You are `{role}` as a `/jdi` subagent, a role of the `{module}` module.

1. Read `{{DF}}/approaches/process/subagent.md` — subagent rules (language, questions, git), mandatory.
2. Follow `{skill}`, Steps 1–4, for the task from the brief.
"""


def new_role(module, role, project):
    folder = module_folder(module)
    m = json.loads((folder / "module.json").read_text(encoding="utf-8"))
    if not re.fullmatch(r"jdi-[a-z0-9-]+", role):
        fail(f"role {role}: name jdi-<name> (lowercase, digits, hyphens)")
    core, _ = chain_spec()
    if role.removeprefix("jdi-") in core or (ROOT / "skills" / role).exists() or (ROOT / "agents" / f"{role}.md").exists():
        fail(f"role {role}: taken by a core role")
    for d in (folder / "skills" / role, folder / "agents" / f"{role}.md"):
        if d.exists():
            fail(f"{d}: exists")
    inside = folder.resolve().parent == (ROOT / "modules").resolve()
    root = f"{{DF}}/modules/{folder.name}" if inside else source_of(folder, project) if project else str(folder.resolve())
    skill = f"{root}/skills/{role}/SKILL.md"
    title = role.removeprefix("jdi-").replace("-", " ")
    (folder / "skills" / role).mkdir(parents=True)
    (folder / "skills" / role / "SKILL.md").write_text(
        SKILL.format(role=role, title=title, module=m["name"], stub=ready.ROLE_STUB), encoding="utf-8")
    (folder / "agents").mkdir(exist_ok=True)
    (folder / "agents" / f"{role}.md").write_text(
        AGENT.format(role=role, module=m["name"], stub=ready.ROLE_STUB, skill=skill), encoding="utf-8")
    roles = m.setdefault("slots", {}).setdefault("roles", [])
    if isinstance(roles, str):
        roles = m["slots"]["roles"] = [roles]
    roles += [x for x in (f"skills/{role}/", f"agents/{role}.md") if x not in roles]
    dump(folder / "module.json", m)
    print(f"written: {folder}/skills/{role}/SKILL.md, {folder}/agents/{role}.md; slot roles of {m['name']}"
          + ("" if m.get("kind") != "direction" or role in map(str, m["slots"].get("chain", []))
             else f"; a chain step — add `{role}` or `{role}:program` to slot chain"))
    return folder


def new_override(target, a):
    if not a.project:
        fail("override: --project <root> is needed (the override lives in an own module of the project)")
    allm = manifests()
    names, _ = project_modules(a.project, allm)
    owner = target.rpartition(":")[0]
    if owner and owner not in allm:
        fail(f"{target}: no module {owner}")
    folder, create = None, None
    if a.module:
        folder = Path(a.module)
        m = load(folder, str(folder))
        allm.setdefault(m["name"], m)
        name, mychain = m["name"], chain(m["name"], allm)
    else:
        own = [n for n in names if "_source" in allm.get(n, {})]
        fit = [n for n in own if not owner or owner in chain(n, allm)]
        if fit:
            name = fit[0]
            folder, mychain = allm[name]["_dir"], chain(name, allm)
        else:
            stacks = [n for n in names if allm.get(n, {}).get("kind") == "stack"]
            tops = [n for n in stacks if not any(n != o and n in chain(o, allm) for o in stacks)]
            base = [n for n in tops if not owner or owner in chain(n, allm)]
            name = re.sub(r"[^a-z0-9-]+", "-", Path(a.project).resolve().name.lower()).strip("-")[:30] + "-rules"
            if base:
                create = ("stack", [base[0]])
                mychain = chain(base[0], allm) + [name]
            elif not owner and not any(allm.get(n, {}).get("kind") == "org" for n in names):
                create, mychain = ("org", []), [name]
            else:
                fail(f"{target}: no project module to hold it — " + (f"module {owner} is in no project stack chain"
                     if owner else "connect a stack module or an own organization module, then repeat"), 1)
    why, _ = rule_problem(target, name, mychain, allm)
    if why:
        print(f"not overridable: {target} — {why}.")
        print("Instead: a project rule that adds or tightens (`/jdi-config rule`); a [SECURITY] rule and an unmarked "
              "rule change only in the framework — propose it (a rules-log.md row, review at the end of the task).")
        return 1
    if create:
        folder = Path(a.project) / ".jdi" / "modules" / name
        target_folder(name, str(folder))
        folder.mkdir(parents=True, exist_ok=True)
        kind, req = create
        dump(folder / "module.json", {"name": name, "version": "0.1.0", "contract": contract()[0],
                                      "kind": kind, "description": "Project overrides of rules marked overridable",
                                      "requires": req, "detect": [], "slots": {}, "overrides": {},
                                      "ab": {"code": [], "review": []}})
        (folder / "README.md").write_text(f"# {name}\n\nProject overrides of framework rules marked «overridable by "
                                          f"a module»: `overrides.md`, manifest field `overrides`.\n", encoding="utf-8")
        connect(a.project, name, folder)
    anchor = target.split("#", 1)[1]
    f = folder / "overrides.md"
    text = f.read_text(encoding="utf-8") if f.is_file() else "# Overrides\n"
    if f'<a id="{anchor}"></a>' in text:
        fail(f"{f}: anchor #{anchor} exists — edit it there")
    f.write_text(text.rstrip("\n") + f'\n\n<a id="{anchor}"></a>**`{target}`** — {a.reason or ready.OVERRIDE_STUB}\n',
                 encoding="utf-8")
    m = json.loads((folder / "module.json").read_text(encoding="utf-8"))
    m.setdefault("overrides", {})[target] = f"overrides.md#{anchor}"
    dump(folder / "module.json", m)
    print(f"written: {folder}/overrides.md#{anchor}, overrides of {name}")
    return folder


def checks(folder, project):
    """check.py on the module (its findings and the total line), then ready.py; exit code of check.py."""
    name = json.loads((Path(folder) / "module.json").read_text(encoding="utf-8"))["name"]
    inside = Path(folder).resolve().parent == (ROOT / "modules").resolve()
    args = [] if inside else (["--project", str(project)] if project else ["--module", str(folder)])
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "modules" / "check.py"), *args], capture_output=True, text=True)
    lines = (r.stdout + r.stderr).rstrip().split("\n")
    found = [ln for ln in lines[:-1] if not re.match(r"\s+[\w-]+: level ", ln)]  # level lines — info
    print(f"check.py ({name}): " + lines[-1] + "".join(f"\n{ln}" for ln in found[:20]))
    items = ready.report(folder)
    print("left to fill (ready.py):" if items else "ready.py: ready")
    for item, what in items:
        print(f"- {item}: {what}")
    return 1 if r.returncode else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=KINDS + ("role", "override"))
    ap.add_argument("args", nargs="+")
    ap.add_argument("--title")
    ap.add_argument("--description")
    ap.add_argument("--requires", default="")
    ap.add_argument("--path")
    ap.add_argument("--project")
    ap.add_argument("--module")
    ap.add_argument("--reason")
    a = ap.parse_args()
    a.requires = [r for r in a.requires.split(",") if r]
    if a.what in KINDS:
        if len(a.args) != 1 or not NAME.fullmatch(a.args[0]):
            fail(f"{a.what}: one name — lowercase letters, digits, hyphens (2–40)")
        folder = new_module(a.what, a.args[0], a)
    elif a.what == "role":
        if len(a.args) != 2:
            fail("role: <module name or folder> <role>")
        folder = new_role(a.args[0], a.args[1], a.project)
    else:
        if len(a.args) != 1 or "#" not in a.args[0]:
            fail("override: <file#anchor | module:file#anchor>")
        folder = new_override(a.args[0], a)
        if folder == 1:
            return 1
    return checks(folder, a.project)


if __name__ == "__main__":
    sys.exit(main())
