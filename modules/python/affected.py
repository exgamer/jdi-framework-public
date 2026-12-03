#!/usr/bin/env python3
"""What a change affects in a Python project — slot `verify.affected` (tools/selfcheck/selfcheck.py).

  affected.py <project>   stdin — changed files (paths from the project root), stdout — JSON {"full", "reason", "commands"}

Affected tests — test files (`test_*.py`, `*_test.py`) that import a changed module directly or through other modules
(imports read by `ast`, standard library only; a module name — the path from the project root or from `src/`; a
relative import is resolved; a module of a pytest root folder — also by its bare name, `from helpers import two` with
`tests/helpers.py`: `pytest_roots`, the same rule mypy of `lint/engine.py` uses). Full run — unknown input means everything: a change of `pyproject.toml`, a lock file,
`requirements*.txt`, `setup.*`, `conftest.py`, a pytest or tox config, `.python-version`, a non-Python file (except
`*.md` and `docs/`), a deleted or unparsed `.py` file; the integration run (`DF_SELFCHECK_MODE=integration`) — the
whole slot. The test command — the pytest command of `verify.commands` (env `DF_VERIFY_COMMANDS`) with the test files
appended; the other commands of the slot are kept.
"""
import ast
import fnmatch
import json
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
import workdir  # noqa: E402 — the task folders' owner

SKIP ={".venv", "venv", ".tox", ".nox", "node_modules", "build", "dist", "site-packages", "__pycache__", ".git", ".jdi"}
FULL = re.compile(r"(^|/)(pyproject\.toml|uv\.lock|poetry\.lock|Pipfile(\.lock)?|requirements[^/]*\.txt|setup\.(py|cfg)|"
                  r"conftest\.py|pytest\.ini|tox\.ini|\.python-version)$")
TEST = re.compile(r"(^|/)(test_[^/]*|[^/]*_test)\.py$")
TEST_CMD = re.compile(r"\bpytest\b")
DEFAULT = "uv run --frozen pytest -p no:cacheprovider -ra -m 'not integration'"
TESTS = ("tests/**", "**/tests/**", "**/test_*.py", "**/*_test.py", "**/conftest.py")  # test-side files (lint/engine.py too)


def module_name(rel: str) -> str:
    parts = rel[:-3].split("/")
    if parts[0] == "src":
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def pytest_roots(project: Path, files: list[str]) -> dict[str, tuple[Path, str]]:
    """Test-side file → (its pytest root, its bare module name). The root — the first folder above the file without
    `__init__.py`, under the project root: pytest puts it on `sys.path` (rootdir imports, `from helpers import …`). Two
    roots holding the same bare name (`a/test_x.py`, `b/test_x.py`) — both left out: mypy stops with «Duplicate module
    named», and pytest picks one of them by order."""
    found: dict[str, tuple[Path, str]] = {}
    for f in files:
        if not f.endswith((".py", ".pyi")) or not any(fnmatch.fnmatch(f, g) for g in TESTS):
            continue
        d = (project / f).parent
        while d != project and (d / "__init__.py").is_file():
            d = d.parent
        if d != project:
            found[f] = (d, module_name((project / f).relative_to(d).as_posix().removesuffix("i")))
    owner: dict[str, set[Path]] = {}
    for root, name in found.values():
        owner.setdefault(name, set()).add(root)
    clash = {r for roots in owner.values() if len(roots) > 1 for r in roots}
    return {f: v for f, v in found.items() if v[0] not in clash}


def imports(rel: str, tree: ast.AST, known: set[str]) -> set[str]:
    """Known modules the file imports: `import a.b`, `from a import b` (a submodule `a.b` or the package `a`), relative;
    with their parent packages."""
    pkg = module_name(rel).split(".")
    if not rel.endswith("__init__.py"):
        pkg = pkg[:-1]
    out = set()
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                up = pkg[:len(pkg) - node.level + 1] if node.level > 1 else pkg
                base = ".".join([*up, *([base] if base else [])])
            names = [f"{base}.{a.name}" for a in node.names] + [base]
        for n in names:
            while n and n not in known:
                n = n.rpartition(".")[0]
            while n:  # importing `a.b` runs the package `a` (its `__init__.py`) too
                if n in known:
                    out.add(n)
                n = n.rpartition(".")[0]
    return out


def main():
    project = Path(sys.argv[1]).resolve()
    files = [f.strip() for f in sys.stdin if f.strip()]

    def full(reason):
        print(json.dumps({"full": True, "reason": reason}, ensure_ascii=False))

    if os.environ.get("DF_SELFCHECK_MODE") == "integration":
        return full("integration run — the whole slot verify.integration")
    for f in files:
        if FULL.search(f):
            return full(f"configuration or dependencies changed: {f}")
        if not f.endswith(".py") and not f.endswith(".md") and not f.startswith("docs/"):
            return full(f"input outside Python modules changed: {f}")
        if f.endswith(".py") and not (project / f).is_file():
            return full(f"file deleted: {f}")
    by_module, trees = {}, {}
    for p in project.rglob("*.py"):
        rel = p.relative_to(project).as_posix()
        if SKIP & set(rel.split("/")[:-1]) or rel.startswith(workdir.task_prefixes()):
            continue
        try:
            trees[rel] = ast.parse(p.read_text(encoding="utf-8", errors="replace"), filename=rel)
        except SyntaxError:
            if rel in files:
                return full(f"file does not parse: {rel}")
            continue
        by_module[module_name(rel)] = rel
    for rel, (_, name) in pytest_roots(project, sorted(trees)).items():
        by_module.setdefault(name, rel)  # a rootdir import: `from helpers import two`
    known = set(by_module)
    users: dict[str, set[str]] = {}
    for rel, tree in trees.items():
        for m in imports(rel, tree, known):
            users.setdefault(by_module[m], set()).add(rel)
    changed = [f for f in files if f.endswith(".py")]
    seen, queue = set(changed), list(changed)
    while queue:
        for rel in users.get(queue.pop(), ()):
            if rel not in seen:
                seen.add(rel)
                queue.append(rel)
    tests = sorted(f for f in seen if TEST.search(f))
    if not tests:
        print(json.dumps({"full": False, "reason": "no tests touch the change — new logic without tests?",
                          "commands": other_commands()}, ensure_ascii=False))
        return
    print(json.dumps({"full": False, "reason": f"affected tests: {len(tests)} (modules in closure {len(seen)})",
                      "commands": other_commands() + [f"{test_command()} {' '.join(shlex.quote(t) for t in tests)}"]},
                     ensure_ascii=False))


def verify() -> list[str]:
    try:
        return json.loads(os.environ.get("DF_VERIFY_COMMANDS") or "[]")
    except ValueError:
        return []


def other_commands() -> list[str]:
    """`verify.commands` except the tests: the narrow choice changes only the test set."""
    return [c for c in verify() if not TEST_CMD.search(c)]


def test_command() -> str:
    """The pytest command of `verify.commands` without its note, else the module's default."""
    return next((c.split("  #")[0].strip() for c in verify() if TEST_CMD.search(c)), DEFAULT)


if __name__ == "__main__":
    main()
