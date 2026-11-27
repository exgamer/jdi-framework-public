#!/usr/bin/env python3
"""Python silence profile for `tools/lint/diff_silence.py` (the mechanism is there; `SILENCE` attribute of
`modules/python/lint/engine.py`).

Rule `silence:python` (`RULES.md` next to it, row `check-silenced`), added lines only: `# noqa` without a rule code or
without a reason (`# noqa: S101 — reason` or a comment above); `# type: ignore` without an error code in brackets or
without a reason; `# pragma: no cover` without a reason; a skipped test without a reason — `@pytest.mark.skip` /
`skipif` / `xfail` without `reason=`, `pytest.skip()` / `unittest.skip()` without a message; in `pyproject.toml` — a new
entry that weakens a check in a `[tool.ruff*]`, `[tool.mypy*]`, `[tool.pytest*]` or `[tool.coverage*]` table (`ignore`,
`extend-ignore`, `per-file-ignores`, `exclude`, `ignore_errors`, `ignore_missing_imports`, `disable_error_code`,
`follow_imports = "skip"`, `strict = false`, `omit`, `filterwarnings` with `ignore`) without a reason comment.
"""
import re

NOQA = re.compile(r"#\s*noqa\b(?P<codes>\s*:\s*[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*)?", re.I)
TYPE_IGNORE = re.compile(r"#\s*type:\s*ignore(?P<codes>\[[\w\-, ]+\])?")
NO_COVER = re.compile(r"#\s*pragma:\s*no\s+cover\b")
SKIP_MARK = re.compile(r"@(?:pytest\.mark\.(?:skip|skipif|xfail)|unittest\.(?:skip|skipIf|skipUnless|expectedFailure))\b")
SKIP_CALL = re.compile(r"\b(?:pytest\.(?:skip|xfail)|self\.skipTest)\s*\(")
# a message argument with a word: `reason="…"` or the first string argument
SKIP_MESSAGE = re.compile(r"(?:\breason\s*=\s*|\b(?:skip|xfail|skipTest|skipIf|skipUnless)\s*\(\s*(?:[^,()]+,\s*)?)[rbuf]*(['\"])((?:\\.|(?!\1).)*)\1",
                          re.S)
TABLE = re.compile(r"^\s*\[\[?\s*tool\.(?:ruff|mypy|pytest|coverage)\b")
WEAK = re.compile(r"^\s*(?:\"?)(ignore|extend-ignore|exclude|extend-exclude|ignore_errors|ignore_missing_imports|"
                  r"disable_error_code|omit|filterwarnings|follow_imports|strict)(?:\"?)\s*=\s*(.*)$")

FILES = {"python": (r"\.pyi?$", "code"), "pyproject": (r"^pyproject\.toml$", "code")}
# marker text with its codes — removed before looking for a reason word (`PLR0913`, `[arg-type]` are not a reason)
MARKERS = (re.compile(r"\bnoqa\b(?:\s*:\s*[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*)?", re.I),
           re.compile(r"\btype:\s*ignore\b(?:\[[\w\-, ]+\])?"), re.compile(r"\bpragma:\s*no\s+cover\b"))
NOT_REASON = (NOQA, TYPE_IGNORE, NO_COVER, SKIP_MARK, SKIP_CALL)
DOC_TAG = None
SUB_ROOT = ()
CONFIG: dict = {}


def weak_entry(key: str, value: str) -> bool:
    """A value that weakens: `strict = false`, `follow_imports = "skip"`, a filterwarnings `ignore`, any other key here."""
    v = value.strip().strip(",").lower()
    if key == "strict":
        return v.startswith("false")
    if key == "follow_imports":
        return "skip" in v or "silent" in v
    if key == "filterwarnings":
        return "ignore" in v or v in ("[", "")
    return key not in ("ignore_errors", "ignore_missing_imports") or v.startswith("true")


def pyproject_findings(lines, added, h):
    out, table, array, per_file = [], False, None, False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("["):
            table = bool(TABLE.match(s))
            per_file = table and "per-file-ignores" in s
            array = None
            continue
        if not table or not s or s.startswith("#"):
            continue
        n = i + 1
        m = WEAK.match(line)
        if m:
            key, value = m.group(1), m.group(2)
            array = key if value.strip().startswith("[") and "]" not in value else None
            if n in added and weak_entry(key, value) and not h.explained(lines, i):
                out.append((n, f"`{key}` weakens a check — add a reason comment"))
            continue
        if array and n in added and not h.explained(lines, i):
            out.append((n, f"new entry in `{array}` without a reason comment"))
        if array and "]" in s:
            array = None
        elif per_file and n in added and "=" in s and not h.explained(lines, i):
            out.append((n, "new entry in `per-file-ignores` without a reason comment"))
    return out


def code_findings(lines, added, path, kind, h):
    if kind == "pyproject":
        return pyproject_findings(lines, added, h)
    out = []
    for n in sorted(added):
        i = n - 1
        if i >= len(lines):
            continue
        line = lines[i]
        if m := NOQA.search(line):
            if not m.group("codes"):
                out.append((n, "bare `# noqa` — name the rule: `# noqa: <code>  # reason`"))
            elif not h.explained(lines, i):
                out.append((n, "`# noqa` without a reason — add it on the line or a comment above"))
        elif m := TYPE_IGNORE.search(line):
            if not m.group("codes"):
                out.append((n, "`# type: ignore` without an error code — `# type: ignore[<code>]  # reason`"))
            elif not h.explained(lines, i):
                out.append((n, "`# type: ignore[…]` without a reason — add it on the line or a comment above"))
        elif NO_COVER.search(line) and not h.explained(lines, i):
            out.append((n, "`# pragma: no cover` without a reason"))
        elif (SKIP_MARK.search(line) or SKIP_CALL.search(line)) and not (h.message(lines, i, SKIP_MESSAGE) or h.explained(lines, i)):
            out.append((n, "test skipped without a reason — `reason=\"…\"` or a message"))
    return out
