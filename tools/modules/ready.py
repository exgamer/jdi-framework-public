#!/usr/bin/env python3
"""Readiness of a framework part: what is left to fill in a module made by `tools/modules/new.py` (or by hand).

  ready.py <module folder>
Exit: 0 — ready; 1 — the list «item: what to do»; 2 — no module.json.

Mechanical, by the module kind (`core/modules.md`); `check.py` findings (fields, slots, files, chain) are not repeated —
run it first (`new.py` does). Items:
- any kind: `description` and slot files still the template (`modules/_template/<kind>/` with the name and title put
  in): a template line with a `<…>` placeholder kept verbatim or a file equal to the template; a slot value or `detect`
  equal to the template one; no field `tools` (machine requirements, `[]` — none); the module README stub line; an override with the stub; own roles (slot `roles`) — a
  skill↔agent pair (a coordinator skill with `trigger:` — no agent), the agent has `name:` of the role, reads `subagent.md` and follows `…/skills/<role>/SKILL.md`, no stub;
- direction: slots `checklist`, `review.tags`; a direction without code (no chain module declares `architecture`) — slot `chain` and
  a declared result form slot (name with `result`) filled; a step `<own role>:program` — `verify.commands`, `verify.py`
  and a non-empty `examples/`;
- stack: `review.tags` and `example` in the chain; `lint` or `lint.engine` in the chain or a README line
  «Lint: none — <reason>»;
- org — an `org.*` slot; host — a `host.*` slot and `detect`; runtime — `runtime.ops`; tool — a declared slot filled;
- a framework module (`modules/<name>/` of a repository with `maintain/`): `<name>/` in the GUIDE.md module tree; a direction
  or stack — a proof: `modules/<name>/` in `maintain/tools/check/all.py` or `lint-proof/<name>.py`; a direction — the `/jdi-intro` tour lists
  directions from manifests (`kind: direction`) or names its title. Docs and tour for a new command or tool —
  `maintain/workshop/structure.md#new-part`.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest import ROOT, chain, manifests, read_manifest, role_names  # noqa: E402

TEMPLATES = ROOT / "modules" / "_template"
README_STUB = "<what is in the module and for whom: slots, roles, checks>"
ROLE_MARK = "<what the role does: input → artifact in "  # a stub written by an older new.py ends with another path
ROLE_STUB = ROLE_MARK + "{TASKS}/<key>/>"
OVERRIDE_STUB = "<the replacement and the reason>"
PLACEHOLDER = re.compile(r"<(?!a id=|/|key>|project root>|project>|action>)[^<>\n]+>")
NO_LINT = re.compile(r"^Lint: none — \S", re.M)


def tokens(kind, name, title):
    """Template placeholder → value (`new.py` puts them in; ready.py rebuilds the template to compare)."""
    return {"direction": {"<area>": name}, "stack": {"<language or framework>": title, "<language>": title},
            "org": {"<Company>": title}, "host": {"<Name>": title}, "runtime": {"<Name>": title},
            "tool": {"<Name>": title}}.get(kind, {})


def fill(text, kind, name, title):
    for k, v in tokens(kind, name, title).items():
        text = text.replace(k, v)
    return text


def template(kind):
    """(template manifest, {relative file: text}) of a kind; no template — (None, {})."""
    d = TEMPLATES / kind
    if not (d / "module.json").is_file():
        return None, {}
    files = {p.relative_to(d).as_posix(): p.read_text(encoding="utf-8") for p in sorted(d.rglob("*"))
             if p.is_file() and p.name not in ("module.json", "README.md")}
    return read_manifest(d / "module.json", tolerant=False), files


def stub_lines(text):
    return {ln.strip() for ln in text.split("\n") if PLACEHOLDER.search(ln)}


def slot_of(m, rel):
    """Slots whose value points into the file, comma-joined; none — None."""
    out = []
    for slot, v in m.get("slots", {}).items():
        vals = v if isinstance(v, list) else list(v.values()) if isinstance(v, dict) else [v]
        if any(isinstance(x, str) and x.split("#")[0] == rel for x in vals):
            out.append(slot)
    return ", ".join(out) or None


def stubs(m, folder):
    """Items: description, slot files, slot values and detect still from the template; README stub; override stub."""
    kind, name = m.get("kind"), m.get("name")
    title = m.get("title") or name
    tm, tfiles = template(kind)
    out = []
    if tm:
        tm_slots = tm.get("slots", {})
        if fill(tm.get("description", ""), kind, name, title) == m.get("description"):
            out.append(("description", "template text — what the module gives, in one line"))
        if tm.get("detect") and m.get("detect") == tm["detect"]:
            out.append(("detect", "template sign — a file in the project root (optionally with a substring) or [] "
                                  "for connection by the project list"))
        for slot, v in m.get("slots", {}).items():
            if isinstance(v, list) and v and v == tm_slots.get(slot) and any(PLACEHOLDER.search(x) for x in v if isinstance(x, str)):
                out.append((slot, "template value — real commands or remove the slot"))
        for rel, text in tfiles.items():
            f = folder / rel
            if not f.is_file():
                continue
            have, want = f.read_text(encoding="utf-8"), fill(text, kind, name, title)
            left = {ln for ln in stub_lines(want)} & {ln.strip() for ln in have.split("\n")}
            slot = slot_of(m, rel) or rel
            if left:
                out.append((slot, f"{rel}: template lines left ({len(left)}) — fill by the area's practice"))
            elif have.strip() == want.strip():
                out.append((slot, f"{rel}: template text — fill or remove the file with its slot"))
    if "tools" not in m:
        out.append(("tools", "programs the module needs on the machine (core/modules.md, «Module»; [] — none)"))
    readme = folder / "README.md"
    if not readme.is_file() or README_STUB in readme.read_text(encoding="utf-8"):
        out.append(("README", "README.md: what is in the module and for whom"))
    for target, mine in m.get("overrides", {}).items():
        f = folder / mine.split("#")[0]
        if f.is_file() and OVERRIDE_STUB in f.read_text(encoding="utf-8"):
            out.append((f"override {target}", f"{mine}: the replacement and the reason"))
    return out


def coordinator(skill_md):
    """A skill the user starts by its command (frontmatter `trigger:`) — a coordinator like `/jdi`, not a chain step."""
    try:
        head = skill_md.read_text(encoding="utf-8").split("\n---", 1)[0]
    except OSError:
        return False
    return bool(re.search(r"^trigger:\s*/\S", head, re.M))


def roles(m, folder):
    """Own roles: pairs skill ↔ agent and the agent's mandatory lines."""
    out, skills, agents = [], set(), set()
    for role, path, is_agent in role_names(m.get("slots", {}).get("roles", [])):
        if role:
            (agents if is_agent else skills).add(role)
    for r in sorted(skills ^ agents):
        if r in skills and coordinator(folder / "skills" / r / "SKILL.md"):
            continue  # a command the user starts (`trigger:`), run in the main session — no agent of its own
        out.append((f"role {r}", "skill ↔ agent pair: " + ("no agent agents/" + r + ".md in slot roles" if r in skills
                                                          else "no skill skills/" + r + "/ in slot roles")))
    for r in sorted(skills | agents):
        sk, ag = folder / "skills" / r / "SKILL.md", folder / "agents" / f"{r}.md"
        texts = [p.read_text(encoding="utf-8") for p in (sk, ag) if p.is_file()]
        if any(ROLE_MARK in t for t in texts):
            out.append((f"role {r}", "stub — what the role does, its steps and artifact"))
        if r in agents and ag.is_file():
            t = ag.read_text(encoding="utf-8")
            if not re.search(rf"^name:\s*{re.escape(r)}\s*$", t, re.M):
                out.append((f"role {r}", f"agents/{r}.md: frontmatter name: {r}"))
            if "subagent.md" not in t:
                out.append((f"role {r}", f"agents/{r}.md: read approaches/process/subagent.md (language, questions, git)"))
            if r in skills and f"skills/{r}/SKILL.md`" not in t:
                out.append((f"role {r}", f"agents/{r}.md: follow `…/skills/{r}/SKILL.md`"))
    return out


def by_kind(m, folder, allm):
    kind, slots = m.get("kind"), m.get("slots", {})
    name = m.get("name")
    try:
        mychain = chain(name, {**allm, name: m})
    except ValueError:
        mychain = [name]
    inchain = {s for n in mychain for s in ({**allm, name: m}.get(n, {}).get("slots", {}))}
    out = []
    if kind == "direction":
        out += [(s, "no slot — mandatory for a direction") for s in ("checklist", "review.tags") if s not in slots]
        full = {**allm, name: m}
        if not any("architecture" in full.get(n, {}).get("declares", {}) for n in mychain):  # code directions
            if "chain" not in slots:
                out.append(("chain", "a direction without code needs its role chain (slot chain); a code one requires the shared code direction"))
            if not any("result" in s and s in slots for s in m.get("declares", {})):
                out.append(("result form", "declare a result form slot (`<name>.result`) and fill it"))
        own = {r for r, _, a in role_names(slots.get("roles", [])) if a}
        prog = [str(x).partition(":")[0] for x in slots.get("chain", []) if str(x).endswith(":program")]
        if any(r in own for r in prog):
            if "verify.commands" not in slots:
                out.append(("verify.commands", "a :program step needs the program check of the result"))
            if not (folder / "verify.py").is_file():
                out.append(("verify.py", "a :program step needs verify.py — form check of the result"))
            ex = folder / "examples"
            if not (ex.is_dir() and any(p.is_file() for p in ex.rglob("*"))):
                out.append(("examples", "a :program step needs a training example in examples/ (verify.py — green)"))
    elif kind == "stack":
        out += [(s, "no slot in the chain " + " → ".join(mychain)) for s in ("review.tags", "example") if s not in inchain]
        readme = folder / "README.md"
        if not ({"lint", "lint.engine"} & inchain) and not (readme.is_file() and NO_LINT.search(readme.read_text(encoding="utf-8"))):
            out.append(("lint", "slot lint.engine (analyzers) or a README line «Lint: none — <reason>»"))
    elif kind == "org" and not any(s.startswith("org.") for s in slots):
        out.append(("org.*", "no org.* slot"))
    elif kind == "host":
        if not any(s.startswith("host.") for s in slots):
            out.append(("host.*", "no host.* slot"))
        if not m.get("detect"):
            out.append(("detect", "hosting sign: .git/config with the domain"))
    elif kind == "tracker" and not any(s.startswith("tracker.") for s in slots):
        out.append(("tracker.*", "no tracker.* slot"))
    elif kind == "tool" and not any(s in slots for s in m.get("declares", {})):
        out.append(("declares", "a tool module gives at least one declared slot (`<name>.<what>`), filled"))
    elif kind == "runtime" and "runtime.ops" not in slots:
        out.append(("runtime.ops", "no slot — mandatory for a runtime"))
    return out


def framework(m, folder):
    """A module of this framework repository: README module tree, proof, tour."""
    name, out = m.get("name"), []
    if folder.resolve().parent != (ROOT / "modules").resolve() or not (ROOT / "maintain").is_dir():
        return out
    if not re.search(rf"(?<![\w-]){re.escape(name)}/", (ROOT / "GUIDE.md").read_text(encoding="utf-8")):
        out.append(("GUIDE.md", f"`{name}/` with a line in the module tree (section «How the rules are organized»)"))
    proofs = ROOT / "maintain" / "tools" / "check"
    if m.get("kind") in ("direction", "stack") and f"modules/{name}/" not in (proofs / "all.py").read_text(encoding="utf-8") \
            and not (proofs / "lint-proof" / f"{name}.py").is_file():
        out.append(("proof", f"a proof in maintain/tools/check/lint-proof/ registered for modules/{name}/ in all.py PROOFS"))
    intro = (ROOT / "skills" / "jdi-intro" / "SKILL.md").read_text(encoding="utf-8")
    if m.get("kind") == "direction" and "kind: direction" not in intro and (m.get("title") or name) not in intro:
        out.append(("/jdi-intro", "the tour names the direction"))
    return out


def report(folder):
    """[(item, what to do)] for a module folder; FileNotFoundError — no module.json."""
    folder = Path(folder)
    m = read_manifest(folder / "module.json", tolerant=False)
    allm = manifests()
    return stubs(m, folder) + by_kind(m, folder, allm) + roles(m, folder) + framework(m, folder)


def main():
    if len(sys.argv) != 2:
        print(__doc__.split("\n\n")[1])
        return 2
    try:
        items = report(sys.argv[1])
    except (OSError, ValueError) as e:
        print(f"no readable module.json in {sys.argv[1]}: {e}")
        return 2
    for item, what in items:
        print(f"- {item}: {what}")
    print(f"ready: {'yes' if not items else f'no — items left {len(items)}'}")
    return 1 if items else 0


if __name__ == "__main__":
    sys.exit(main())
