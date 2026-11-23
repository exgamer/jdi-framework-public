#!/usr/bin/env python3
"""PHP part of the project map — `map.build` slot (schema — core `tools/map/README.md`); no container, no composer.

  map.py <project>   stdout — part JSON: units — `.php` files (class, interface, trait, enum; public methods;
                     extends and implements; purpose — the first line of the class docblock; imports — project class
                     files from `use`); fields — declared and constructor-promoted properties with the line; the
                     language has no layout or entries — framework and SDK modules give them

Skipped: `vendor/`, `node_modules/`, `storage/`, `bootstrap/cache/`, `tests/`, `*.blade.php` templates, directories
named `*.php`; an unreadable file — a unit with `parse_error` (the model reads the file itself), not a part failure.
Parsing — by regular expressions, like the affected selection (`affected.py`): one class per file, PSR-4.
"""
import json
import re
import sys
from pathlib import Path

NS = re.compile(r"^\s*namespace\s+([\w\\]+)\s*;", re.M)
DECL = re.compile(r"^\s*(?:#\[[^\n]*\]\s*)*(?:(?:final|abstract|readonly)\s+)*(class|interface|trait|enum)\s+(\w+)([^{]*)\{", re.M)
USE = re.compile(r"^\s*use\s+([\w\\]+)(?:\s+as\s+(\w+))?\s*;", re.M)
METHOD = re.compile(r"^\s*(?:(?:final|abstract|static)\s+)*(?:public\s+)?(?:(?:final|abstract|static)\s+)*function\s+(\w+)\s*\(",
                    re.M)
PRIVATE = re.compile(r"^\s*(?:(?:final|abstract|static)\s+)*(?:private|protected)\b")
ATTRS = re.compile(r"(?:\s*#\[[^\n]*\])+$")
# a declared or constructor-promoted property: `public string $email`, `private readonly ?int $id = null`
PROP = re.compile(r"\b(?:public|protected|private)\s+(?:readonly\s+)?(?:static\s+)?(?:\??[\w\\|]+\s+)?\$(\w+)")
INPUTS = [".php"]
# main module type first (schema — the `rank` field): service, interface, command, controller; DTO, enum, exceptions — last
RANK = [r"Service(Interface)?$", "kind:interface", r"(Command|Query|Workflow|Handler|Controller|Repository)$", "*",
        r"(Dto|DTO|Enum|Exception|Error|Request|Response|Mapper|Model|Resource)$"]
SKIP_DIRS = {"vendor", "node_modules", "storage", ".git", "tests", ".claude"}


def php_files(root: Path):
    for p in sorted(root.rglob("*.php")):
        parts = p.relative_to(root).parts
        if SKIP_DIRS & set(parts[:-1]) or any(d.startswith(".") for d in parts[:-1]) or parts[:2] == ("bootstrap", "cache") \
                or p.name.endswith(".blade.php"):  # a hidden folder — tooling or a worktree copy (`.wt/…`), not the project
            continue
        try:
            if p.is_file():
                yield p
        except OSError:
            continue


def short(name: str) -> str:
    return name.strip().lstrip("\\").rsplit("\\", 1)[-1]


def parse(root: Path) -> dict:
    """{file from root: {ns, text, fq, decl, uses}} or {error} — file not read; also used by the parts of framework
    modules above the language."""
    out = {}
    for p in php_files(root):
        rel = p.relative_to(root).as_posix()
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            out[rel] = {"error": f"not read: {e.strerror or e.__class__.__name__}"}
            continue
        ns = (NS.search(text) or [None, ""])[1]
        info = {"ns": ns, "text": text, "uses": {(m.group(2) or short(m.group(1))): m.group(1).lstrip("\\")
                                                 for m in USE.finditer(text[:text.find("{")] if "{" in text else text)}}
        d = DECL.search(text)
        if d:
            info["fq"] = f"{ns}\\{d.group(2)}".lstrip("\\")
            info["decl"] = d
        out[rel] = info
    return out


def doc_of(text: str, pos: int) -> str:
    """First docblock line right above the declaration (`#[...]` attributes in between are skipped)."""
    tail = ATTRS.sub("", text[:pos].rstrip())
    if not tail.endswith("*/") or "/**" not in tail:
        return ""
    for line in tail[tail.rfind("/**") + 3:-2].split("\n"):
        line = line.strip().lstrip("*").strip()
        if line and not line.startswith("@"):
            return line[:120]
    return ""


def main():
    root = Path(sys.argv[1]).resolve()
    files = parse(root)
    by_fq = {i["fq"]: f for f, i in files.items() if "fq" in i}
    units, fields = [], []
    for f, i in files.items():
        if "error" in i:
            units.append({"file": f, "types": [], "parse_error": i["error"]})
            continue
        unit = {"file": f, "types": [],
                "imports": sorted({by_fq[fq] for fq in i["uses"].values() if fq in by_fq and by_fq[fq] != f})}
        d = i.get("decl")
        if d:
            head = d.group(3)
            ext = re.search(r"\bextends\s+([\w\\,\s]+?)(?:\bimplements\b|$)", head)
            imp = re.search(r"\bimplements\s+([\w\\,\s]+)$", head.strip())
            parents = [short(x) for x in (ext.group(1).split(",") if ext else []) + (imp.group(1).split(",") if imp else [])
                       if x.strip()]
            body = i["text"][d.end():]
            methods = [m.group(1) for m in METHOD.finditer(body)
                       if not PRIVATE.match(m.group(0)) and not m.group(1).startswith("__")]
            t = {"name": d.group(2), "kind": d.group(1), "line": i["text"][:d.start(2)].count("\n") + 1, "methods": methods}
            if parents:
                t["implements"] = parents
            unit["types"].append(t)
            doc = doc_of(i["text"], d.start())
            if doc:
                unit["doc"] = doc
        units.append(unit)
        if d:
            fields += [{"file": f, "type": d.group(2), "name": m.group(1), "line": i["text"][:m.start(1)].count("\n") + 1}
                       for m in PROP.finditer(i["text"], d.end())]
    print(json.dumps({"units": units, "inputs": INPUTS, "rank": RANK, "fields": fields}, ensure_ascii=False))


if __name__ == "__main__":
    main()
