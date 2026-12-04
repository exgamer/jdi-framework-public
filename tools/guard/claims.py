#!/usr/bin/env python3
"""The section of unchecked and inexact statements in a result for people (`core/principles.md#checked-only`) — one reader
for `result.py`, `pdf.py`, `audit.py`, `facts.py`. A library, no CLI.

  MARK            «[<a mark's form>]», any of the four marks (`claim.*` terms of `tools/lang/terms.py`), case-insensitive
  NOT_CHECKED     the `Not checked:` scope line
  is_section_line / is_not_checked / section_span / problems / self_contained / is_where / where_cell / cells / task_folder /
  task_labels / card / how_problems / is_conditional / confirmation / row_problems / form_problems — see each
  docstring
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
from terms import en, is_term, rx, starts  # noqa: E402
from workdir import TASK_COMMON, TASK_FILES, TASK_KEY, TASK_NUMBERED, TASKS, WORK  # noqa: E402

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


def task_folder(path: Path) -> Path | None:
    """The task folder `<WORK>/<TASKS>/<key>` holding `path` (itself or a parent); outside one — None."""
    p = path.resolve()
    return next((q for q in (p, *p.parents) if q.parent.name == TASKS and q.parent.parent.name == WORK), None)


def task_labels(folder: Path | None) -> set[str] | None:
    """The one-letter labels (`R1`, `T3`, `Q11`…) the task's artifacts (`TASK_NUMBERED`) name — for `self_contained`;
    no folder — None (every such label counts)."""
    if folder is None:
        return None
    out: set[str] = set()
    for name in sorted(TASK_NUMBERED):
        try:
            out |= set(_LABEL.findall((folder / name).read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    return out


def is_where(title: str) -> bool:
    """A table column of a code location («Where», `claim.where`)."""
    return is_term(title.strip("*_` "), "claim.where")


_AFTER_TASKS = re.compile(r"\{TASKS\}[`*_]*$")


def _task_path(text: str, m: re.Match, folder: Path | None = None) -> bool:
    """A path of the task folder: after `{TASKS}` (code span or emphasis marks between allowed), through
    `<WORK>/<TASKS>/`, a bare task artifact name (`TASK_FILES`), or the short form `<TASKS>/<key>/<task file>`: with
    `folder` — only when that file exists beside the task (`folder.parent/<key>/<file>`); without — unless the file is
    a common name of a project's docs (`TASK_COMMON`). A project folder so named stays a code path."""
    p = m.group(0).removeprefix("./")
    seg = p.split("/")
    short = len(seg) == 3 and seg[0] == TASKS and TASK_KEY.fullmatch(seg[1]) is not None and seg[2] in TASK_FILES
    if short:
        short = (folder.parent / seg[1] / seg[2]).is_file() if folder is not None else seg[2] not in TASK_COMMON
    return (bool(_AFTER_TASKS.search(text[:m.start()])) or f"{WORK}/{TASKS}/" in p or short
            or ("/" not in p and p in TASK_FILES))


def where_cell(text: str, folder: Path | None = None) -> str:
    """A cell of a «Where» column without its code paths with no `:<line>`: there a path is a location (a finding on
    the whole file); in the body such a path stays a finding of `self_contained`. A task folder path stays: it is forbidden
    everywhere, a «Where» cell included."""
    return _BARE_PATH.sub(lambda m: m.group(0) if _task_path(text, m, folder) else " ", text)


def cells(line: str) -> list[str]:
    """The cells of a Markdown table row, as GFM: a `|` with an odd number of `\\` right before it is text (`\\\\|` — a
    backslash and a divider); a code span does not protect a `|`; the outer dividers are dropped; cells are not trimmed."""
    s = line.strip()
    cuts = []
    for i, ch in enumerate(s):
        if ch != "|":
            continue
        n = 0
        while n < i and s[i - 1 - n] == "\\":
            n += 1
        if n % 2 == 0:
            cuts.append(i)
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


def card(lines: list[str]) -> tuple[int, int]:
    """0-based [start, end) of the card of a report: after the first level-1 heading up to the next heading of level 1–2
    (code in fences is skipped); no level-1 heading — from 0."""
    fence = fenced(lines)
    heads = [(i, len(m.group(1))) for i, line in enumerate(lines) if not fence[i] and (m := ANY_HEADING.match(line))]
    first = next((i for i, lv in heads if lv == 1), None)
    start = 0 if first is None else first + 1
    end = next((i for i, lv in heads if i >= start and lv <= 2), len(lines))
    return (start, end)


_LEAD = r"[*_`]*"
_HOW_LINE = re.compile(rf"^\s*(?:#{{1,6}}\s*)?{_LEAD}\s*{rx('report.how')}{_LEAD}\s*:?\s*{_LEAD}\s*$", re.I)
_HOW_KEYS = ("report.how.sources", "report.how.tools", "report.how.coverage")


def _how_value(line: str, key: str) -> str | None:
    """The value of a line `[- ]<key>: value` (emphasis allowed), None when the line is not that key."""
    m = re.match(rf"^\s*(?:[-*+]\s+)?{_LEAD}\s*{rx(key)}{_LEAD}\s*:\s*{_LEAD}\s*(.*)$", line, re.I)
    return None if m is None else m.group(1).strip("*_` \t")


def how_problems(lines: list[str], where: str, start: int = 0) -> list[str]:
    """The block «How obtained» (`report.how`) in the card: its line (heading, bold or plain text, `:` optional), then the
    lines «Sources:», «Tools:», «Coverage:» with a non-empty value; «Coverage: not measured» needs `— <reason>`.
    `start` — the index of `lines[0]` in the file (the line number is `start + i + 1`)."""
    fence = fenced(lines)
    at = next((i for i, line in enumerate(lines) if not fence[i] and _HOW_LINE.match(line)), None)
    if at is None:
        return [f"{where}: no block «{en('report.how')}» in the card — {en('report.how.sources').lower()}, "
                f"{en('report.how.tools').lower()}, {en('report.how.coverage').lower()} («{en('report.how.none')} — <reason>»)"]
    body: list[str] = []
    for line in lines[at + 1:]:
        if not line.strip():
            if body:
                break
            continue
        if ANY_HEADING.match(line):
            break
        body.append(line)
    out = []
    for key in _HOW_KEYS:
        vals = [v for line in body if (v := _how_value(line, key)) is not None]
        ok = bool(vals) and bool(vals[0])
        if ok and key == "report.how.coverage" and starts(vals[0], "report.how.none"):
            ok = re.match(rf"{rx('report.how.none')}\s*[—–-]\s*\S", vals[0], re.I) is not None
        if not ok:
            out.append(f"{where}:{start + at + 1}: «{en('report.how')}» without «{en(key)}: …»")
    return out


_COND_KEYS = ("report.cond.conclusion", "report.cond.if", "report.cond.otherwise", "report.cond.ask")
_EMPTY = {"", "—", "-"}


def _col(head: list[str], key: str) -> int | None:
    return next((k for k, c in enumerate(head) if is_term(c.strip("*_` "), key)), None)


def is_conditional(head: list[str]) -> bool:
    """A table header with all four columns of a conditional conclusion (`report.cond.*`)."""
    return all(_col(head, k) is not None for k in _COND_KEYS)


_CONFIRM = (  # the statuses of «Confirmation» (`report.conf.*`), the long forms first; the tail each needs
    ("report.conf.rechecked", r""),
    ("report.conf.stand", r"\W*\S.*\b20\d\d-\d\d-\d\d\b"),
    ("report.conf.test", r"\W*[\w./-]+::\w+"),
    ("report.conf.source", r"\W*S\d+"),
    ("report.conf.calc", r"\W*\S"),
    ("report.conf.not", r"\s*[—–-]\s*\S"),
    ("report.conf.reading", r""),
)


def confirmation(value: str) -> str | None:
    """The key of the status a «Confirmation» value begins with (emphasis and backticks dropped): `report.conf.rechecked`,
    `.stand` + the date, `.test` + `<file>::<name>`, `.source` + `S<n>`, `.calc` + a non-empty rest, `.not` + `— <reason>`,
    `.reading`; a mark `[claim.*]` at the start — `"claim"`; else None."""
    v = value.replace("*", "").replace("`", "").strip()
    if re.match(rf"\[{rx(*MARKS)}\]", v, re.I):
        return "claim"
    for key, tail in _CONFIRM:
        if re.match(rf"{rx(key)}{tail}", v, re.I | re.S):
            return key
    return None


def row_problems(head: list[str], row: list[str], where: str) -> list[str]:
    """A table row of `head`'s width: a conditional table — each of the four columns is filled (not empty, `—`, `-`); a
    «Confirmation» column — a status of the dictionary (`confirmation`)."""
    out = []
    if is_conditional(head):
        for key in _COND_KEYS:
            k = _col(head, key)
            if k is not None and k < len(row) and row[k].strip() in _EMPTY:
                out.append(f"{where}: «{en(key)}» is empty in a conditional conclusion — fill all four columns")
    k = _col(head, "report.col.confirmation")
    if k is not None and k < len(row) and confirmation(row[k]) is None:
        out.append(f"{where}: «{en('report.col.confirmation')}» «{row[k].strip()[:40]}» — a status of the dictionary (report.base)")
    return out


def form_problems(text: str, where: str, inside: bool = False) -> list[str]:
    """The Markdown tables of `text` (header + divider, outside fences): a row with the header's cell count — `row_problems`;
    a conditional table outside `section_span` (and not `inside`) — a finding. At most `SHOW` printed, the rest — a count."""
    lines = text.splitlines()
    fence = fenced(lines)
    span = section_span(lines)
    hits: list[str] = []
    head: list[str] = []
    for i, line in enumerate(lines):
        if fence[i] or not line.lstrip().startswith("|"):
            head = []
            continue
        if i + 1 < len(lines) and not fence[i + 1] and _TABLE_SEP.match(lines[i + 1]) and not _TABLE_SEP.match(line):
            head = [c.strip() for c in cells(line)]
            if is_conditional(head) and not inside and not (span and span[0] <= i < span[1]):
                hits.append(f"{where}:{i + 1}: a conditional conclusion outside the section «{en('claim.section')}»")
        elif head and not _TABLE_SEP.match(line) and len(cells(line)) == len(head):
            hits += row_problems(head, cells(line), f"{where}:{i + 1}")
    out = hits[:SHOW]
    if len(hits) > SHOW:
        out.append(f"{where}: … and {len(hits) - SHOW} more table findings")
    return out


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


def self_contained(text: str, where: str, known: set[str] | None = None, folder: Path | None = None) -> list[str]:
    """A result for people names no task-internal reference (R<n>, AC<n>, S<n>.a, T<n>, L<n>, Q<n>, I<n>, B-/D-/O-<n>,
    `{TASKS}/`, a path to .md/.sh/.py without `:<line>`) outside the sections «Sources» and «Appendix»; `S<n>` — only when
    there is no «Sources» section. `file:line` is allowed, a path without a line — in a «Where» column (`where_cell`);
    code blocks and URLs are skipped. `known` — the labels of the
    task (`task_labels`): a one-letter label (R, T, L, Q, I, S and a number) counts only when it is among them. `folder` —
    the task folder (`where_cell`, short form of a task path). A body row with a cell count other than the header's
    is plain text: `where_cell` is not applied."""
    lines = text.splitlines()
    fence = fenced(lines)
    has_sources = any(not fence[i] and SOURCES.match(line) for i, line in enumerate(lines))
    skip, level = False, 0
    hits: list[str] = []
    cols: set[int] = set()  # the «Where» columns of the current Markdown table
    width = 0  # the header's cell count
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
            head = cells(clean)
            cols, width = {k for k, c in enumerate(head) if is_where(c)}, len(head)
        elif cols and not _TABLE_SEP.match(clean) and len(cells(clean)) == width:
            clean = "|".join(where_cell(c, folder) if k in cols else c for k, c in enumerate(cells(clean)))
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
