#!/usr/bin/env python3
"""Project doc for AI — `AGENTS.md` (the agents.md standard; `approaches/process/project-doc.md`): draft, check, reading.

  doc.py draft <project root> [--print]   — no `AGENTS.md` — write it; one exists — append only its missing sections;
                                            missing bridge files (slot `agents.bridge`) — created (`--print` — stdout only)
  doc.py check <project root>             — findings, one line each (exit 1), clean — exit 0
  doc.py show <project root> [--role R | --sections a,b]  — only those sections of the doc (a role — by «Reading by role»)
  doc.py sections <project root>          — the sections of this project in order: common + slot `project.doc`
  doc.py migrate <project root>           — `install.sh --update`: an old `.jdi/rules.md` exists — the draft (rules moved,
                                            the file removed once every rule is in `AGENTS.md`); none — nothing

Sections — lines `` - `id` — Heading — what `` of the rule («Sections») and of each `project.doc` slot file of the
project's modules and their chains (general first); a direction's sections go after `pitfalls` (AFTER). A section of the
file is `## <Heading>` exactly (case aside); other headings — the team's own, not checked. Bridges — slot `agents.bridge`
of the project's modules: `<file>: <line>` — the file must hold the line (a runtime that does not read `AGENTS.md`).
Roles → sections — lines `` - `role` — ids `` of the rule («Reading by role»): one source for the brief and `show`.
The draft fills what the script knows for sure: the rules of an old `.jdi/rules.md` (moved as they are), the first README
paragraph, top-level directories of the repository, check commands of the stack slots (long ones counted), `Makefile`,
environment and compose files in the root; the rest — `<!-- fill: … -->` for a model.
Check (read-only): no file; ignored by git (not a repository — not checked, said so); over LIMIT lines or CHARS characters;
a framework section missing or empty; a `fill` marker left; a table or a code block in a framework section; a top-level
directory not named in `Project structure`; a root file of NAMED not named; a bridge file without its line; an old
`.jdi/rules.md` still present (a second place); in a framework section a line not `- ` and not «none»/«нет» (a nested list,
a paragraph, a wrapped line); `(overrides <file>#<anchor>)` — no such file or anchor
`<a id>` in {DF} (the project's `.jdi/framework`, else this script's root), or the rule is [SECURITY] (the anchor's line
has the level, or the file is a security catalog). A project rule without « — <why>» or a date at the end — a warning
(exit unchanged).
Output — up to SHOWN findings and a count.
"""
from __future__ import annotations
import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))
DOC = Path("AGENTS.md")
LIMIT = 150
CHARS = 20000
SHOWN = 12
AFTER = "pitfalls"  # a direction's sections go after this one
RULE = DF / "approaches" / "process" / "project-doc.md"
LINE = re.compile(r"^- `([\w-]+)` — (.+?) — (.+)$")
ROLE_LINE = re.compile(r"^- `([\w-]+)` — ([\w, +-]+)$")
HEADING = re.compile(r"^## (.+?)\s*$")
NAMED = (".env.example", ".env.dist", ".env.sample", ".env.template", "docker-compose*.yml", "docker-compose*.yaml",
         "compose*.yml", "compose*.yaml", "Makefile")
FILL = "<!-- fill"
CMD_MAX = 80  # a longer check command (a shell pipeline) — counted, not copied
OLD_RULES = "rules.md"  # `.jdi/rules.md` — project rules before the doc (and `.claude/dev-rules.md` before it, workdir.py)
NONE = ("none", "нет")  # a section with nothing to say («Format»)
RULE_DATE = re.compile(r"\([^()]*\d{4}-\d{2}-\d{2}[^()]*\)\s*$")  # `(2026-11-01)`, `(task, 2026-11-01)` at the end
OVERRIDES = re.compile(r"\(overrides\s+`?([^()\s`]+)`?\)")


def parse(path: Path) -> list[dict]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = LINE.match(line.strip())
        if m:
            out.append({"id": m.group(1), "heading": m.group(2).strip(), "what": m.group(3).strip()})
    return out


def module_sections(project: Path) -> list[dict]:
    """Sections of slot `project.doc` along the chains of the project's modules (general first)."""
    import manifest
    try:
        allm = manifest.manifests()
        names, _ = manifest.project_modules(project, allm)
        order = []
        for n in names:
            for c in manifest.chain(n, allm):
                if c not in order:
                    order.append(c)
    except Exception:  # noqa: BLE001 — no module list or a broken manifest: common sections only
        return []
    out = []
    for n in order:
        m = allm.get(n) or {}
        val = (m.get("slots") or {}).get("project.doc")
        for rel in ([val] if isinstance(val, str) else val or []):
            f = Path(m.get("_dir", DF / "modules" / n)) / rel.split("#")[0]
            out += parse(f) if f.is_file() else []
    return out


def sections(project: Path) -> list[dict]:
    """Common sections in the rule's order, a direction's after AFTER; an id repeated — the first one stays."""
    common, extra = parse(RULE), module_sections(project)
    seen = {s["id"] for s in common}
    extra = [s for s in extra if not (s["id"] in seen or seen.add(s["id"]))]
    for s in extra:
        s["direction"] = True
    i = next((k + 1 for k, s in enumerate(common) if s["id"] == AFTER), len(common))
    return common[:i] + extra + common[i:]


def roles() -> dict[str, list[str]]:
    """Role → section ids or markers (`all`, `+direction`) from «Reading by role» of the rule."""
    out, inside = {}, False
    for line in RULE.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = 'id="reading"' in line
            continue
        m = ROLE_LINE.match(line.strip()) if inside else None
        if m:
            out[m.group(1)] = [x.strip() for x in m.group(2).split(",") if x.strip()]
    return out


def role_ids(project: Path, role: str | None, wanted: str | None) -> list[str]:
    secs = sections(project)
    if wanted:
        return [x.strip() for x in wanted.split(",") if x.strip()]
    spec = roles().get(role or "", ["all"])
    if "all" in spec:
        return [s["id"] for s in secs]
    ids = [x for x in spec if not x.startswith("+")]
    if "+direction" in spec:
        ids += [s["id"] for s in secs if s.get("direction")]
    return [s["id"] for s in secs if s["id"] in ids]  # the doc's order


def language(project: Path) -> str:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
    import settings  # noqa: PLC0415 — `.jdi/settings.json`'s owner
    return settings.get(project, "language") or "en"


def is_git(project: Path) -> bool:
    return subprocess.run(["git", "-C", str(project), "rev-parse", "--is-inside-work-tree"], capture_output=True).returncode == 0


def areas(project: Path) -> list[str]:
    """Top-level directories of the repository: in git — those holding tracked or new not ignored files, otherwise —
    the folder's directories; hidden ones (`.jdi`, `.github`…) — not areas."""
    if is_git(project):
        r = subprocess.run(["git", "-C", str(project), "ls-files", "-co", "--exclude-standard", "-z"], capture_output=True, text=True)
        names = {f.split("/")[0] for f in r.stdout.split("\0") if "/" in f}
    else:
        names = {p.name for p in project.iterdir() if p.is_dir()} if project.is_dir() else set()
    return sorted(n for n in names if not n.startswith("."))


def named_files(project: Path) -> list[str]:
    root = [p.name for p in project.iterdir() if p.is_file()] if project.is_dir() else []
    return sorted({n for n in root for pat in NAMED if fnmatch.fnmatch(n, pat)})


def old_rules(project: Path) -> Path | None:
    from workdir import work_path
    p = work_path(project, OLD_RULES)
    return p if p.is_file() else None


def blocks(text: str, secs: list[dict]) -> dict[str, str]:
    """Section id → its text up to the next `## ` (the heading exactly, case aside); another heading — `?<heading>`."""
    names = {s["heading"].lower(): s["id"] for s in secs}
    out, cur = {}, None
    for line in text.splitlines():
        m = HEADING.match(line)
        if m:
            cur = names.get(m.group(1).strip().lower()) or f"?{m.group(1).strip()}"
            out[cur] = ""
        elif cur is not None:
            out[cur] += line + "\n"
    return out


def plain(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def filled(body: str) -> bool:
    return bool(plain(body).strip())


def named(word: str, text: str) -> bool:
    """`word` as a word of `text` (not a part of a longer name), comments excluded."""
    return bool(re.search(rf"(?<![\w.-]){re.escape(word)}(?![\w-])", plain(text), re.I))


def title(s: dict, project: Path | None = None) -> str:
    return s["heading"]


def bridges(project: Path) -> list[tuple[str, str]]:
    """(file, line) of slot `agents.bridge` along the project's module chains."""
    import manifest
    try:
        allm = manifest.manifests()
        names, _ = manifest.project_modules(project, allm)
        order = []
        for n in names:
            for c in manifest.chain(n, allm):
                if c not in order:
                    order.append(c)
    except Exception:  # noqa: BLE001 — no module list: no bridges
        return []
    out = []
    for n in order:
        for v in ((allm.get(n) or {}).get("slots") or {}).get("agents.bridge") or []:
            f, _, line = str(v).partition(": ")
            if f and line and (f, line) not in out:
                out.append((f.strip(), line.strip()))
    return out


def bridge_missing(project: Path) -> bool:
    """A runtime of the project needs a bridge (slot `agents.bridge`) and a bridge file lacks its line — the runtime does
    not load `AGENTS.md` (the start hook names it); no bridge declared — the runtimes read it natively."""
    return any(not (project / f).is_file() or line not in (project / f).read_text(encoding="utf-8", errors="replace")
               for f, line in bridges(project))


# ---------------------------------------------------------------- check


def check(project: Path) -> list[str]:
    doc = project / DOC
    old = old_rules(project)
    if not doc.is_file():
        return [f"{DOC}: missing — draft: python3 {{DF}}/tools/project/doc.py draft <project root>"
                + (f" (moves the rules of {old.relative_to(project)})" if old else "")]
    out = []
    r = subprocess.run(["git", "-C", str(project), "check-ignore", "-q", str(DOC)], capture_output=True)
    if is_git(project) and r.returncode == 0:
        out.append(f"{DOC}: ignored by git — the team does not get it; take it out of .gitignore")
    text = doc.read_text(encoding="utf-8", errors="replace")
    n = len(text.splitlines())
    if n > LIMIT or len(text) > CHARS:
        out.append(f"{DOC}: {n} lines, {len(text)} characters — limits {LIMIT} and {CHARS}: links instead of copies, structure — the map")
    secs = sections(project)
    bl = blocks(text, secs)
    for s in secs:
        if s["id"] not in bl:
            out.append(f"{DOC}: no section «## {title(s)}» ({s['what']})")
        elif not filled(bl[s["id"]]):
            out.append(f"{DOC}: section «{title(s, project)}» is empty (nothing — one line «none»/«нет»)")
    left = text.count(FILL)
    if left:
        out.append(f"{DOC}: {left} `<!-- fill` marker(s) left — replace them with the text")
    body = "\n".join(bl.values())  # the file without its title line
    own = "\n".join(v for k, v in bl.items() if not k.startswith("?"))  # the framework's sections only
    if re.search(r"^\s*\|.*\|\s*$", plain(own), re.M) or "```" in own:
        out.append(f"{DOC}: a table or a code block in a framework section — one fact per line, a command inline")
    area = next((s for s in secs if s["id"] == "structure"), None)
    for a in areas(project):
        if area and not named(a, bl.get("structure", "")):
            out.append(f"{DOC}: top-level directory `{a}` not named in «{title(area)}»")
    for f in named_files(project):
        if not named(f, body):
            out.append(f"{DOC}: `{f}` in the project root not named (run, environment)")
    for f, line in bridges(project):
        bf = project / f
        if not bf.is_file() or line not in bf.read_text(encoding="utf-8", errors="replace"):
            out.append(f"{f}: no line `{line}` — this runtime does not read {DOC} by itself (`doc.py draft` creates a missing file)")
    if old:
        out.append(f"{old.relative_to(project)}: a second place of project rules — move them into «{title(next(s for s in secs if s['id'] == 'rules'))}» of {DOC} and remove the file")
    return out + line_problems(project, text, secs)[0]


# ---------------------------------------------------------------- line format («Format», «Sections» → rules)


def framework_root(project: Path) -> Path:
    """{DF} of the project: its `.jdi/framework` copy; none (the framework itself, a link install) — this script's root."""
    fw = project / ".jdi" / "framework"
    return fw if (fw / "core").is_dir() else DF


def framework_lines(text: str, secs: list[dict]):
    """(line number, section id, line) of the framework's sections; comments, code blocks and tables excluded — the last
    two are a finding of their own."""
    names = {s["heading"].lower(): s["id"] for s in secs}
    cur, fence = None, False
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)  # line numbers kept
    for no, line in enumerate(text.splitlines(), 1):
        m = HEADING.match(line)
        if m and not fence:
            cur = names.get(m.group(1).strip().lower())
            continue
        if line.lstrip().startswith("```"):
            fence = not fence
            continue
        if cur and not fence and line.strip() and not line.lstrip().startswith("|"):
            yield no, cur, line


def security_files(fw: Path) -> set[str]:
    """Security tag catalogs (`approaches/process/security.md` and slot `security` of the modules), paths from {DF}: their
    rules are [SECURITY] level (`/jdi-config rule`)."""
    import manifest
    out = {"approaches/process/security.md"}
    try:
        for m in manifest.manifests().values():
            val = (m.get("slots") or {}).get("security")
            for rel in ([val] if isinstance(val, str) else val if isinstance(val, list) else []):
                out.add(f"modules/{Path(m['_dir']).name}/{str(rel).split('#')[0]}")
    except Exception:  # noqa: BLE001 — a broken manifest: the core catalog only
        pass
    return out


def override_problem(ref: str, fw: Path, catalogs: set[str]) -> str | None:
    """`<file>#<anchor>` of `(overrides …)`: the file and the anchor `<a id>` exist in {DF}; the rule there — not [SECURITY]."""
    sys.path.insert(0, str(DF / "tools" / "lang"))
    from terms import find  # noqa: PLC0415
    path, _, anchor = re.sub(r"^(?:\{DF\}/|\.jdi/framework/)", "", ref.strip("` ")).partition("#")
    f = fw / path
    if not path or not anchor:
        return f"«{ref}» — not <file>#<anchor>"
    if not f.is_file():
        return f"{path} — no such file in the framework"
    line = next((ln for ln in f.read_text(encoding="utf-8", errors="replace").splitlines() if f'<a id="{anchor}"></a>' in ln), None)
    if line is None:
        return f"{path} has no anchor #{anchor}"
    if find(line, "level.security") >= 0 or path in catalogs:
        return f"{path}#{anchor} is a [SECURITY] rule — a project rule does not override it (core/contract.md, «Rule override»)"
    return None


def line_problems(project: Path, text: str, secs: list[dict]) -> tuple[list[str], list[str]]:
    """(findings, warnings) of the line format: a framework section holds only `- ` lines (or «none»/«нет»); a project rule —
    `- <rule> — <why> (<date>)`, no why or no date — a warning; `(overrides <file>#<anchor>)` — exists in {DF}, not [SECURITY]."""
    out, warn, catalogs = [], [], None
    fw = framework_root(project)
    for no, sid, line in framework_lines(text, secs):
        at = f"{DOC}:{no}"
        if not line.startswith("- "):
            if line.strip().strip(".").lower() not in NONE:
                kind = "a nested list" if re.match(r"\s+(?:[-*+]|\d+[.)])\s", line) else "a paragraph or a wrapped line"
                out.append(f"{at}: {kind} in a framework section — one line `- <fact>`, one fact per line")
            continue
        if sid != "rules" or line[2:].strip().strip(".").lower() in NONE:
            continue
        if " — " not in line[2:]:
            warn.append(f"{at}: a project rule without « — <why>» — `- <rule> — <why> (<YYYY-MM-DD>)`")
        if not RULE_DATE.search(line):
            warn.append(f"{at}: a project rule without a date at the end — `(<YYYY-MM-DD>)`")
        for ref in OVERRIDES.findall(line):
            if catalogs is None:
                catalogs = security_files(fw)
            why = override_problem(ref, fw, catalogs)
            if why:
                out.append(f"{at}: overrides {why}")
    return out, warn


def warnings(project: Path) -> list[str]:
    doc = project / DOC
    if not doc.is_file():
        return []
    return line_problems(project, doc.read_text(encoding="utf-8", errors="replace"), sections(project))[1]


# ---------------------------------------------------------------- draft


def readme_intro(project: Path) -> str | None:
    for name in ("README.md", "README.MD", "Readme.md", "readme.md"):
        f = project / name
        if f.is_file():
            for para in re.split(r"\n\s*\n", f.read_text(encoding="utf-8", errors="replace")):
                p = para.strip()
                if p and not p.startswith(("#", "!", "[", "<", "```", "|", "-")):
                    return " ".join(p.split())[:400]
    return None


def check_commands(project: Path) -> list[str]:
    try:
        sys.path.insert(0, str(DF / "tools" / "selfcheck"))
        from selfcheck import stack_slots
        _, slots, _ = stack_slots(project)
        return [c for c in slots.get("verify.commands") or [] if isinstance(c, str)]
    except Exception:  # noqa: BLE001 — no stack: nothing to add
        return []


def unmovable(project: Path) -> list[str]:
    """Lines of an old `.jdi/rules.md` the move does not carry (not a heading, a blank line, a `- ` item or its wrapped
    continuation): a numbered list, `*` items, paragraphs — the file is kept for a person to move them."""
    old = old_rules(project)
    out, item = [], False
    for line in (old.read_text(encoding="utf-8", errors="replace").splitlines() if old else []):
        if not line.strip() or line.startswith("#"):
            item = False if not line.strip() else item
            continue
        if line.startswith("- "):
            item = True
        elif not (item and line.startswith("  ")):
            out.append(line)
    return out


def rule_lines(project: Path) -> list[str]:
    """List lines of an old `.jdi/rules.md`, as they are (`- …`; a wrapped line joined to its item)."""
    old = old_rules(project)
    out = []
    for line in (old.read_text(encoding="utf-8", errors="replace").splitlines() if old else []):
        if line.startswith("- "):
            out.append(line.rstrip())
        elif line.startswith("  ") and out and line.strip():
            out[-1] += " " + line.strip()
    return out


def draft(project: Path, have: set[str] | None = None) -> str:
    """The whole file, or with `have` (ids already in the file) — only the missing sections, to append."""
    ru = language(project) == "ru"
    fill = lambda what: f"<!-- fill: {what} -->"  # noqa: E731
    lines = [] if have is not None else [
        f"# {project.name}", "",
        "<!-- " + ("Инструкции для ИИ-агентов (стандарт agents.md): одна строка — один факт, ссылки вместо копий, до 150 строк; обновляется вместе с изменением, которое описывает."
                   if ru else "Instructions for AI agents (the agents.md standard): one line — one fact, links instead of copies, up to 150 lines; updated with the change it describes.") + " -->", ""]
    for s in sections(project):
        if have is not None and s["id"] in have:
            continue
        lines += [f"## {title(s)}", ""]
        if s["id"] == "overview":
            intro = readme_intro(project)
            lines += ([f"- {intro}"] if intro else []) + [fill(s["what"])]
        elif s["id"] == "rules":
            lines += rule_lines(project) or ["- " + ("нет" if ru else "none")]
        elif s["id"] == "structure":
            ar = areas(project)
            lines += [f"- `{a}` — {fill('what it is for')}" for a in ar] if ar else [fill(s["what"])]
        elif s["id"] == "build":
            cmds = check_commands(project)
            short = [c for c in cmds if len(c) <= CMD_MAX and "\n" not in c]
            if cmds:
                more = len(cmds) - len(short)
                lines.append(("- Проверки: " if ru else "- Checks: ") + ", ".join(f"`{c}`" for c in short)
                             + ((f"{', ' if short else ''}+{more} " + ("длинных" if ru else "long")) if more else ""))
            if (project / "Makefile").is_file():
                lines.append("- " + ("Цели — `Makefile`" if ru else "Targets — `Makefile`"))
            lines.append(fill(s["what"]))
        elif s["id"] == "env":
            files = [f for f in named_files(project) if f != "Makefile"]
            if files:
                lines.append(("- Файлы: " if ru else "- Files: ") + ", ".join(f"`{f}`" for f in files))
            lines.append(fill(s["what"]))
        else:
            lines.append(fill(s["what"]))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def show(project: Path, ids: list[str]) -> str:
    doc = project / DOC
    if not doc.is_file():
        return f"{DOC}: missing"
    secs = {s["id"]: s for s in sections(project)}
    bl = blocks(doc.read_text(encoding="utf-8", errors="replace"), list(secs.values()))
    out = [f"# {DOC} — sections: {', '.join(ids)}"]
    for i in ids:
        if i in bl:
            out += [f"## {title(secs[i]) if i in secs else i}", plain(bl[i]).strip(), ""]
    return "\n".join(out).rstrip() + "\n"


def write_draft(project: Path, quiet: bool = False) -> list[str]:
    """Write the draft or append the missing sections, create missing bridge files; an old `.jdi/rules.md` whose every
    rule is now in `AGENTS.md` — removed (one place). Messages; `quiet` — only what changed."""
    doc, out = project / DOC, []
    secs = sections(project)
    cur = doc.read_text(encoding="utf-8", errors="replace") if doc.is_file() else None
    have = {k for k in blocks(cur, secs) if not k.startswith("?")} if cur is not None else None
    text = draft(project, have)
    if text.strip():
        doc.write_text((cur.rstrip() + "\n\n" + text) if cur is not None else text, encoding="utf-8")
        out.append(f"{DOC} {'— sections appended' if cur is not None else 'written'}: {len(text.splitlines())} lines, "
                   f"`<!-- fill` markers — {text.count(FILL)} (a model replaces them)")
    elif not quiet:
        out.append(f"{DOC}: all sections present — nothing appended; check: doc.py check")
    for f, line in bridges(project):
        if not (project / f).exists():
            (project / f).write_text(line + "\n", encoding="utf-8")
            out.append(f"{f} written: `{line}` (this runtime does not read {DOC} by itself)")
    old = old_rules(project)
    if old:
        rules, rest = rule_lines(project), unmovable(project)
        now = doc.read_text(encoding="utf-8", errors="replace") if doc.is_file() else ""
        if rest:
            out.append(f"{old.relative_to(project)}: {len(rest)} line(s) not in the `- rule` form (e.g. «{rest[0][:60]}») — "
                       f"move them into «Project rules» of {DOC} by hand and remove the file; nothing removed")
        elif all(r in now for r in rules):
            old.unlink()
            out.append(f"{old.relative_to(project)}: {len(rules)} rule(s) moved to «Project rules» of {DOC} — file removed; commit both")
        else:
            out.append(f"{old.relative_to(project)}: {DOC} already has its own «Project rules» — move the remaining rules there by hand and remove the file")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Project doc for AI: draft, check, reading by section")
    ap.add_argument("cmd", choices=("draft", "check", "show", "sections", "migrate"))
    ap.add_argument("project")
    ap.add_argument("--print", action="store_true", help="draft to stdout, nothing written")
    ap.add_argument("--role", help="show: the sections of this role («Reading by role»)")
    ap.add_argument("--sections", help="show: these section ids, comma-separated")
    a = ap.parse_args()
    project = Path(a.project).expanduser().resolve()
    if a.cmd == "sections":
        for s in sections(project):
            print(f"{s['id']}: {s['heading']} — {s['what']}")
        return 0
    if a.cmd == "show":
        print(show(project, role_ids(project, a.role, a.sections)), end="")
        return 0
    if a.cmd == "migrate" and not old_rules(project):
        return 0  # nothing of an older version to move: no draft, no output (install.sh --update)
    if a.cmd == "check":
        found, warn = check(project), warnings(project)
        if not is_git(project) and (project / DOC).is_file():
            print("note: not a git repository — «ignored by git» not checked, directories — of the folder")
        for f in found[:SHOWN]:
            print(f)
        if len(found) > SHOWN:
            print(f"… {len(found) - SHOWN} more")
        for w in warn[:SHOWN]:
            print(f"warning: {w}")
        if len(warn) > SHOWN:
            print(f"warning: … {len(warn) - SHOWN} more")
        print(f"project doc: findings {len(found)}" + (f", warnings {len(warn)}" if warn else ""))
        return 1 if found else 0
    if a.print:
        doc = project / DOC
        have = {k for k in blocks(doc.read_text(encoding="utf-8", errors="replace"), sections(project)) if not k.startswith("?")} \
            if doc.is_file() else None
        print(draft(project, have), end="")
        return 0
    for line in write_draft(project, quiet=a.cmd == "migrate"):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
