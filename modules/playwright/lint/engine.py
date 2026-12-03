"""Playwright UI tests engine for `tools/lint/lint.py playwright <tests root> [--base REV]` (slot `lint.engine`): standard
library only — no ruff, pytest or node needed. Python tests — AST; TS/JS tests (`@playwright/test`, `conventions-ts.md`) —
line rules on `playwright.config.*`, files importing Playwright and files under an `e2e/` folder. Rules — `RULES.md` next
to this file; finding — `file:line: message (tag) 🪪 pw:<id>` (a candidate — `file:line: candidate — verify: …`, does not
fail), summary `pwcheck: files: N; findings: M`. With `--base` — changed and new files (`tools/lint/greps.py`, `changed`);
task scripts in task folders (`workdir.task_prefixes`, new and old layout) — never.
"""
from __future__ import annotations

import ast
import io
import tokenize
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "modules"))
import workdir  # noqa: E402  — the task folder prefixes

SKIP = {".venv", "venv", "node_modules", ".git", "site-packages", "__pycache__", ".jdi", ".pytest_cache", ".nuxt", ".output",
        "dist", "test-results", "playwright-report"}
TS = (".ts", ".mts", ".cts", ".js", ".mjs", ".cjs")
PAGE_OBJECT = {"pages", "components"}  # page objects: actions and waits only
NO_RETRY = {"is_visible", "is_hidden", "is_enabled", "is_disabled", "is_checked", "is_editable", "text_content",
            "inner_text", "inner_html", "input_value", "get_attribute", "count", "title"}
SELECTOR_CALLS = {"locator", "query_selector", "query_selector_all", "wait_for_selector", "click", "fill", "hover"}
ACTIONS = {"click", "dblclick", "fill", "type", "press", "check", "uncheck", "hover", "select_option", "set_input_files", "tap",
           "drag_to"}
# selector kinds ❌ of `conventions.md`, «Selectors — priority»: utility classes, text in a CSS selector, structure, `data-v-*`
UNSTABLE = re.compile(r"has-text|text=|:text\(|:nth-child|:nth-of-type|\s>\s|\[data-v-|(^|[\s,])\.(ant|el|v|mui|btn|col|row|d|flex|text|bg|p|m|mt|mb|w|h)-")
RULES = {  # id: (tag, message)
    "hard-wait": ("ui-hard-wait", "fixed pause — wait for a state (`wait_for`, `expect`)"),
    "assert-no-retry": ("ui-assert-without-retry", "`assert` on a page value without retry — `expect(...)`"),
    "assert-in-page-object": ("ui-assert-in-page-object", "check in a page object — asserts only in tests"),
    "broad-except": ("ui-broad-except", "`except` without a specific type swallows real errors"),
    "goto-without-wait": ("ui-goto-without-wait", "`goto` without `wait_until=\"domcontentloaded\"`"),
    "unstable-selector": ("ui-unstable-selector", "selector by utility class, text or structure, or an action on a text locator, without `# TODO` asking for a test attribute; `data-v-*` — always (changes every build)"),
    "else-after-return": ("else-after-return", "`else`/`elif` after a branch that exits — early exit"),
    "test-package": ("ui-test-package-missing", "test folder without `__init__.py`"),
    "force-action": ("ui-force-action", "`force=True` / `dispatch_event(\"click\")` skips actionability checks — a real click, "
                     "or a reason comment on the line"),
    "ts-hard-wait": ("ui-hard-wait", "`waitForTimeout` — wait for a state (`expect(...)`, `expect.poll`, `toPass`)"),
    "ts-secret": ("hardcoded-secret", "a credential as a literal in an e2e helper or config — from env, no literal fallback"),
    "ts-serial": ("ui-tests-dependent", "serial tests — each test sets up its own data; serial only for steps of one scenario "
                  "with no state shared between tests"),
    "ts-unit": ("ui-unit-in-e2e", "unit tests collected by Playwright — unit tests run by the unit runner next to "
                       "the file; `testDir` — the e2e folder only"),
    "ts-trace-lost": ("ui-trace-lost", "`trace` on a retry with no retries — no trace is written; `retain-on-failure`"),
}
CANDIDATES = {"force-action", "ts-serial"}  # «candidate — verify»: the reviewer decides, the run does not fail


def _task_script(rel: str) -> bool:
    """A task script (a task folder, new or old layout): not a UI test."""
    return rel.startswith(workdir.task_prefixes())


def _files(project: Path, base) -> list[str]:
    """Python files and TS/JS Playwright files (`ts_scope`) of the run."""
    if base:
        import greps
        names = [f for f in greps.changed(project, ".", base) if not SKIP & set(Path(f).parts) and not _task_script(f)]
    else:
        names = [p.relative_to(project).as_posix() for p in project.rglob("*") if p.suffix in (".py", *TS) and p.is_file()
                 and not SKIP & set(p.relative_to(project).parts) and not _task_script(p.relative_to(project).as_posix())]
    out = []
    for f in sorted(names):
        if f.endswith(".py"):
            out.append(f)
        elif f.endswith(TS) and (project / f).is_file() and ts_scope(f, (project / f).read_text(encoding="utf-8", errors="replace")):
            out.append(f)
    return out


def _attr(node) -> str:
    return node.func.attr if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) else ""


def _text_target(node) -> bool:
    """An action called on a `get_by_text(...)` locator (through `.first`, `.last`, `.nth()`, `.filter()`): text is for
    content checks, not for finding what to click (`conventions.md`, «Selectors — priority»)."""
    v = node.func.value if isinstance(node.func, ast.Attribute) else None
    while v is not None:
        if _attr(v) == "get_by_text":
            return True
        if isinstance(v, ast.Attribute) and v.attr in ("first", "last"):
            v = v.value
        elif _attr(v) in ("nth", "filter"):
            v = v.func.value
        else:
            return False
    return False


def _exits(body: list) -> bool:
    return bool(body) and isinstance(body[-1], (ast.Return, ast.Raise, ast.Continue, ast.Break))


def _page_value(node) -> bool:
    """An expression reading the page state: a no-retry getter call or `page.url`."""
    for n in ast.walk(node):
        if _attr(n) in NO_RETRY:
            return True
        if isinstance(n, ast.Attribute) and n.attr == "url" and "page" in ast.unparse(n.value).lower():
            return True
    return False


CLOCKS = {"monotonic", "perf_counter", "time"}


def _own(body: list):
    """Nodes of a loop body, not entering nested loops, functions or classes: the pauses and checks of this loop only."""
    stack = list(body)
    while stack:
        n = stack.pop()
        yield n
        if not isinstance(n, (ast.While, ast.For, ast.AsyncFor, ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            stack.extend(ast.iter_child_nodes(n))


def _clock_compare(node) -> bool:
    """A comparison whose operand reads a clock (`time.monotonic() < end`, `time.time() - t0 > limit`)."""
    return any(isinstance(c, ast.Compare) and any(
        isinstance(n, ast.Call) and (_attr(n) in CLOCKS or isinstance(n.func, ast.Name) and n.func.id in CLOCKS)
        for n in ast.walk(c)) for c in ast.walk(node))


def _deadline_polls(tree, rel: str) -> set[int]:
    """ids of pause calls right in the body of a loop bounded by a deadline — its condition compares a clock reading, or an
    `if` in it does and exits — the poll step of a `framework/` helper (`conventions.md`, «Never `time.sleep()`»); a pause
    in a nested loop or function — not; outside `framework/` — none."""
    if "framework" not in Path(rel).parts[:-1]:
        return set()
    out = set()
    for loop in ast.walk(tree):
        if not isinstance(loop, (ast.While, ast.For)):
            continue
        own = list(_own(loop.body))
        if (isinstance(loop, ast.While) and _clock_compare(loop.test)) or any(
                isinstance(n, ast.If) and _clock_compare(n.test) and _exits(n.body) for n in own):
            out |= {id(n) for n in own if isinstance(n, ast.Call)}
    return out


def check_file(rel: str, text: str) -> list[tuple[int, str]]:
    """[(line, rule id)] of one file."""
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        return [(e.lineno or 1, "syntax")]
    lines = text.splitlines()
    try:  # lines holding a real comment (`#` in a selector string is not one)
        commented = {t.start[0] for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.COMMENT}
    except (tokenize.TokenError, SyntaxError):
        commented = set()
    page_object = bool(PAGE_OBJECT & set(Path(rel).parts[:-1]))
    sleeps = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "time"
              for a in n.names if a.name == "sleep"}
    polls = _deadline_polls(tree, rel)
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            a = _attr(n)
            if (a == "wait_for_timeout" or (a == "sleep" and ast.unparse(n.func.value) == "time")
                    or (isinstance(n.func, ast.Name) and n.func.id in sleeps)) and id(n) not in polls:
                out.append((n.lineno, "hard-wait"))
            wait = next((k.value for k in n.keywords if k.arg == "wait_until"), None)
            if a == "goto" and not (isinstance(wait, ast.Constant) and wait.value == "domcontentloaded"):
                out.append((n.lineno, "goto-without-wait"))  # `commit`/`load`/`networkidle` — not the agreed wait
            if page_object and isinstance(n.func, ast.Name) and n.func.id == "expect":
                out.append((n.lineno, "assert-in-page-object"))
            force = any(k.arg == "force" and isinstance(k.value, ast.Constant) and k.value.value is True for k in n.keywords)
            click = a == "dispatch_event" and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == "click"
            if (force or click) and n.lineno not in commented:  # a reason comment on the line excuses it
                out.append((n.lineno, "force-action"))
            sel = n.args[0] if n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str) else None
            if (a in SELECTOR_CALLS and sel is not None and UNSTABLE.search(sel.value)) or (a in ACTIONS and _text_target(n)):
                near = " ".join(lines[max(0, n.lineno - 2):n.lineno])
                build_hash = sel is not None and "[data-v-" in sel.value  # changes every build: a TODO does not excuse it
                if build_hash or "TODO" not in near:
                    out.append((n.lineno, "unstable-selector"))
        elif isinstance(n, ast.Assert):
            out.append((n.lineno, "assert-in-page-object") if page_object else None)
            if _page_value(n.test):
                out.append((n.lineno, "assert-no-retry"))
        elif isinstance(n, ast.ExceptHandler):
            if n.type is None or (isinstance(n.type, ast.Name) and n.type.id in ("Exception", "BaseException")):
                out.append((n.lineno, "broad-except"))
        elif isinstance(n, ast.If) and n.orelse and _exits(n.body):
            out.append((n.orelse[0].lineno - (0 if isinstance(n.orelse[0], ast.If) else 1), "else-after-return"))
    return sorted({x for x in out if x})


TS_COMMENT = re.compile(r"^\s*(?://|/\*|\*)")
TS_PW_IMPORT = re.compile(r"""from\s+['"](?:@playwright/test|playwright(?:-core)?)['"]|require\(\s*['"]@playwright/test['"]""")
TS_WAIT = re.compile(r"\.waitForTimeout\s*\(")
TS_SERIAL = re.compile(r"\bdescribe\.serial\b|\bmode\s*:\s*['\"]serial['\"]")
# a credential literal: a password/secret key or variable, a fill of a password field, a literal fallback of a secret env variable
TS_SECRET = [re.compile(r"\b(?:password|passwd|pwd|secret|api_?key|client_?secret)(?!\w*(?:Input|Field|Selector|Label|Locator)\b)\w*['\"]?"
                        r"\s*[:=]\s*(['\"`])(?![#.\[])(?![^'\"`\n]*(?:\[[^\]\n]*=|\s>\s))[^'\"`$\n]+\1", re.I),  # not a selector
             re.compile(r"(?i:password|passwd|пароль).*\.fill\(\s*(['\"`])[^'\"`$\n]+\1"),
             re.compile(r"process\.env\.\w*(?:PASS|SECRET|TOKEN|KEY)\w*\s*(?:\?\?|\|\|)\s*(['\"`])[^'\"`\n]+\1")]
TS_HELPER = {"helpers", "helper", "fixtures", "support", "utils"}  # e2e helper folders: credentials come from env
TS_UNIT = re.compile(r"\bname\s*:\s*['\"]unit['\"]|\b(?:testMatch|testDir)\s*:.*\bunit\b")
TS_TRACE = re.compile(r"\btrace\s*:\s*['\"]on-(?:first|all)-retr(?:y|ies)['\"]")
TS_RETRIES = re.compile(r"\bretries\s*:\s*([^,\n}]+)")


def _pw_config(rel: str) -> bool:
    return Path(rel).name.startswith("playwright.config.")


def ts_scope(rel: str, text: str) -> bool:
    """A TS/JS Playwright file: the config, a file importing Playwright, a file under an `e2e/` folder."""
    return _pw_config(rel) or "e2e" in Path(rel).parts[:-1] or bool(TS_PW_IMPORT.search(text))


def check_ts(rel: str, text: str, project: Path) -> list[tuple[int, str]]:
    """[(line, rule id)] of one TS/JS Playwright file (`conventions-ts.md`)."""
    name = Path(rel).name
    helper = (bool(TS_HELPER & set(Path(rel).parts[:-1])) or _pw_config(rel) or ".setup." in name
              or name.startswith(("global-setup.", "global-teardown.")))
    out = []
    lines = text.splitlines()
    for no, ln in enumerate(lines, 1):
        if TS_COMMENT.match(ln):
            continue
        if TS_WAIT.search(ln):
            out.append((no, "ts-hard-wait"))
        if TS_SERIAL.search(ln):
            out.append((no, "ts-serial"))
        if helper and any(r.search(ln) for r in TS_SECRET):
            out.append((no, "ts-secret"))
        if _pw_config(rel) and TS_UNIT.search(ln) and not any(r == "ts-unit" for _, r in out):
            out.append((no, "ts-unit"))  # one per config: the `unit` project name and its `testMatch` — one fault
    if not _pw_config(rel):
        return out
    code = "\n".join("" if TS_COMMENT.match(ln) else ln for ln in lines)
    if "testDir" not in code and "testMatch" not in code and (project / Path(rel).parent / "package.json").is_file():
        out.append((1, "ts-unit"))  # the default testDir — the config folder: every *.test.* file, unit tests too
    trace = TS_TRACE.search(code)
    if trace and not any(re.search(r"[1-9]", v) for v in TS_RETRIES.findall(code)):
        out.append((code.count("\n", 0, trace.start()) + 1, "ts-trace-lost"))
    return out


def missing_init(project: Path, files: list[str]) -> list[str]:
    """Test folders (a `test_*.py` inside `tests/`) without `__init__.py`: pytest confuses same-named files."""
    dirs = {Path(f).parent for f in files if Path(f).name.startswith("test_") and "tests" in Path(f).parts}
    out = set()
    for d in dirs:
        parts = d.parts
        for i in range(parts.index("tests"), len(parts)):
            sub = Path(*parts[:i + 1])
            if not (project / sub / "__init__.py").is_file():
                out.add(sub.as_posix())
    return sorted(out)


def run(a, project: Path) -> int:
    files = _files(project, a.base)
    found = 0
    for rel in files:
        p = project / rel
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for line, rule in (check_ts(rel, text, project) if rel.endswith(TS) else check_file(rel, text)):
            tag, msg = RULES.get(rule, ("syntax", "does not parse — rules did not run on the file"))
            if rule in CANDIDATES:
                print(f"{rel}:{line}: candidate — verify: {msg} ({tag}) 🪪 pw:{rule}")
                continue
            print(f"{rel}:{line}: {msg} ({tag}) 🪪 pw:{rule}")
            found += 1
    for d in missing_init(project, files):
        tag, msg = RULES["test-package"]
        print(f"{d}/__init__.py:1: {msg} ({tag}) 🪪 pw:test-package")
        found += 1
    print(f"pwcheck: files: {len(files)}; findings: {found}", flush=True)
    return 1 if found else 0


def finished(output: str) -> bool:
    """The run reached the end (with or without findings) rather than crashed."""
    return bool(re.search(r"^pwcheck: files: \d+; findings: \d+$", output, re.M)) and "(syntax)" not in output
