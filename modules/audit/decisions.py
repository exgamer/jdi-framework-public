#!/usr/bin/env python3
"""The project's architecture decisions for a system audit (`modules/audit/system-audit.md#decisions`): a read-only copy
into the run and the decision records parsed; a library of `audit.py pin`.

  decisions.py extract <path> …   — the records of these folders or files as JSON {decisions, unparsed} (for debugging)

A record — one document file (DOC_EXT). Parsed forms: Nygard (`# 1. Title`, `Date: …`, `## Status`, `## Decision`) and
MADR (front matter or bullets `status:`, `date:`; `## Decision Outcome`), English or Russian headings (`## Статус`,
`## Решение`, `Дата:`). A decision — {id, title, status, status_text, date, decision, file, line}: `id` — the file name's
number (`ADR-0001`), else the title's; `status` — accepted, proposed, superseded, deprecated, rejected or unknown;
`decision` — the first paragraph of the decision section, up to DECISION_WORDS words; `line` — its line. A record with
no decision section — `unparsed` {file, why}: the coordinator reads it (the audit's fallback, not a gap).
Stack candidates (`stack_candidates`): an accepted decision naming a language module (a stack module that requires a
direction of LANG_DIRECTIONS) and a component of that direction whose stack chain has another language — a hint for
`decision-violated`, checked by the coordinator, never a finding by itself (a false one — dropped). A template file and
a date prefix of a file name are not records or ids; an id two sources share — prefixed by the source label.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
DOC_EXT = (".md", ".markdown", ".mdx", ".txt", ".adoc", ".rst")
MAX_FILES, MAX_BYTES = 500, 1 << 20  # a copied folder: files and the size of one file
DECISION_WORDS = 60
SECRET_NAME = re.compile(r"(?i)(?:^|/)(?:\.env(?:\.[\w.-]+)?|[\w-]+\.env|[\w.-]+\.(?:pem|key|p12|pfx)|id_rsa\w*|"
                         r"id_ed25519\w*|\.netrc|\.pgpass|\.git-credentials|auth\.json|credentials[\w.-]*\.json)$")
GIT = ["git", "--no-pager", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null"]
STATUS_WORDS = (("superseded", ("superseded", "replaced", "заменен", "заменён", "замещен", "замещён")),
                ("deprecated", ("deprecat", "obsolete", "устар")),
                ("rejected", ("reject", "declin", "отклон", "отмен")),
                ("proposed", ("propos", "draft", "предлож", "черновик", "на рассмотрении")),
                ("accepted", ("accept", "approv", "adopt", "decided", "принят", "утвержд", "действ")))
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
STATUS_HEAD = re.compile(r"(?i)^(?:\d+[.)]?\s*)?(?:status|статус)\s*:?$")
DECISION_HEAD = re.compile(r"(?i)^(?:\d+[.)]?\s*)?(?:decision(?: outcome)?|the decision|решение|принятое решение)\s*:?$")
FIELD = re.compile(r"(?i)^\s*(?:[-*]\s+)?\**(status|date|статус|дата)\**\s*:\s*\**\s*(.+?)\s*$")
NUM = re.compile(r"(?i)^(?!\d{4}-\d\d)(?:adr[-_ ]?)?0*(\d{1,5})(?=\D|$)")  # a date prefix (2023-05-01-…) — not a number
SKIP_DIRS = ("node_modules", "vendor")  # pruned with hidden folders
TEMPLATE = re.compile(r"(?i)template|шаблон")  # `template.md`, `adr-template.md` — not a decision


def doc_walk(path: Path) -> tuple[list[Path], bool]:
    """(document files, all listed) of a folder or the file itself: regular files of DOC_EXT up to MAX_BYTES, no secret
    file names; inside a folder no symlink is followed (a file or a folder), hidden folders and SKIP_DIRS pruned during
    the walk; sorted, up to MAX_FILES — over it the second value is False. The listed path itself is resolved by the
    caller."""
    def ok(p: Path) -> bool:
        return (p.suffix.lower() in DOC_EXT and not SECRET_NAME.search(p.name) and not p.is_symlink() and p.is_file()
                and p.stat().st_size <= MAX_BYTES)
    if path.is_file():
        return ([path] if ok(path) else []), True
    out = []
    for root, dirs, names in os.walk(path, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS
                         and not os.path.islink(os.path.join(root, d)))
        for n in sorted(names):
            p = Path(root) / n
            if ok(p):
                out.append(p)
                if len(out) >= MAX_FILES:
                    return sorted(out), False
    return sorted(out), True


def doc_files(path: Path) -> list[Path]:
    """The document files of `doc_walk`."""
    return doc_walk(path)[0]


def git_state(path: Path) -> dict:
    """The commit of a folder in a git work tree and whether it has changes there; none — {}."""
    base = path if path.is_dir() else path.parent
    head = subprocess.run([*GIT, "-C", str(base), "rev-parse", "HEAD"], capture_output=True, text=True)
    if head.returncode:
        return {}
    dirty = subprocess.run([*GIT, "-C", str(base), "status", "--porcelain", "--", "."], capture_output=True, text=True)
    return {"commit": head.stdout.strip(), "dirty": bool(dirty.stdout.strip())}


def snapshot(src: Path, dest: Path) -> int:
    """A read-only copy of the document files of `src` into `dest` (the run's `decisions/<label>/`): the agents read the
    copy inside the workspace, the source outside it stays unread. Returns (files copied, all listed — `doc_walk`)."""
    files, whole = doc_walk(src)
    root = src if src.is_dir() else src.parent
    for p in files:
        out = dest / p.relative_to(root)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, out)
        out.chmod(0o444)
    for d in sorted((x for x in dest.rglob("*") if x.is_dir()), key=lambda x: -len(x.parts)) + [dest]:
        if d.is_dir():
            d.chmod(0o555)
    return len(files), whole


def unlock(folder: Path) -> None:
    """Write access back to the copy's folders (`snapshot` leaves them 0o555) — before it is removed."""
    for root, dirs, _ in os.walk(folder):
        os.chmod(root, 0o755)
        for d in dirs:
            p = os.path.join(root, d)
            if not os.path.islink(p):
                os.chmod(p, 0o755)


def fingerprint(files: list[tuple]) -> str:
    """A hash of the shown paths and contents — a changed list of decisions runs Phase 3a again."""
    h = hashlib.sha256()
    for p, shown, *_ in sorted(files, key=lambda x: x[1]):
        h.update(shown.encode() + b"\0")
        try:
            h.update(p.read_bytes())
        except OSError:
            pass
        h.update(b"\0")
    return h.hexdigest()[:16]


def status_of(text: str) -> str:
    """By the first status word: «Accepted (supersedes ADR-0002)» — accepted; «Superseded by ADR-4» — superseded."""
    low = re.sub(r"^[^\wа-яё]+", "", text.lower())
    return next((k for k, words in STATUS_WORDS if low.startswith(words)), "unknown")


def words(text: str, n: int = DECISION_WORDS) -> str:
    w = text.split()
    return " ".join(w[:n]) + (" …" if len(w) > n else "")


def parse(text: str) -> dict:
    """One record: {title, status_text, date, decision, line} — the fields found ('' when not)."""
    lines = text.splitlines()
    out = {"title": "", "status_text": "", "date": "", "decision": "", "line": 0}
    start = 0
    if lines[:1] == ["---"]:  # MADR front matter
        end = next((i for i, x in enumerate(lines[1:], 1) if x.strip() == "---"), 0)
        for x in lines[1:end]:
            m = FIELD.match(x)
            if m:
                out["status_text" if m.group(1).lower() in ("status", "статус") else "date"] = m.group(2).strip("'\"")
        start = end + 1 if end else 0
    section, para, para_line = "", [], 0
    for i, raw in enumerate(lines[start:], start + 1):
        m = HEADING.match(raw)
        if m:
            if section == "decision" and para:
                break
            name = m.group(2).strip()
            if len(m.group(1)) == 1 and not out["title"]:
                out["title"] = name
                section = ""
            elif STATUS_HEAD.match(name):
                section = "status"
            elif DECISION_HEAD.match(name):
                section, para = "decision", []
            else:
                section = ""
            continue
        f = FIELD.match(raw)
        if f and section != "decision":
            key = "status_text" if f.group(1).lower() in ("status", "статус") else "date"
            out[key] = out[key] or f.group(2).strip("'\"")
            continue
        if section == "status" and raw.strip() and not out["status_text"]:
            out["status_text"] = raw.strip().lstrip("-* ").strip()
        elif section == "decision":
            if raw.strip():
                para_line = para_line if para else i
                para.append(raw.strip().lstrip("-* ").strip())
            elif para:
                break
    if para:
        out["decision"], out["line"] = words(" ".join(para)), para_line
    return out


def record_id(path: Path, title: str) -> str:
    m = NUM.match(path.stem) or NUM.match(title)
    return f"ADR-{int(m.group(1)):04d}" if m else path.stem


def extract(files: list[tuple]) -> tuple[list[dict], list[dict]]:
    """(decisions, unparsed) of (path, shown path[, source label]) — the shown path is what the agents read
    (workspace-relative); a template file — skipped; an id two sources share — prefixed by the label (`api:ADR-0001`),
    a repeat within one source — by the file name: every id is unique in the run."""
    found, unparsed = [], []
    for p, shown, *rest in files:
        if TEMPLATE.search(p.name):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            unparsed.append({"file": shown, "why": f"not read: {type(e).__name__}"})
            continue
        r = parse(text)
        if not r["decision"]:
            if r["title"] or text.strip():
                unparsed.append({"file": shown, "why": "no decision section (Decision, Decision Outcome, Решение)"})
            continue
        title = re.sub(r"^(?:ADR[-_ ]?\d+|\d+)[.:)\s-]*", "", r["title"], flags=re.I).strip() or r["title"]
        found.append({"id": record_id(p, r["title"]), "title": title, "status": status_of(r["status_text"]),
                      "status_text": r["status_text"], "date": r["date"], "decision": r["decision"], "file": shown,
                      "line": r["line"], "source": rest[0] if rest else ""})
    count: dict = {}
    for d in found:
        count[d["id"]] = count.get(d["id"], 0) + 1
    for d in found:
        if count[d["id"]] > 1:
            d["id"] = f"{d['source']}:{d['id']}" if d["source"] else d["id"]
    count = {}
    for d in found:
        count[d["id"]] = count.get(d["id"], 0) + 1
    for d in found:
        if count[d["id"]] > 1:
            d["id"] = f"{d['id']}:{Path(d['file']).stem}"
        d.pop("source")
    return found, unparsed


def modules() -> dict:
    """{folder: manifest} of the framework modules, through the one manifest reader."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    import importlib.util  # noqa: PLC0415 — by path: the audit folder has its own `manifest.py`
    spec = importlib.util.spec_from_file_location("jdi_modules_manifest", DF / "tools" / "modules" / "manifest.py")
    lib = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lib)
    return {m["_dir"].name: m for m in lib.manifests(tolerant=True, root=DF).values() if "_read_error" not in m}


LANG_DIRECTIONS = ("backend",)  # the directions whose stack modules are languages (go, python, php); a frontend
# stack module is a framework (vue), not a language a decision names


def languages(mods: dict) -> dict:
    """{language module: its direction} — a stack module that requires a direction of LANG_DIRECTIONS."""
    out = {}
    for name, m in mods.items():
        if m.get("kind") == "stack":
            d = next((r for r in m.get("requires") or [] if r in LANG_DIRECTIONS
                      and mods.get(r, {}).get("kind") == "direction"), None)
            if d:
                out[name] = d
    return out


def chain(names: list[str], mods: dict) -> set:
    """The stack modules and everything they require."""
    seen, todo = set(), list(names)
    while todo:
        n = todo.pop()
        if n in seen or n not in mods:
            continue
        seen.add(n)
        todo += mods[n].get("requires") or []
    return seen


def named(text: str, lang: str) -> bool:
    """A decision names a language: the module name as a word; a short name (Go) — only capitalized and not the first
    word of a sentence («Go with option 2» is a verb). Candidates stay hints: a false one the coordinator drops."""
    if len(lang) <= 2:
        return re.search(rf"(?<![\w-])(?<!^)(?<![.!?:]\s){re.escape(lang.capitalize())}(?![\w-])", text.strip()) is not None
    return re.search(rf"(?i)(?<![\w-]){re.escape(lang)}(?![\w-])", text) is not None


def stack_candidates(decisions: list[dict], comps: dict) -> list[dict]:
    """Candidates of `decision-violated` by the stack: `comps` — {id: {stack: «a, b»}}; an accepted or unknown-status
    decision naming a language of a direction, a component whose chain has a language of that direction and none of the
    named ones."""
    mods = modules()
    langs = languages(mods)
    out = []
    for d in decisions:
        if d["status"] not in ("accepted", "unknown"):
            continue
        said = {lg for lg in langs if named(f"{d['title']} {d['decision']}", lg)}
        for cid, c in sorted(comps.items()):
            have = {lg for lg in chain([s.strip() for s in str(c.get("stack", "")).split(",")], mods) if lg in langs}
            for direction in sorted({langs[lg] for lg in said}):
                want = {lg for lg in said if langs[lg] == direction}
                mine = {lg for lg in have if langs[lg] == direction}
                if mine and not mine & want:
                    out.append({"decision": d["id"], "file": d["file"], "line": d["line"], "component": cid,
                                "decided": sorted(want), "found": sorted(mine)})
    return out


def main() -> int:
    if len(sys.argv) < 3 or sys.argv[1] != "extract":
        print(__doc__, file=sys.stderr)
        return 2
    files = [(p, str(p)) for x in sys.argv[2:] for p in doc_files(Path(x))]
    found, unparsed = extract(files)
    print(json.dumps({"decisions": found, "unparsed": unparsed}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
