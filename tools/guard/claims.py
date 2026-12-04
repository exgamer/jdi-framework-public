#!/usr/bin/env python3
"""The section of unchecked and inexact statements in a result for people (`core/principles.md#checked-only`) — one reader
for `result.py`, `pdf.py`, `audit.py`, `facts.py`. A library, no CLI.

  MARK            «[<a mark's form>]», any of the four marks (`claim.*` terms of `tools/lang/terms.py`), case-insensitive
  NOT_CHECKED     the `Not checked:` scope line
  is_section_line / is_not_checked / section_span / problems / self_contained / is_where / where_cell / task_folder / task_labels — see each
  docstring
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
from terms import en, is_term, rx, starts  # noqa: E402
from workdir import TASK_KEY, TASK_SIGNS, TASKS, WORK  # noqa: E402

MARKS = ("claim.unverified", "claim.estimate", "claim.assumption", "claim.prod")
MARK = re.compile(rf"\[({rx(*MARKS)})\]", re.I)
# «Not checked: …», «**Not checked:**», «`Not checked:`», «Не проверено и почему:», a heading «## Not checked»
NOT_CHECKED = re.compile(rf"^[\s>*_|#`-]*{rx('result.not-checked')}[*_`]*(?:\s*[:—–-]|\s+[^:\n]{{0,30}}:|\s*$)", re.I)
_SECTION = rx("claim.section")
HEADING = re.compile(rf"^\s*(#{{1,6}})\s*[*_`]*{_SECTION}[*_`]*\s*:?\s*$", re.I)
ONE_LINE = re.compile(rf"^[\s>*_|`-]*{_SECTION}[*_`]*\s*:", re.I)
ANY_HEADING = re.compile(r"^\s*(#{1,6})\s+(.*)$")
SOURCES = re.compile(rf"^\s*#{{1,6}}\s*[*_`]*{rx('facts.sources-section')}\b", re.I)
SHOW = 5  # findings of one kind printed; the rest — a count

# internal references: the reader of a result for people has no access to the task's numbering and files
_BARE_PATH = re.compile(r"[\w./-]+\.(?:md|sh|py)\b(?!:\d)")
_INTERNAL = (
    (re.compile(r"\bS\d+\.a\b"), "S<n>.a"),
    (re.compile(r"\bAC\d+\b"), "AC<n>"),
    (re.compile(r"\bR\d+\b"), "R<n>"),
    (re.compile(r"\bT\d+\b"), "T<n>"),
    (re.compile(r"\bL\d+\b"), "L<n>"),
    (re.compile(r"\bQ\d+\b"), "Q<n>"),
    (re.compile(r"\bI\d+\b"), "I<n>"),
    (re.compile(r"\b[BDO]-\d+\b"), "B-/D-/O-<n>"),
    (re.compile(r"\{TASKS\}/"), "{TASKS}/"),
    (_BARE_PATH, "path without :<line>"),
)
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
_S_REF = re.compile(r"\bS\d+\b")
_URL = re.compile(r"https?://\S+")
# one letter and a number is also an ordinary word («Cloudflare R2», «Q3 2026», «L2», «AWS S3», «T1»): inside a task
# folder such a label is internal only when the task's artifacts name it
_WORDLIKE = {"R<n>", "T<n>", "L<n>", "Q<n>", "I<n>", "S<n>"}
_LABEL = re.compile(r"\b[RTLQIS]\d+\b")
TASK_ARTIFACTS = ("requirements.md", "design.md", "plan.md", "rules-log.md", "answers.md")


def task_folder(path: Path) -> Path | None:
    """The task folder `<WORK>/<TASKS>/<key>` holding `path` (itself or a parent); outside one — None."""
    p = path.resolve()
    return next((q for q in (p, *p.parents) if q.parent.name == TASKS and q.parent.parent.name == WORK), None)


def task_labels(folder: Path | None) -> set[str] | None:
    """The one-letter labels (`R1`, `T3`, `Q11`…) the task's artifacts (`TASK_ARTIFACTS`) name — for `self_contained`;
    no folder — None (every such label counts)."""
    if folder is None:
        return None
    out: set[str] = set()
    for name in TASK_ARTIFACTS:
        try:
            out |= set(_LABEL.findall((folder / name).read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    return out


def is_where(title: str) -> bool:
    """A table column of a code location («Where», `claim.where`)."""
    return is_term(title.strip("*_` "), "claim.where")


_AFTER_TASKS = re.compile(r"\{TASKS\}[`*_]*$")


def _task_path(text: str, m: re.Match) -> bool:
    """A path of the task folder: after `{TASKS}` (code span or emphasis marks between allowed), through
    `<WORK>/<TASKS>/`, the short form `<TASKS>/<key>/<task file>` (`TASK_SIGNS`; a project folder so named — deeper
    or with another file — stays a code path), or a bare task artifact name."""
    p = m.group(0).removeprefix("./")
    seg = p.split("/")
    short = len(seg) == 3 and seg[0] == TASKS and TASK_KEY.fullmatch(seg[1]) is not None and seg[2] in TASK_SIGNS
    return (bool(_AFTER_TASKS.search(text[:m.start()])) or f"{WORK}/{TASKS}/" in p or short
            or ("/" not in p and p in TASK_ARTIFACTS))


def where_cell(text: str) -> str:
    """A cell of a «Where» column without its code paths with no `:<line>`: there a path is a location (a finding on
    the whole file); in the body such a path stays a finding of `self_contained`. A task folder path stays: it is forbidden
    everywhere, a «Where» cell included."""
    return _BARE_PATH.sub(lambda m: m.group(0) if _task_path(text, m) else " ", text)


_CODE_SPAN = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)")


def _cells(line: str) -> list[str]:
    """The cells of a Markdown table row: split on a `|` not escaped (`\\|`) and not inside a code span."""
    s = line.strip()
    code = [m.span() for m in _CODE_SPAN.finditer(s)]
    cuts = [i for i, ch in enumerate(s) if ch == "|" and (i == 0 or s[i - 1] != "\\")
            and not any(a <= i < b for a, b in code)]
    out = [s[a + 1:b] for a, b in zip([-1, *cuts], [*cuts, len(s)])]
    if cuts and cuts[0] == 0:
        out = out[1:]
    if cuts and cuts[-1] == len(s) - 1:
        out = out[:-1]
    return out


def fenced(lines: list[str]) -> list[bool]:
    """True for the lines of a ``` / ~~~ block (the fences too)."""
    out, inside = [], False
    for line in lines:
        mark = line.lstrip().startswith(("```", "~~~"))
        out.append(inside or mark)
        if mark:
            inside = not inside
    return out


def is_section_line(line: str) -> bool:
    """The heading `#…# <claim.section>` or the one-line form `<claim.section>: …` (any form; `**`/backticks allowed)."""
    return bool(HEADING.match(line) or ONE_LINE.match(line))


def is_not_checked(line: str) -> bool:
    """The `Not checked:` scope line: not the section's heading or one-line form, not a line led by a mark (R6)."""
    return bool(NOT_CHECKED.match(line)) and not is_section_line(line) and not MARK.search(line[:40])


def _span(lines: list[str], fence: list[bool], start: int) -> tuple[int, int]:
    m = HEADING.match(lines[start])
    if not m:
        return (start, start + 1)
    level = len(m.group(1))
    for j in range(start + 1, len(lines)):
        if fence[j]:
            continue
        h = ANY_HEADING.match(lines[j])
        if (h and len(h.group(1)) <= level) or is_not_checked(lines[j]):
            return (start, j)
    return (start, len(lines))


def _starts(lines: list[str], fence: list[bool]) -> list[int]:
    return [i for i, line in enumerate(lines) if not fence[i] and is_section_line(line)]


def section_span(lines: list[str]) -> tuple[int, int] | None:
    """0-based [start, end) of the first section: the heading up to the next heading of the same or a higher level (or
    the `Not checked:` line); the one-line form — (i, i+1); none — None. A second section is a finding of `problems`."""
    fence = fenced(lines)
    found = _starts(lines, fence)
    return _span(lines, fence, found[0]) if found else None


def problems(text: str, where: str) -> list[str]:
    """Findings: no section before `Not checked:`; a mark outside the section; the section after `Not checked:`; a second
    section."""
    lines = text.splitlines()
    fence = fenced(lines)
    found = _starts(lines, fence)
    out: list[str] = []
    span = _span(lines, fence, found[0]) if found else None
    if span is None:
        out.append(f"{where}: no section «{en('claim.section')}» before «{en('result.not-checked')}:» (nothing — «—»)")
    else:
        for i in found[1:]:
            out.append(f"{where}:{i + 1}: a second section «{en('claim.section')}» — one section, merge the items")
        checked = [i for i, line in enumerate(lines) if not fence[i] and is_not_checked(line)]
        if checked and checked[-1] < span[0]:
            out.append(f"{where}:{span[0] + 1}: the section is after «{en('result.not-checked')}:» — it goes before it")
    stray = [(i, m.group(0)) for i, line in enumerate(lines) if not fence[i] and not (span and span[0] <= i < span[1])
             for m in MARK.finditer(line)]
    for i, mark in stray[:SHOW]:
        out.append(f"{where}:{i + 1}: mark {mark} outside the section «{en('claim.section')}» — move the item into it")
    if len(stray) > SHOW:
        out.append(f"{where}: … and {len(stray) - SHOW} more marks outside the section")
    return out


def self_contained(text: str, where: str, known: set[str] | None = None) -> list[str]:
    """A result for people names no task-internal reference (R<n>, AC<n>, S<n>.a, T<n>, L<n>, Q<n>, I<n>, B-/D-/O-<n>,
    `{TASKS}/`, a path to .md/.sh/.py without `:<line>`) outside the sections «Sources» and «Appendix»; `S<n>` — only when
    there is no «Sources» section. `file:line` is allowed, a path without a line — in a «Where» column (`where_cell`);
    code blocks and URLs are skipped. `known` — the labels of the
    task (`task_labels`): a one-letter label (R, T, L, Q, I, S and a number) counts only when it is among them."""
    lines = text.splitlines()
    fence = fenced(lines)
    has_sources = any(not fence[i] and SOURCES.match(line) for i, line in enumerate(lines))
    skip, level = False, 0
    hits: list[str] = []
    cols: set[int] = set()  # the «Where» columns of the current Markdown table
    for i, line in enumerate(lines):
        if fence[i]:
            continue
        h = ANY_HEADING.match(line)
        if h:
            title = h.group(2).strip().strip("*_` ")
            if skip and len(h.group(1)) <= level:
                skip = False
            if not skip and (SOURCES.match(line) or starts(title, "claim.appendix")):
                skip, level = True, len(h.group(1))
        if skip:
            continue
        clean = _URL.sub(" ", line)
        if not clean.lstrip().startswith("|"):
            cols = set()
        elif i + 1 < len(lines) and _TABLE_SEP.match(lines[i + 1]):  # the header row of a Markdown table
            cols = {k for k, c in enumerate(_cells(clean)) if is_where(c)}
        elif cols and not _TABLE_SEP.match(clean):
            clean = "|".join(where_cell(c) if k in cols else c for k, c in enumerate(_cells(clean)))
        patterns = list(_INTERNAL) + ([] if has_sources else [(_S_REF, "S<n>")])
        for rx_, label in patterns:
            for m in rx_.finditer(clean):
                if known is not None and label in _WORDLIKE and m.group(0) not in known:
                    continue
                hits.append(f"{where}:{i + 1}: internal reference «{m.group(0)}» ({label}) in a result for people — "
                            f"say it in words; `file:line` is allowed")
    out = hits[:SHOW]
    if len(hits) > SHOW:
        out.append(f"{where}: … and {len(hits) - SHOW} more internal references")
    return out
