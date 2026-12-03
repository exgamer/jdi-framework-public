#!/usr/bin/env python3
"""Framework copy and roles in a project — called by `install.sh`; the clone this script runs from is the source.

  install.py sync <project> [--update] [--force]   — copy: `<project>/.jdi/framework/` and role copies in
                                                     the runtime role directories; shows what changes, then writes
  install.py sync <project> --link                 — symlinks to the clone (framework maintainer); `--maintainer` —
                                                     the same as `--link`
  install.py remove <project>                      — remove the copy and roles listed in VERSION, own symlinks

Role copies — only into the folders of slot `runtime.roles` of the project's runtimes (a runtime with its own wrappers
lists none: role copies it would also read only duplicate them in its context). Copied: `README.md`, `USAGE.md`, `GUIDE.md`, `INSTALL.md`, `TOOLS.md`, `core/`, `approaches/`, `regulations/`, `skills/`, `agents/`, `tools/` and the project modules —
`.jdi/modules.json` (no list — detect), their `requires` chains and the default runtime module if the list names none
(an own project module — list `source` not `{DF}/…`, a folder inside the project — stays where it is, its roles are
copied; one outside the project — refused: it would not travel with the project, connect it as a pack), modules of
packs (`JDI_PACKS`, `tools/install/packs.py`: list line `{"name", "pack"}`) — copied into `.jdi/framework/modules/<name>/`
like framework modules, the pack and its source — `VERSION` field `packs` and `.jdi/settings.json` field `packs` (for
`--update`; a connected pack is kept though none of its modules is chosen, `--drop-pack` disconnects it); a pack is not linked (`--link` with a pack module — refused) and module templates
`modules/_template/` (`tools/modules/new.py`); a `/jdi-audit` workspace (`system.yaml` in the folder) — also every framework module but
runtimes, hosts and organizations: the components' stacks are detected from the copy (`VERSION` field
`audit_workspace`; installed before `system.yaml` — `audit.py pin` asks for `--update`);
whole module folders (the `example` slot and `module.selfcheck` point into them). Not copied: `maintain/`, other
modules, git-ignored files, `__pycache__`. Roles — core `skills/*/`, `agents/*.md` (a role with `install-when:` — only when the modules ask, core/modules.md#core-on-demand; `--update` removes it otherwise) and module roles (slot `roles`);
role texts keep `{DF}` (= `.jdi/framework`). An agent copy in `.claude/agents/` (Claude Code) whose role runs on a card
with a hard step limit (`.jdi/models.json`, `models.py` `card_steps`: a server model's `task_limit.steps`) gets
`maxTurns: <steps>` in its frontmatter (the copy only; `--update` follows the config: a changed or removed limit —
rewritten).
Over an existing copy (`--update`, a repeated install) — the [SECURITY]/[ERROR] analyzer rules new or tightened since the previous copy and the debt command (`tools/lint/ruleset.py`); a comparison failure — a note, the install goes on.
`.jdi/framework/VERSION` (JSON): clone commit (no git — date), the published base's number (`version.json`, if any), clone path (`clone`: the guard stops edits there from the project), modules, sha1 of every installed file (project-relative).
A file whose hash differs from VERSION is a local edit: sync stops without `--force` and changes nothing.
Foreign paths (not in VERSION and not a symlink into the clone) are skipped with a message.
`.jdi/.gitignore` — local state only (resume mark, session step counter, metrics, model addresses, local settings, map, orchestrator and task temp files, logs,
intro mark, module-local files — `workdir.ignore_lines`), plus the task folders `/tasks/` while `.jdi/settings.json`
`task_artifacts` is `local` (the default); at `committed` only that line is taken out, other lines stay as they are; a
symlink in its place — not written;
the project `.gitignore` is never written. Not ignored copy in a git project — a two-line note; `committed` while the
project's git ignores the task folders — a note with the exact lines for the project `.gitignore`.
`--update` — old files of earlier versions (`tools/install/legacy.py`): a summary line; in a terminal the list and the
question, otherwise the `legacy.py clean … --yes` command for the user's «yes»; nothing removed without it.
A project linked to an audit's system context (`systems.py link-audit`) — its git hooks set again after a sync, removed
by `remove` (`tools/systems/context.py` `hooks`).
Exit code: 0; 1 — local edits without --force, foreign `.jdi/framework`, module missing or chain broken.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SRC / "tools" / "modules"))
from manifest import OFFER_KINDS, chain, incompatible, list_rows, manifests, pack_info, pack_sources, project_modules, role_names, role_needed  # noqa: E402
sys.path.insert(0, str(SRC / "tools" / "systems"))
import repo_url  # noqa: E402 — an address without credentials and their mask (tools/systems/repo_url.py)
import settings  # noqa: E402 — the owner of .jdi/settings.json (tools/data/registry.json)
from workdir import LOCAL, TASKS_REL, UNMANAGED_MARK, ignore_lines  # noqa: E402,F401 — .jdi/.gitignore lines, the task folder (path registry); LOCAL — read by proofs
sys.path.insert(0, str(SRC / "tools" / "lint"))
import ruleset  # noqa: E402 — [ERROR] analyzer rules new or tightened by the update

FW = ".jdi/framework"
CORE_DIRS = ("core", "approaches", "regulations", "skills", "agents", "tools")
CORE_FILES = ("README.md", "USAGE.md", "GUIDE.md", "INSTALL.md", "TOOLS.md")
AUDIT_MANIFEST = "system.yaml"  # the /jdi-audit workspace manifest (the audit direction's manifest reader, FILE)
AUDIT_SKIP = {"runtime", "host", "org"}  # kinds the project list picks itself, not copied whole into a workspace
TEMPLATES = "modules/_template/"  # module templates — `tools/modules/new.py` in the project
SKIP = {"__pycache__", ".git", ".DS_Store"}
SHOW = 15  # summary groups shown


def sha(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()


def git(*args, cwd=SRC):
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def source_files() -> list[str]:
    out = git("ls-files", "-co", "--exclude-standard")
    rels = out.split("\n") if out is not None else [p.relative_to(SRC).as_posix() for p in SRC.rglob("*")]
    return sorted(r for r in rels if r and not (set(Path(r).parts) & SKIP) and not r.endswith(".pyc")
                  and (SRC / r).is_file())


def source_version() -> str:
    head = git("rev-parse", "--short", "HEAD")
    if head is None:
        return datetime.date.today().isoformat()
    return head + ("+local" if git("status", "--porcelain", "--untracked-files=no") else "")


def list_packs(project: Path) -> dict[str, str]:
    """{module: pack} of the project list lines with a `pack` field (the list — `manifest.list_rows`)."""
    return {r["name"]: r["pack"] for r in list_rows(project) if isinstance(r, dict) and r.get("name") and r.get("pack")}


def selected(project: Path):
    allm = manifests()
    names, _ = project_modules(project, allm)
    mods = []
    want_pack = list_packs(project)
    try:
        for n in names:
            if n not in allm:
                if n in want_pack:
                    raise ValueError(f"module {n} of pack {want_pack[n]} — the pack is not connected: ./install.sh --pack "
                                     f"<folder or git URL> {project} (the source is then kept in .jdi/settings.json)")
                raise ValueError(f"module {n} (project list) is not in {SRC / 'modules'}")
            mods += [x for x in chain(n, allm) if x not in mods]
    except ValueError as e:
        raise SystemExit(f"install: {e}")
    outside = [f"{n} ({allm[n]['_source']})" for n in mods if "_source" in allm[n]
               and not Path(allm[n]["_dir"]).resolve().is_relative_to(project.resolve())]
    if outside:
        raise SystemExit("install: a module outside the project would not travel with it — move it into the project or "
                         "connect its folder as a pack (pack.json, ./install.sh --pack <folder>); nothing changed:\n  "
                         + "\n  ".join(outside))
    if (project / AUDIT_MANIFEST).is_file():  # a /jdi-audit workspace: stacks of its components, also those of connected packs
        mods += [n for n, m in allm.items() if m.get("kind") not in AUDIT_SKIP and n not in mods]
    bad = incompatible(allm, mods)
    if bad:  # nothing is installed: a chain without its module is worse than the previous install
        raise SystemExit("install: modules of another source do not fit this framework version — update the module pack "
                         "or take the framework version it was built for; nothing changed:\n  " + "\n  ".join(bad))
    if not any(allm[n].get("kind") == "runtime" for n in mods):
        mods += [n for n, m in allm.items() if m.get("kind") == "runtime" and m.get("default") and n not in mods]
    return allm, mods


def pack_files(folder: Path) -> list[str]:
    """Files of a pack module folder: git-tracked and new not ignored (a clone), else all; without caches."""
    out = git("ls-files", "-co", "--exclude-standard", "--", ".", cwd=folder)
    rels = out.split("\n") if out else [p.relative_to(folder).as_posix() for p in folder.rglob("*")]
    return sorted(r for r in rels if r and not (set(Path(r).parts) & SKIP) and not r.endswith(".pyc") and (folder / r).is_file())


def used_packs(allm, mods) -> dict:
    """{pack: {version, contract, source, modules}} of the fetched packs whose modules the project installs."""
    out, src = {}, pack_sources()
    for n in mods:
        m = allm[n]
        if "_pack_dir" in m:
            info = pack_info(m["_pack_dir"])
            p = out.setdefault(m["_pack"], {"version": info.get("version"), "contract": info.get("contract"),
                                           "source": repo_url.split(src.get(m["_pack"], {}).get("source") or "")[0] or None,
                                           "modules": []})
            p["modules"].append(n)
    return out


def save_packs(project: Path, packs: dict):
    """Field `packs` of `.jdi/settings.json` = {pack: source} of every pack connected for this run (`JDI_PACKS`: given
    and saved, minus `--drop-pack`) — a pack stays connected though none of its modules is chosen yet (other keys kept;
    none — field dropped)."""
    if settings.broken(project):
        print(f"skip    {settings.path(project)}: JSON does not parse — pack sources not saved (--update needs --pack)")
        return
    data = settings.read(project)
    want = {k: v["source"] for k, v in packs.items() if v.get("source")}
    shown = {k: repo_url.split(v) for k, v in want.items()}
    notes = [repo_url.credential_note(f"pack {k}", mask) for k, (_, mask) in shown.items() if mask]  # every run, written or not
    if data.get("packs", {}) == want or (not want and "packs" not in data):
        print("\n".join(notes)) if notes else None
        return
    if want:
        data["packs"] = want
    else:
        data.pop("packs", None)
    settings.write(project, data)
    print(f"wrote   .jdi/settings.json packs: {', '.join(f'{k} ← {v[0]}' for k, v in shown.items()) or 'none'}")
    print("\n".join(notes)) if notes else None


def role_dirs(allm, mods) -> set[str]:
    """Folders the project's runtimes read role copies from — slot `runtime.roles` (none — no copies: the runtime installs its own)."""
    dirs = set()
    for name in mods:
        if allm[name].get("kind") != "runtime":
            continue
        for value in allm[name].get("slots", {}).get("runtime.roles", []):
            if isinstance(value, str):
                directory = Path(value)
                if not directory.is_absolute() and ".." not in directory.parts and directory.name in ("skills", "agents"):
                    dirs.add(directory.as_posix())
    return dirs


def role_links(project: Path, allm):
    """Links to this source in role directories, including those of deselected runtimes."""
    for name in sorted(role_dirs(allm, allm)):
        directory = project / name
        if directory.is_dir() and directory.resolve().is_relative_to(project):
            yield from (p for p in sorted(directory.iterdir()) if into_src(p))


def role_sources(allm, mods):
    """Shared skill and agent sources selected by the project modules."""
    units, off = {}, set()
    for d in sorted((SRC / "skills").iterdir()):
        if (d / "SKILL.md").is_file():
            if role_needed(d / "SKILL.md", allm, mods):
                units[f"skills/{d.name}"] = d
            else:  # a core role on demand the project's modules do not ask for (core/modules.md#core-on-demand)
                off.add(d.name)
    for a in sorted((SRC / "agents").glob("*.md")):
        if a.stem not in off:
            units[f"agents/{a.name}"] = a
    for n in mods:
        for role, path, is_agent in role_names(allm[n].get("slots", {}).get("roles", [])):
            if role is not None:
                dst = f"agents/{role}.md" if is_agent else f"skills/{role}"
                units.setdefault(dst, (allm[n]["_dir"] / path).resolve())
    return units


def role_units(allm, mods):
    """Project-relative destinations for runtimes that read the shared source format."""
    units = role_sources(allm, mods)
    return {
        f"{directory}/{name}": source
        for directory in sorted(role_dirs(allm, mods))
        for key, source in units.items()
        for kind, name in [key.split("/", 1)]
        if Path(directory).name == kind
    }




def available(allm, mods) -> list:
    """Framework modules not in the copy that a task may ask for: [{name, kind, title}] (`slots.py`, «not connected»)."""
    have = set(mods)
    for n in mods:
        try:
            have |= set(chain(n, allm))
        except ValueError:
            pass
    return [{"name": n, "kind": m.get("kind"), "title": m.get("title", n)} for n, m in sorted(allm.items())
            if n not in have and m.get("kind") in OFFER_KINDS and "_source" not in m and "_pack_dir" not in m]


def copy_plan(allm, mods):
    """({project-relative file: source file}, {unit root: [files]})."""
    files = source_files()
    mdirs = tuple(allm[n]["_dir"].resolve().relative_to(SRC).as_posix() + "/" for n in mods
                  if "_source" not in allm[n] and "_pack_dir" not in allm[n])  # an own project module lives in the project
    want, units = {}, {FW: []}
    for rel in files:
        if rel.split("/", 1)[0] in CORE_DIRS or rel in CORE_FILES or rel.startswith(mdirs + (TEMPLATES,)):
            want[f"{FW}/{rel}"] = SRC / rel
            units[FW].append(f"{FW}/{rel}")
    for n in mods:  # a pack module — copied from the fetched pack like a framework module
        if "_pack_dir" in allm[n]:
            mdir = Path(allm[n]["_dir"])
            for rel in pack_files(mdir):
                want[f"{FW}/modules/{mdir.name}/{rel}"] = mdir / rel
                units[FW].append(f"{FW}/modules/{mdir.name}/{rel}")
    for root, src in role_units(allm, mods).items():
        units[root] = []
        if not src.is_relative_to(SRC):  # a role of an own project module
            for f in [src] if src.is_file() else sorted(x for x in src.rglob("*") if x.is_file() and not set(x.parts) & SKIP):
                dst = root + ("" if f == src else "/" + f.relative_to(src).as_posix())
                want[dst] = f
                units[root].append(dst)
            continue
        srel = src.relative_to(SRC).as_posix()
        for rel in files:
            if rel == srel or rel.startswith(srel + "/"):
                dst = root + rel[len(srel):]
                want[dst] = SRC / rel
                units[root].append(dst)
    return want, units


def agent_turns(project: Path, want: dict) -> dict[str, bytes]:
    """{`.claude/agents/<agent>.md`: content with `maxTurns`} — agents whose role's card sets `card_steps`."""
    agents = {k: v for k, v in want.items() if k.startswith(".claude/agents/") and k.endswith(".md")}
    if not agents:
        return {}
    sys.path.insert(0, str(SRC / "tools" / "models"))
    try:
        from models import agent_steps  # noqa: E402
        steps = agent_steps(project, {Path(k).stem for k in agents})
    except Exception:  # noqa: BLE001 — a broken config: `models.py check` reports it; agents are copied as is
        return {}
    out = {}
    for k, src in agents.items():
        n = steps.get(Path(k).stem)
        text = src.read_text(encoding="utf-8")
        head, sep, body = text.partition("\n---\n")
        if not n or not head.startswith("---\n") or not sep:
            continue
        lines = [ln for ln in head.split("\n") if not ln.startswith("maxTurns:")] + [f"maxTurns: {n}"]
        out[k] = ("\n".join(lines) + sep + body).encode("utf-8")
    return out


def into_src(p: Path) -> bool:
    if not p.is_symlink():
        return False
    t = os.path.realpath(p)
    return t == str(SRC) or t.startswith(str(SRC) + os.sep) or not os.path.exists(t) and os.readlink(p).startswith(str(SRC))


def load_version(project: Path) -> dict:
    p = project / FW / "VERSION"
    if p.is_symlink() or (project / FW).is_symlink() or not p.is_file():
        return {}
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
        return v if isinstance(v, dict) and isinstance(v.get("files"), dict) else {}
    except ValueError:
        return {}


def group(rel: str) -> str:
    parts = rel.split("/")
    n = (4 if parts[2] == "modules" else 3) if rel.startswith(FW + "/") else 3
    return "/".join(parts[:min(n, len(parts) - 1)])


def summary(title: str, kinds: dict) -> list[str]:
    groups = {}
    for kind, rels in kinds.items():
        for r in rels:
            groups.setdefault(group(r), {}).setdefault(kind, 0)
            groups[group(r)][kind] += 1
    lines = [f"{title}: " + ", ".join(f"{len(v)} {k}" for k, v in kinds.items())]
    for g in sorted(groups)[:SHOW]:
        lines.append(f"        {g}: " + ", ".join(f"{n} {k}" for k, n in groups[g].items()))
    if len(groups) > SHOW:
        lines.append(f"        … {len(groups) - SHOW} more folders")
    return lines


def prune(project: Path, rels):
    """Remove empty folders left after deletions (up to the project root, never above it)."""
    for d in sorted({(project / r).parent for r in rels}, key=lambda p: -len(p.parts)):
        while d != project and d.is_dir() and not any(d.iterdir()):
            d.rmdir()
            d = d.parent


def prune_tree(root: Path):
    """Drop `__pycache__` and empty folders under root (root too, if empty)."""
    if not root.is_dir() or root.is_symlink():
        return
    for c in list(root.rglob("__pycache__")):
        shutil.rmtree(c, ignore_errors=True)
    for d in sorted((p for p in root.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)) + [root]:
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()


def write_local_ignore(project: Path):
    """`.jdi/.gitignore`: local state, the task folders by `task_artifacts` and module-local files of the copy (clone
    `.gitignore` lines under modules/); missing lines appended; at `committed` only the task folder line is taken out."""
    choice = settings.choice(project, "task_artifacts")
    lines = ignore_lines(choice)
    drop = [ln for ln in ignore_lines("local") if ln not in lines]  # the task folder line, when artifacts are committed
    gi = SRC / ".gitignore"
    if gi.is_file():
        lines += [f"framework/{ln.strip()}" for ln in gi.read_text(encoding="utf-8").split("\n")
                  if ln.strip().startswith("modules/")]
    p = project / ".jdi" / ".gitignore"
    if p.is_symlink():
        print(f"skip    {p} — a symlink, not written (task_artifacts: {choice})")
        return
    have = p.read_text(encoding="utf-8").split("\n") if p.is_file() else []
    if have and have[0] == UNMANAGED_MARK:  # made by a run without the framework (own_dir): now the framework's file, no `*`
        p.unlink()
        have = []
    if any(ln in drop for ln in have):
        have = [ln for ln in have if ln not in drop]
        p.write_text("\n".join(have), encoding="utf-8")
    add = [ln for ln in lines if ln not in have]
    if add:
        p.parent.mkdir(parents=True, exist_ok=True)
        head = [] if any(have) else ["# JDI: local state — never committed (install.sh writes this file)"]
        with p.open("a", encoding="utf-8") as f:
            f.write("".join(x + "\n" for x in head + add))


def ignore_note(project: Path, roots):
    """In a git project: the copy or roles not ignored — say so once; task artifacts `committed` but ignored by the
    project's git — the exact lines (`.jdi/*`, never `!.jdi/`). The project .gitignore is not written."""
    if git("rev-parse", "--git-dir", cwd=project) is None:
        return
    if settings.choice(project, "task_artifacts") == "committed" and subprocess.run(
            ["git", "-C", str(project), "check-ignore", "-q", f"{TASKS_REL}/probe/plan.md"], capture_output=True).returncode == 0:
        print(f"git     task_artifacts: committed, but the project's git ignores {TASKS_REL}/ — task artifacts stay out of"
              " commits")
        print(f"        in the project .gitignore: '.jdi/' -> two lines '.jdi/*' and '!{TASKS_REL}/'")
    check = [FW] + sorted(roots) + [".claude/settings.local.json"]
    loose = [r for r in check if (project / r).exists()
             and subprocess.run(["git", "-C", str(project), "check-ignore", "-q", r]).returncode != 0]
    if not loose:
        return
    pats = []
    for r in loose:
        name = r.rsplit("/", 1)[-1]
        p = (r.rsplit("/", 1)[0] + ("/jdi*/" if "/skills/" in r else "/jdi-*.md")) if name.startswith("jdi") and r != FW \
            else r + ("/" if (project / r).is_dir() else "")
        if p not in pats:
            pats.append(p)
    print("git     .jdi/ and role copies can be committed (team gets the same version) or ignored — your choice;"
          " now not ignored")
    print("        to ignore: printf '%s\\n' " + " ".join(f"'{p}'" for p in pats) + " >> .gitignore")


def migrate_doc(project: Path):
    """Project rules of an older version (`.jdi/rules.md`) → «Project rules» of `AGENTS.md`, the old file removed
    (`tools/project/doc.py migrate`, `approaches/process/project-doc.md`): one place right after the update."""
    r = subprocess.run([sys.executable, str(SRC / "tools" / "project" / "doc.py"), "migrate", str(project)],
                       capture_output=True, text=True)
    for line in (r.stdout + r.stderr).splitlines():
        print(f"moved   {line}" if r.returncode == 0 else f"warning project doc: {line}")


def sync_copy(project: Path, update: bool, force: bool) -> int:
    allm, mods = selected(project)
    want, units = copy_plan(allm, mods)
    old = load_version(project)
    have = old.get("files", {})
    fw = project / FW
    if fw.is_symlink():
        if not into_src(fw):
            print(f"skip    {fw} — symlink to another place: {os.readlink(fw)}; remove it and rerun")
            return 1
    elif fw.exists() and not have and not force:
        print(f"stop    {fw} exists and is not a JDI copy (no VERSION) — move it away or rerun with --force")
        return 1
    skip = set()
    for root in units:
        if root == FW:
            continue
        p = project / root
        if p.is_symlink():
            if not into_src(p):
                skip.add(root)
                print(f"skip    {p} — symlink to another place: {os.readlink(p)}")
        elif p.exists() and not any(k == root or k.startswith(root + "/") for k in have):
            skip.add(root)
            print(f"skip    {p} — exists and is not a JDI role")
    want = {k: v for k, v in want.items() if not any(k == s or k.startswith(s + "/") for s in skip)}
    edited = sorted(r for r, h in have.items() if (project / r).is_file() and not (project / r).is_symlink()
                    and sha(project / r) != h)
    if edited and not force:
        for line in summary("stop    local edits in the JDI copy (not overwritten; rerun with --force to discard)",
                            {"edited": edited}):
            print(line)
        for r in edited[:5]:
            print(f"        {r}")
        return 1
    # analyzer rules of the copy before the update — compared with the new copy at the end
    try:  # a comparison failure never breaks the install
        rules_before = ruleset.snapshot(fw, old.get("modules", mods)) if have and fw.is_dir() and not fw.is_symlink() else None
    except Exception as e:  # noqa: BLE001
        rules_before = None
        print(f"note    analyzer rules of the previous copy not read ({type(e).__name__}) — not compared")
    content = agent_turns(project, want)  # agent copies with `maxTurns` from the model config
    hashes = {k: hashlib.sha1(content[k]).hexdigest() if k in content else sha(v) for k, v in want.items()}
    links = [project / FW] * fw.is_symlink() + [project / r for r in units if r != FW and r not in skip
                                                  and (project / r).is_symlink()]
    new = sorted(k for k in want if k not in have)
    changed = sorted(k for k in want if k in have and (not (project / k).is_file() or sha(project / k) != hashes[k]))
    removed = sorted(k for k in have if k not in want and (project / k).exists())
    # symlinks of a linked install — replaced by copies (transition)
    for p in links:
        p.unlink()
        print(f"moved   {p.relative_to(project)}: symlink to the clone → copy")
    # own role symlinks into the clone that are no longer roles (dangling, a removed role)
    for p in role_links(project, allm):
        p.unlink()
        print(f"removed {p} — symlink to the clone")
    for k in new + changed:
        dst = project / k
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_symlink():
            dst.unlink()
        if k in content:
            dst.write_bytes(content[k])
        else:
            shutil.copyfile(want[k], dst)
        shutil.copymode(want[k], dst)
    for k in removed:
        (project / k).unlink()
    prune(project, removed)
    packs = used_packs(allm, mods)
    try:  # the published base numbers its versions («версия N»): the number goes into the task statistics
        number = json.loads((SRC / "version.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        number = None
    version = {"source": source_version(), **({"version": number} if isinstance(number, int) else {}), "clone": str(SRC),
               "installed": datetime.date.today().isoformat(), "modules": mods,
               **({"audit_workspace": True} if (project / AUDIT_MANIFEST).is_file() else {}),  # `audit.py pin` checks it
               **({"packs": packs} if packs else {}), "available": available(allm, mods),
               "files": dict(sorted(hashes.items()))}
    fw.mkdir(parents=True, exist_ok=True)
    (fw / "VERSION").write_text(json.dumps(version, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_local_ignore(project)
    save_packs(project, {k: v for k, v in pack_sources().items() if isinstance(v, dict)})
    size = sum(want[k].stat().st_size for k in want if k.startswith(FW + "/"))
    roles = len([r for r in units if r != FW and r not in skip])
    if have and (new or changed or removed):
        for line in summary(f"update  {version['source']}", {"new": new, "changed": changed, "removed": removed}):
            print(line)
    elif have:
        print(f"ok      {FW} is up to date ({version['source']})")
    else:
        print(f"copied  {FW}: {sum(1 for k in want if k.startswith(FW + '/'))} files, {size // 1024} KB; "
              f"roles: {roles}; modules: {', '.join(mods)}; version {version['source']}"
              + "".join(f"; pack {k} v{v['version']}" for k, v in packs.items()))
    if rules_before is not None:
        try:
            for line in ruleset.report(rules_before, ruleset.snapshot(fw, mods), ruleset.debt_commands(allm, mods)):
                print(line)
        except Exception as e:  # noqa: BLE001 — a comparison failure never breaks the install
            print(f"note    analyzer rules not compared ({type(e).__name__})")
    ignore_note(project, [r for r in units if r != FW and r not in skip])
    for line in golangci_drift(project, mods):
        print(line)
    migrate_doc(project)
    if update:
        legacy_files(project)
    return 0


def legacy_files(project: Path):
    """Old files of earlier versions (`legacy.py`): the summary line; in a terminal — the list and the question, else the
    command for the user's «yes» (`core/principles.md#irreversible-delete`). A failure never breaks the update."""
    sys.path.insert(0, str(SRC / "tools" / "install"))
    import legacy  # noqa: PLC0415
    try:
        found = legacy.find(project)
    except legacy.GitError as e:
        print(f"note    old files of earlier versions not checked — {e}")
        return
    except OSError as e:
        print(f"note    old files of earlier versions not checked ({type(e).__name__})")
        return
    if not found[0]:
        return
    print(f"note    {legacy.describe(found)}")
    if legacy.interactive():
        legacy.clean(project, yes=False)
    else:
        print(f"        removed files are not restored — only on the user's «yes»: {legacy.command(project)}")


def golangci_drift(project: Path, mods: list[str]) -> list[str]:
    """A Go project's own `.golangci.yml` (IDE, CI) against the framework render (the gates render their own config on
    every run): after an update the file may lag — a line with the regenerate command; the file itself is the project's,
    not rewritten. Roots — the project, or its nested repositories (a multi-repo project) with `go.mod`."""
    allm = manifests()
    go = [n for n in mods if n in allm and "go" in chain(n, allm)]
    if not go:
        return []
    roots = [project] if (project / "go.mod").is_file() else [
        project / r for r in nested_go_roots(project)]
    # the SDK profile — lint.py picks it by the project's modules (the root's `.jdi/modules.json` covers nested roots)
    out = []
    for root in roots:
        cfg = root / ".golangci.yml"
        if not cfg.is_file():
            continue
        r = subprocess.run([sys.executable, str(SRC / "tools" / "lint" / "lint.py"), "go", str(root), "--render"],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout and r.stdout != cfg.read_text(encoding="utf-8"):
            rel = cfg.relative_to(project).as_posix()
            out.append(f"golangci {rel} differs from the framework render — regenerate (review the diff, own additions): "
                       f"python3 {FW}/tools/lint/lint.py go {root.relative_to(project).as_posix() or '.'} --render > {rel}")
    return out


def nested_go_roots(project: Path) -> list[str]:
    """Folders of nested git repositories with `go.mod` (the project folder is not a repository itself)."""
    if (project / ".git").exists():
        return []
    found = [g.parent for depth in ("*/.git", "*/*/.git") for g in project.glob(depth) if ".jdi" not in g.parts]
    return sorted(p.relative_to(project).as_posix() for p in found if (p / "go.mod").is_file())


def sync_link(project: Path, maintainer: bool, force: bool) -> int:
    if maintainer:
        print("note    --maintainer = --link")
    allm, mods = selected(project)  # before anything is removed: a refusal leaves the install as it was
    packed = [n for n in mods if "_pack_dir" in allm[n]]
    if packed:
        print(f"stop    pack modules are copied, not linked ({', '.join(packed)}) — install without --link")
        return 1
    old = load_version(project)
    if old:  # copy → link: drop own files first
        have = old["files"]
        edited = [r for r, h in have.items() if (project / r).is_file() and sha(project / r) != h]
        if edited and not force:
            print(f"stop    local edits in the JDI copy ({len(edited)} files, e.g. {edited[0]}) — rerun with --force")
            return 1
        for r in have:
            (project / r).unlink(missing_ok=True)
        (project / FW / "VERSION").unlink(missing_ok=True)
        prune(project, list(have))
        prune_tree(project / FW)
        if (project / FW).exists():
            print(f"stop    {project / FW}: files not installed by JDI remain — move them away and rerun")
            return 1
        print(f"moved   {FW}: copy → symlink to the clone")
    units = {FW: SRC, **role_units(allm, mods)}
    for p in role_links(project, allm):
        real = os.path.realpath(p)  # dangling, or a module / core role the modules no longer ask for
        if not p.exists() or (any(real.startswith(str(SRC / d) + os.sep) for d in ("modules", "skills", "agents"))
                              and units.get(p.relative_to(project).as_posix()) != Path(real)):
            p.unlink()
            print(f"removed {p} — no such role any more")
    for root, src in units.items():
        dst = project / root
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_symlink():
            if os.readlink(dst) == str(src):
                print(f"ok      {dst}")
                continue
            if not into_src(dst):
                print(f"skip    {dst} — symlink to another place: {os.readlink(dst)}")
                continue
            dst.unlink()
        elif dst.exists():
            print(f"skip    {dst} — exists and is not a symlink")
            continue
        dst.symlink_to(src)
        print(f"linked  {dst} -> {src}")
    write_local_ignore(project)
    migrate_doc(project)
    return 0


def remove(project: Path) -> int:
    old = load_version(project)
    files = list(old.get("files", {}))
    for r in files:
        (project / r).unlink(missing_ok=True)
    if old:
        (project / FW / "VERSION").unlink(missing_ok=True)
        prune(project, files)
        prune_tree(project / FW)
        print(f"removed JDI copy and roles: {len(files)} files")
        left = [p for p in (project / FW).rglob("*") if p.is_file()] if (project / FW).is_dir() else []
        if left:
            print(f"left    {project / FW}: {len(left)} files not installed by JDI, e.g. {left[0].relative_to(project)}")
    for p in [project / FW, *role_links(project, manifests())]:
        if into_src(p):
            p.unlink()
            print(f"removed {p}")
    return 0


def system_hooks(project: Path, on: bool = True) -> None:
    """The git hooks of a project linked to an audit's system context (`tools/systems/context.py` `hooks`)."""
    sys.path.insert(0, str(SRC / "tools" / "systems"))
    import context  # noqa: PLC0415
    if context.linked(project):
        print("\n".join(context.hooks(project, on)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("sync", "remove"))
    ap.add_argument("project")
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--link", action="store_true")
    ap.add_argument("--maintainer", action="store_true")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    if project == Path.home():
        print("the project folder cannot be the home folder")
        return 2
    if a.action == "remove":
        system_hooks(project, on=False)
        return remove(project)
    linked = (project / FW).is_symlink() and into_src(project / FW)
    code = sync_link(project, a.maintainer, a.force) if a.link or a.maintainer or (a.update and linked) \
        else sync_copy(project, a.update, a.force)
    if code == 0:
        system_hooks(project)
    return code


if __name__ == "__main__":
    sys.exit(main())
