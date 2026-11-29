#!/usr/bin/env python3
"""What a change affects in a PHP project — slot `verify.affected` (tools/selfcheck/selfcheck.py).

  affected.py <project> [<subproject>]   stdin — changed files (paths from the project root), stdout — JSON {"full", "reason", "commands"}

Affected tests — tests referencing a changed class directly or through other classes (`use` and a short name in their
own namespace; closure over references). A service provider (`app/Providers/`, `*ServiceProvider.php`) is in the closure
as a class depending on every class it names: a class it binds reaches the provider, the provider reaches every class
it names (the interface the container resolves and its users); the provider's registration is not followed. A change
outside classes (`routes/`, `config/`, `database/`, `bootstrap/`, templates, `composer.*`, `phpunit.xml`, `.env*`) or
a class reached by config or bootstrap — full run: unknown input means everything. A class reached by a route — plus all
tests with HTTP calls (they call it through the route, not by name).
"""
import json
import os
import re
import sys
from pathlib import Path

NS = re.compile(r"^\s*namespace\s+([\w\\]+)\s*;", re.M)
CLASS = re.compile(r"^\s*(?:final\s+|abstract\s+|readonly\s+)*(?:class|interface|trait|enum)\s+(\w+)", re.M)
ABSTRACT = re.compile(r"\s*(?:\w+\s+)*?(?:interface|abstract\s)")  # a CLASS match of an interface or abstract class
USE = re.compile(r"^\s*use\s+([\w\\]+)(?:\s+as\s+(\w+))?\s*;", re.M)
WORD = re.compile(r"\b[A-Z]\w*\b")
HTTP = re.compile(r"->(?:get|post|put|patch|delete|json|getJson|postJson|putJson|patchJson|deleteJson|call)\(")  # a test calls a route
TEST_CMD = re.compile(r"phpunit|paratest|pest\b|composer (?:run(?:-script)? )?test")  # test command in verify.commands
SKIP_DIRS = {"vendor", "node_modules", "storage", ".git"}


def provider(rel: str) -> bool:
    """A service provider: its bindings tie an interface to its implementation — the container calls them, not a name."""
    return rel.startswith("app/Providers/") or rel.endswith("ServiceProvider.php")


def php_files(root: Path):
    for p in root.rglob("*.php"):
        if not SKIP_DIRS & set(p.relative_to(root).parts) and not p.name.endswith(".blade.php"):
            yield p


def main():
    project = Path(sys.argv[1]).resolve()
    sub = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "." else ""
    root = project / sub if sub else project
    files = [f.strip() for f in sys.stdin if f.strip()]

    def full(reason):
        print(json.dumps({"full": True, "reason": reason}, ensure_ascii=False))

    info = {}  # file from the subproject root → (FQCN | None, {FQCNs it references})
    by_class, resolved = {}, set()  # resolved — interfaces and abstract classes: what the container resolves
    for p in php_files(root):
        rel = str(p.relative_to(root))
        text = p.read_text(encoding="utf-8", errors="replace")
        ns = (NS.search(text) or [None, ""])[1]
        cls = CLASS.search(text)
        fq = f"{ns}\\{cls.group(1)}".lstrip("\\") if cls else None
        imported = {(m.group(2) or m.group(1).rsplit("\\", 1)[-1]): m.group(1) for m in USE.finditer(text)}
        refs = set(imported.values()) | {f"{ns}\\{w}".lstrip("\\") for w in set(WORD.findall(text)) - set(imported)}
        info[rel] = (fq, refs)
        if fq:
            by_class[fq] = rel
            if ABSTRACT.match(cls.group(0)):
                resolved.add(fq)
    users = {}
    for rel, (_, refs) in info.items():
        for r in refs:
            if r in by_class:
                users.setdefault(r, set()).add(rel)

    changed_classes, tests = set(), set()
    for f in files:
        if f.endswith(".md") or f.startswith("docs/"):
            continue
        rel = f.removeprefix(sub + "/") if sub else f
        if rel.startswith("tests/") and rel.endswith("Test.php"):
            tests.add(rel)
            continue
        if not rel.endswith(".php") or rel.endswith(".blade.php") or rel.startswith(("routes/", "config/", "database/", "bootstrap/")):
            return full(f"input outside classes changed: {f}")
        fq = info.get(rel, (None, None))[0]
        if not fq:
            if not (root / rel).exists():
                return full(f"file deleted: {f}")
            return full(f"file without a class: {f}")
        changed_classes.add(fq)

    seen, queue, via_routes = set(changed_classes), list(changed_classes), None
    while queue:
        fq = queue.pop()
        if provider(by_class.get(fq, "")):  # bindings: callers get what the provider binds through the container — the
            names = info[by_class[fq]][1] & by_class.keys()  # interfaces it names (its own edit — every class it names);
            for named in names if fq in changed_classes else names & resolved:  # its registration calls nothing
                if named not in seen:
                    seen.add(named)
                    queue.append(named)
            continue
        for rel in users.get(fq, ()):
            if rel.startswith(("config/", "bootstrap/")):
                return full(f"class reaches {rel} (config, bootstrap) — tests call it not by name")
            if rel.startswith("tests/"):
                if rel.endswith("Test.php"):
                    tests.add(rel)
                continue
            fq = info[rel][0]
            if not fq:
                if not (rel.startswith("routes/") or Path(rel).name == "routes.php"):
                    return full(f"class is referenced by file without a class {rel} — tests call it not by name")
                via_routes = rel  # route: tests call via HTTP — all tests with HTTP calls
                continue
            if fq not in seen:
                seen.add(fq)
                queue.append(fq)
    if via_routes:
        tests |= {rel for rel in info if rel.startswith("tests/") and rel.endswith("Test.php")
                  and HTTP.search((root / rel).read_text(encoding="utf-8", errors="replace"))}
    if not tests:
        print(json.dumps({"full": False, "reason": "no tests touch the change — new logic without tests?",
                          "commands": static_commands()}, ensure_ascii=False))
        return
    names = "|".join(sorted({Path(t).stem for t in tests}))
    print(json.dumps({"full": False, "reason": f"affected tests: {len(tests)} (classes in closure {len(seen)})",
                      "commands": static_commands() + [f"vendor/bin/phpunit --filter '({names})'"]}, ensure_ascii=False))


def static_commands() -> list[str]:
    """`verify.commands` except tests (static analysis, formatter): the narrow choice changes only the test set."""
    try:
        verify = json.loads(os.environ.get("DF_VERIFY_COMMANDS") or "[]")
    except ValueError:
        verify = []
    return [c for c in verify if not TEST_CMD.search(c)]


if __name__ == "__main__":
    main()
