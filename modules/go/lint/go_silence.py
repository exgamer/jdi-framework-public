#!/usr/bin/env python3
"""Go silence profile for `tools/lint/diff_silence.py` (the mechanism is there; `SILENCE` attribute of `modules/go/lint/engine.py`).

Rule `silence:go` (`RULES.md` table next to it, row `check-silenced`): `//nolint` (must be
`//nolint:<linter> // reason`), `t.Skip`/`Skipf`/`SkipNow` in `*_test.go` without a reason (a message string `t.Skip("…")`
with a word is a reason; `t.SkipNow()`, `t.Skip()` are not); in `.golangci.yml`/`.golangci.yaml` — new entries in `disable`,
`exclusions`, `exclude*`, `skip-dirs`/`skip-files`, `disabled-checks`, `disable-all: true`, `disabled: true`.
"""
import re

NOLINT = re.compile(r"//\s*nolint\b")
NOLINT_OK = re.compile(r"//nolint:[\w,-]+\s*//\s*(.*)$")
GO_SKIP = re.compile(r"\b\w+\.(?:Skip|Skipf|SkipNow)\(")
# the first argument of a test skip is a string literal (message), including the format `fmt.Sprintf("…", …)`
SKIP_MESSAGE = re.compile(r"\b\w+\.(?:Skip|Skipf)\s*\(\s*(?:(?:fmt\.)?[Ss]printf\s*\(\s*)?(['\"`])((?:\\.|(?!\1).)*)\1", re.S)
# Config keys where an entry disables a check
KEYS = {"disable", "disabled-checks", "exclusions", "exclude", "exclude-rules", "exclude-dirs", "exclude-files",
        "exclude-functions", "skip-dirs", "skip-files"}
FLAGS = {"disable-all", "disabled"}  # with value true

FILES = {"go": (r"\.go$", "code"), "golangci": (r"^\.golangci\.ya?ml$", "config")}
MARKERS = (NOLINT,)
NOT_REASON = (NOLINT, GO_SKIP)
DOC_TAG = None
SUB_ROOT = ()


def weaken(key, value, lines, old_text):
    return f"`{key}: true`" if key in FLAGS and value.lower() == "true" else None


CONFIG = {"golangci": (KEYS, weaken)}


def code_findings(lines, added, path, kind, h):
    out = []
    go_test = path.endswith("_test.go")  # `x.Skip(n)` outside tests — query builders, iterators
    for n in sorted(added):
        i = n - 1
        if i >= len(lines):
            continue
        line = lines[i]
        if NOLINT.search(line):
            m = NOLINT_OK.search(line)
            if not (m and h.WORD.search(m.group(1))):
                out.append((n, "`//nolint` without a linter or reason — use `//nolint:<linter> // reason`"))
        elif go_test and GO_SKIP.search(line) and not (h.message(lines, i, SKIP_MESSAGE) or h.explained(lines, i)):
            out.append((n, "test skipped without a reason — add a message `t.Skip(\"…\")` or a comment"))
    return out
