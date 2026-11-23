#!/usr/bin/env python3
"""PHP silence profile for `tools/lint/diff_silence.py` (the mechanism is there; `SILENCE` attribute of the `php` stack engine).

Rule `silence:php` (the engine's `RULES.md` table, row `check-silenced`): `@phpstan-ignore*` (reason — `(…)` after the
identifier or a comment; an error identifier `argument.type` is not a reason), `markTestSkipped`/
`markTestIncomplete` without a reason (a message string with a word is a reason; `markTestSkipped()`, `('')` are not),
`#[CodeCoverageIgnore]`/`@codeCoverageIgnore*`; in `phpstan*.neon*` — `level` lowered relative to the revision, new entries
in `ignoreErrors`, `excludePaths`/`excludes_analyse`. A docblock tag line (`* @author …`, `* @return …`) is not a reason.
With `--sub` the `phpstan*.neon*` configs are also looked at in the project root.
"""
import re

PHPSTAN_IGNORE = re.compile(r"@phpstan-ignore[\w-]*")
# marker with error identifiers (`argument.type, method.notFound`) — an identifier is not a reason
PHPSTAN_MARKER = re.compile(r"@phpstan-ignore[\w-]*(?:\s+[A-Za-z]\w*(?:\.\w+)+(?:\s*,\s*[A-Za-z]\w*(?:\.\w+)+)*)?")
PHPSTAN_REASON = re.compile(r"@phpstan-ignore[\w-]*(?:\s+[\w.,\s]+?)?\s*\(([^)]*)\)")
PHP_SKIP = re.compile(r"\bmarkTest(?:Skipped|Incomplete)\s*\(")
# the first argument of a test skip is a string literal (message): `markTestSkipped('…')`, named
# `markTestSkipped(message: '…')`, format `sprintf('…', …)`
SKIP_MESSAGE = re.compile(r"\bmarkTest(?:Skipped|Incomplete)\s*\(\s*(?:message\s*:\s*)?"
                          r"(?:[Ss]printf\s*\(\s*)?(['\"`])((?:\\.|(?!\1).)*)\1", re.S)
PHP_COVERAGE = re.compile(r"#\[\s*\\?(?:[\w\\]*\\)?CodeCoverageIgnore\b|@codeCoverageIgnore\w*")
KEYS = {"ignoreErrors", "excludePaths", "excludes_analyse"}

FILES = {"php": (r"\.php$", "code"), "neon": (r"^phpstan[\w.-]*\.neon(\.dist)?$", "config")}
MARKERS = (PHP_COVERAGE, PHPSTAN_MARKER)
NOT_REASON = (PHP_SKIP,)
DOC_TAG = re.compile(r"^(?:/\*\*|\*)\s*@\w")  # a docblock line starting with a tag — another tag, not a reason
SUB_ROOT = ("neon",)


def level(text: str):
    m = re.search(r"^\s+level:\s*(\w+)", text, re.M)
    if not m:
        return None
    v = m.group(1)
    return 99 if v == "max" else int(v) if v.isdigit() else None


def weaken(key, value, lines, old_text):
    if key != "level" or old_text is None:
        return None
    old, new = level(old_text), level("\n".join(lines))
    return f"phpstan level lowered: {old} → {new}" if old is not None and new is not None and new < old else None


CONFIG = {"neon": (KEYS, weaken)}


def code_findings(lines, added, path, kind, h):
    out = []
    for n in sorted(added):
        i = n - 1
        if i >= len(lines):
            continue
        line = lines[i]
        if PHPSTAN_IGNORE.search(line):
            m = PHPSTAN_REASON.search(line)
            if not (m and h.WORD.search(m.group(1))) and not h.explained(lines, i):
                out.append((n, "`@phpstan-ignore` without a reason (`(…)` after the identifier or a comment)"))
        elif PHP_SKIP.search(line) and not (h.message(lines, i, SKIP_MESSAGE) or h.explained(lines, i)):
            out.append((n, "test skipped without a reason — add a message `markTestSkipped('…')` or a comment"))
        elif PHP_COVERAGE.search(line) and not h.explained(lines, i):
            out.append((n, "excluded from coverage without a reason"))
    return out
