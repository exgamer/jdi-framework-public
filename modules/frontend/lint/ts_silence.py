#!/usr/bin/env python3
"""TypeScript/JavaScript silence profile for `tools/lint/diff_silence.py` (the mechanism is there) — any web client, its own
line in the `lint` slot of `frontend` (a stack over it repeats the line in its slot, so it runs once):

    python3 {DF}/modules/frontend/lint/ts_silence.py <project root> --base <base>

Rule `silence:ts` (row `check-silenced`), in added lines of `.ts .tsx .js .jsx .mjs .cjs
.vue .svelte`: `@ts-ignore`, `@ts-nocheck`, `@ts-expect-error` without a reason (text after the marker, or a comment
right above); `eslint-disable`, `eslint-disable-line`, `eslint-disable-next-line` without a reason (` -- reason` after the
rule names, or a comment above; rule names are not a reason) — also in a template's `<!-- … -->`; in test files
(`.test.`, `.spec.`, `e2e/`, `tests/`) `it.skip(`, `test.skip(`, `describe.skip(`, `xit(`, `xdescribe(`, `xtest(` without
a comment, or Playwright's `test.skip(<condition>, '<reason>')`. Weakened `eslint.config.*`, `.eslintrc*` and `tsconfig`
(`strict: false`, a rule turned `off`) — the agent (JS configs are code, not parsed here).
Exit: 0 — clean, 1 — findings, 2 — git failed. Proof — `maintain/tools/check/lint-proof/silence.py`.
"""
import argparse
import re
import sys
from pathlib import Path

TS = re.compile(r"@ts-(?:ignore|nocheck|expect-error)\b:?")
ESLINT = re.compile(r"eslint-disable(?:-next-line|-line)?\b(?:(?!--|\*/).)*")
DIRECTIVE = re.compile(r"(?://|/\*|<!--|^\s*\*)\s*(?:@ts-(?:ignore|nocheck|expect-error)\b|eslint-disable\b)")
SKIP = re.compile(r"\b(?:(?:it|test|describe)\.skip|xit|xdescribe|xtest)\s*\(")
# Playwright: the reason is the second argument after a condition — `test.skip(browserName === 'webkit', 'no WebGL')`
SKIP_MESSAGE = re.compile(r"\btest\.skip\s*\(\s*[^'\"`\s(][^,]*?,\s*(['\"`])((?:\\.|(?!\1).)*)\1", re.S)
HTML = re.compile(r"<!--(.*?)(?:-->|$)")
TEST_FILE = re.compile(r"(?:\.(?:test|spec)\.[cm]?[jt]sx?$|(?:^|/)(?:e2e|tests?|__tests__)/)")

FILES = {"ts": (r"\.(?:[cm]?[jt]sx?|vue|svelte)$", "code")}
MARKERS = (TS, ESLINT)
NOT_REASON = (TS, re.compile(r"eslint-disable"), SKIP)
DOC_TAG = None
CONFIG = {}
SUB_ROOT = ()


def html_reason(lines, i, h):
    """A reason in a template comment: after the marker in the same `<!-- … -->`, or a plain `<!-- reason -->` right above."""
    m = HTML.search(lines[i])
    if m and h.WORD.search(ESLINT.sub(" ", m.group(1)).replace("--", " ")):
        return True
    j = i - 1
    while j >= 0 and not lines[j].strip():
        j -= 1
    above = HTML.fullmatch(lines[j].strip()) if j >= 0 else None
    return bool(above and "eslint-" not in above.group(1) and h.WORD.search(above.group(1)))


def code_findings(lines, added, path, kind, h):
    out = []
    test = bool(TEST_FILE.search(path))
    for n in sorted(added):
        i = n - 1
        if i >= len(lines):
            continue
        line = lines[i]
        if DIRECTIVE.search(line):
            ok = html_reason(lines, i, h) if "<!--" in line else h.explained(lines, i)
            if not ok:
                what = "`@ts-ignore`/`@ts-expect-error`/`@ts-nocheck`" if TS.search(line) else "`eslint-disable`"
                out.append((n, f"{what} without a reason — fix the code, or write the reason after the marker "
                               f"(eslint: ` -- reason`) or in a comment above"))
        elif test and SKIP.search(line) and not (h.message(lines, i, SKIP_MESSAGE) or h.explained(lines, i)):
            out.append((n, "test skipped without a reason — a comment above, or `test.skip(<condition>, '<reason>')`"))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="TS/JS suppressions without a reason in added diff lines")
    ap.add_argument("project")
    ap.add_argument("--base", required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "lint"))
    import diff_silence
    return diff_silence.check(Path(a.project).expanduser().resolve(), a.base, None, [sys.modules[__name__]])


if __name__ == "__main__":
    sys.exit(main())
