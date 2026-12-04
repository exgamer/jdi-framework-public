#!/usr/bin/env python3
"""A document for people: a JSON spec → `<name>.html` by the template → `<name>.pdf` through headless Chrome/Chromium;
`--md` — the same spec as Markdown. Any document: a report, a guide, a summary, a handout. Everything is inline (CSS, SVG
charts): no network.

  pdf.py build <spec.json> --out <dir> [--name N] [--md <file>] [--html-only] [--root <dir>]
                                    — <dir>/<N>.html and <N>.pdf (N — default «document»), the layout checked after the
                                      print; --md — Markdown of the same spec (anchors — `<a id>`); --root — where image blocks take files
                                      (default — the spec's folder)
  pdf.py check <spec.json>          — the spec checked: errors with the block path
  pdf.py from-md <file.md> [--out <spec.json>] [--lang ru|en]
                                    — the spec of a report kind built from its Markdown (default `<the file's folder>/<stem>.json`;
                                      `from_md.py`), then checked: errors — stderr, exit 1 (the spec is written); no file or title —
                                      exit 1, nothing written
  pdf.py schema                     — the spec schema, short
  pdf.py browser                    — the browser found (exit 0) or none (exit 1)

Spec — `render.md` next to this file (`schema` prints it short). Every string of the spec and of a findings file goes
through `tools/guard/leaks.py` `redact` (`core/principles.md#results-masked`): a secret value — its first 4 and `…`.
Charts — matplotlib SVG; no matplotlib — the line «chart not built» in its place, the document is built. Diagrams —
Mermaid through `mmdc` (mermaid-cli) into an inline SVG without scripts, event handlers or outside links; no `mmdc` — the
Mermaid text and the line «diagram not rendered».
Browser — `JDI_CHROME` (a path), then standard install paths, then PATH names, then Playwright's Chromium; run with a
time limit and a temporary profile.
Navigation: the contents — every section and its headings, links with page numbers (a second print), the outline
(bookmarks) from the headings, a link back to the contents on every page, cross-references «[t](#id)» to an «anchor»;
a missing anchor — a warning.
Layout check after the print (`--dump-dom` of the page at the width of its paper): a block wider than its page (a table,
a tile row, code, a diagram) and a running header longer than its margin — a warning with the block path.
Exit: 0 — built; 1 — bad spec; 2 — HTML only: no browser or the browser failed (not with --html-only), bad arguments.
"""
from __future__ import annotations

import argparse
import base64
import glob
import html
import io
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "guard"))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "findings"))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "lang"))
import claims  # noqa: E402
import from_md  # noqa: E402
from leaks import redact  # noqa: E402
from findings import LEVELS  # noqa: E402
from terms import en, forms  # noqa: E402

ENV = "JDI_CHROME"
NAME = re.compile(r"[\w.-]{1,80}")  # --name: output file names, no folder
TIMEOUT = 120  # seconds for one PDF print
BLOCKS = ("text", "table", "chart", "diagram", "findings", "kv", "stats", "image", "pagebreak")
TONES = ("security", "error", "warning", "info", "good", "neutral")  # a stats tile's colour
# a table column's «badge»: "level" — [SECURITY]…[INFO] as pills; else a name of the spec's «badges»: word → colour
MARKS = ("red", "orange", "yellow", "green", "blue", "grey")
LEVEL_WORD = re.compile(r"\[(SECURITY|ERROR|WARNING|INFO)\]")
# the built-in dictionary of claim marks (`[estimate]`…; term keys of `tools/lang/terms.py`): a form -> a colour; a spec cannot override it
CLAIM_MARKS = {f.casefold(): c for k, c in (("claim.unverified", "grey"), ("claim.estimate", "yellow"),
                                            ("claim.assumption", "blue"), ("claim.prod", "orange")) for f in forms(k)}
# a cross-reference target: «anchor» of a section, a block, a table row, a finding; «{#id}» after a Markdown heading;
# a link to it — «[text](#id)» in any inline Markdown. Ids of the page itself (toc, s1, s1-1) are reserved.
NOT_TEXT = {"type", "anchor", "file", "id", "tag", "kind", "tone", "badge", "align", "level", "status", "line", "key",
            "mermaid", "lang", "width", "digits", "landscape"}  # not words for a reader: no marks and references checked there
ANCHOR = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")
RESERVED = re.compile(r"toc|s\d+(?:-\d+)*")
HEADING_ID = re.compile(r"\s*\{#([^}\s]*)\}\s*$")
# an image block: a local file inside the root (`--root`, default — the spec's folder), its type by content, size caps
IMAGES = {"png": ("image/png", (b"\x89PNG\r\n\x1a\n",)), "jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
          "webp": ("image/webp", (b"RIFF",))}
IMAGE_MAX, IMAGES_MAX = 3 * 1024 * 1024, 12 * 1024 * 1024  # bytes: one image, all images of a document
KINDS = ("bar", "line", "stacked")
ALIGNS = ("left", "right", "center")
# categorical order, fixed (a series keeps its color by position); text stays in ink colors
COLORS = ("#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948")
MUTED, INK, INK2, RULE = "#9ec5f4", "#0b0b0b", "#52514e", "#d9d8d3"
LABELS = {
    "ru": {"date": "Дата", "state": "Проверенное состояние", "no_chart": "график не построен: нет matplotlib",
           "no_pdf": "PDF не собран: нет Chrome/Chromium — укажите путь в {env} или установите Chrome/Chromium",
           "pdf_failed": "PDF не собран: браузер завершился с ошибкой", "level": "Уровень", "tag": "Тег",
           "what": "Что", "where": "Где", "suppressed": "исключено", "findings": "Находок", "none": "Находок нет",
           "median": "медиана", "no_mmdc": "диаграмма не отрисована — нет mmdc (mermaid-cli)",
           "mmdc_failed": "диаграмма не отрисована — mmdc завершился с ошибкой", "recipients": "Получатели",
           "no_image": "изображение не показано: {why}", "contents": "Содержание",
           "back": "↑ Содержание"},
    "en": {"date": "Date", "state": "Checked state", "no_chart": "chart not built: no matplotlib",
           "no_pdf": "PDF not built: no Chrome/Chromium — set the path in {env} or install Chrome/Chromium",
           "pdf_failed": "PDF not built: the browser failed", "level": "Level", "tag": "Tag", "what": "What",
           "where": "Where", "suppressed": "suppressed", "findings": "Findings", "none": "No findings",
           "median": "median", "no_mmdc": "diagram not rendered — mmdc not found (mermaid-cli)",
           "mmdc_failed": "diagram not rendered — mmdc failed", "recipients": "Recipients",
           "no_image": "image not shown: {why}", "contents": "Contents", "back": "↑ Contents"},
}

SCHEMA = """Spec (JSON):
{"title": str (required), "subtitle": str, "date": str, "state": str (the checked state: commit, data as of),
 "lang": "ru" | "en" (labels; default "ru"), "stamp": str (a classification mark in the header and the page margin,
 e.g. «Конфиденциально»), "recipients": [str] (who receives the document — under the stamp),
 "report": bool (true — a spec of a report: «How obtained» in the first part; set by `from-md`), "source": str (the
 Markdown file `from-md` built it from),
 "sections": [{"title": str, "landscape": bool (its pages — A4 landscape, for wide tables), "anchor": id,
               "blocks": [block, …]}, …] (required)}
Required: a section «Unverified and inexact» (a top section titled so, or a `#` heading of a text block; nothing — «—»);
  a mark [unverified]/[estimate]/[assumption]/[depends on prod] only inside it (a badge of the built-in "claim"
  dictionary; "level" and "claim" are not names for "badges"); no task-internal references (R<n>, AC<n>, T<n>, B-<n>,
  {TASKS}/, a path .md/.sh/.py without :line — allowed in a "Where" column) outside "Sources"/"Appendix"
Cross-references: "anchor": id (letters, digits, _ and -; starts with a letter; unique) on a section, any block, a
  table row ({"anchor": id, "cells": [...]}), a finding; a Markdown heading «## Title {#id}»; a link — «[text](#id)» in
  any inline Markdown; a link to a missing anchor — a warning at build, the text stays without a link
Blocks ("type" required; any block may have "anchor"):
  text      {"md": str} — headings #…### (and «{#id}» after one), paragraphs, lists -/1., **bold**, *italic*, `code`,
            ```code```, tables |a|b|, links [t](https://…) or [t](#id) (a file path [t](../a.md) — printed as «t (path)»), > quote; HTML is escaped
  table     {"columns": [str | {"title", "align": left|right|center, "digits": int, "width": 1…100 (% of the
            table), "badge": "level" | <a name of "badges">}], "rows": [[…] | {"anchor": id, "cells": […]}, …], "caption": str, "note": str} — full width; no
            "width" given — by the text (a column gets its longest word, long text the rest); a numeric column
            is right-aligned unless "align" says otherwise; "badge": "level" — [SECURITY]/[ERROR]/[WARNING]/[INFO]
            as coloured pills, a name of the spec's "badges" — its word as a dot of its colour and the word; a cell
            equal to a level is a pill in any column
  chart     {"kind": bar|line|stacked, "x": [labels], "series": [{"name", "values": [numbers]}], "title": str,
            "y_label": str, "ref": [{"value": number | "median", "label": str}], "highlight": label of x (bar),
            "note": str} — values of each series match x; "median" — of the first series
  diagram   {"mermaid": str (the diagram text, no fence), "title": str, "note": str} — an SVG by `mmdc` (mermaid-cli);
            no mmdc — the text as code and the line «diagram not rendered»
  findings  {"items": [finding, …]} or {"file": "<path>.jsonl" (from the spec's folder)} — the schema of
            tools/findings/findings.py: level, tag, what, file, line, status, "anchor"; sorted by level, then file
            and line
  kv        {"items": [[key, value], …] | {key: value}, "caption": str}
  stats     {"items": [{"label": str, "value": str | number, "tone": security|error|warning|info|good|neutral,
            "note": str}, …], "caption": str} — big number tiles (the card of the first page)
  image     {"file": str (from the spec's folder), "caption": str, "alt": str} — a PNG, JPEG or WebP by content, inside
            the root (`build --root`, default — the spec's folder), not a symbolic link, up to 3 MB (12 MB all images),
            embedded as a data URI; otherwise the line «image not shown» with the reason
  pagebreak {}"""


# ---------- spec check ----------

def num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check(spec, labels: set[str] | None = None, folder: Path | None = None) -> list[str]:
    """Spec errors, each `<path>: what is wrong`; [] — fine. `labels` — of the task folder holding the spec
    (`claims.task_labels`), `folder` — that folder (`claims.task_folder`)."""
    if not isinstance(spec, dict):
        return ["spec: a JSON object expected"]
    err = []
    if not isinstance(spec.get("title"), str) or not spec["title"].strip():
        err.append("title: a non-empty string expected")
    for k in ("subtitle", "date", "state", "stamp", "running"):
        if k in spec and not isinstance(spec[k], str):
            err.append(f"{k}: a string expected")
    if "report" in spec and not isinstance(spec["report"], bool):
        err.append("report: true or false expected")
    if "source" in spec and (not isinstance(spec["source"], str) or not spec["source"].strip()):
        err.append("source: a non-empty string expected (the Markdown file the spec is built from)")
    rec = spec.get("recipients")
    if rec is not None and (not isinstance(rec, list) or not all(isinstance(x, str) for x in rec)):
        err.append("recipients: a list of strings expected")
    if spec.get("lang", "ru") not in LABELS:
        err.append(f"lang: one of {', '.join(LABELS)}")
    sections = spec.get("sections")
    if not isinstance(sections, list) or not sections:
        return err + ["sections: a non-empty list expected"]
    badges = spec.get("badges", {})
    if not isinstance(badges, dict) or not all(
            isinstance(n, str) and n not in ("level", "claim") and isinstance(d, dict) and d
            and all(isinstance(w, str) and w.strip() and c in MARKS for w, c in d.items()) for n, d in badges.items()):
        err.append(f"badges: {{name: {{word: colour}}}}, a colour — one of {', '.join(MARKS)}; the names «level» and «claim» are built in")
        badges = {}
    seen: set = set()
    for i, s in enumerate(sections):
        p = f"sections[{i}]"
        if not isinstance(s, dict):
            err.append(f"{p}: an object expected")
            continue
        err += check_anchor(s, p, seen)
        if "title" in s and not isinstance(s["title"], str):
            err.append(f"{p}.title: a string expected")
        if "landscape" in s and not isinstance(s["landscape"], bool):
            err.append(f"{p}.landscape: true or false expected")
        if not isinstance(s.get("blocks"), list):
            err.append(f"{p}.blocks: a list expected")
            continue
        for j, b in enumerate(s["blocks"]):
            err += check_block(b, f"{p}.blocks[{j}]", badges)
            err += anchors_in(b, f"{p}.blocks[{j}]", seen)
    return err + claim_problems(spec, labels, folder)


def _fields(v, path: str):
    """The free-text strings of a spec value with their path; ids, kinds, file names and diagram code are not text."""
    if isinstance(v, str):
        yield path, v
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from _fields(x, f"{path}[{i}]")
    elif isinstance(v, dict):
        for k, x in v.items():
            if k not in NOT_TEXT:
                yield from _fields(x, f"{path}.{k}")


def where_columns(b) -> set[int]:
    """The indexes of a table block's «Where» columns (`claims.is_where`): a code path without a line is allowed there."""
    cols = b.get("columns") if isinstance(b, dict) and b.get("type") == "table" else None
    return {k for k, c in enumerate(cols if isinstance(cols, list) else [])
            if isinstance(t := c.get("title") if isinstance(c, dict) else c, str) and claims.is_where(t)}


def card_lines(s: dict) -> list[str]:
    """The lines of a part as a reader sees them: `text` — its Markdown; `kv` — the caption and `- key: value` per item."""
    out: list[str] = []
    for b in s.get("blocks") if isinstance(s.get("blocks"), list) else []:
        if not isinstance(b, dict):
            continue
        if b.get("type") == "text" and isinstance(b.get("md"), str):
            out += b["md"].splitlines()
        elif b.get("type") == "kv":
            if isinstance(b.get("caption"), str):
                out.append(b["caption"])
            items = b.get("items")
            for it in items.items() if isinstance(items, dict) else items if isinstance(items, list) else ():
                if isinstance(it, (list, tuple)) and len(it) == 2:
                    out.append(f"- {it[0]}: {it[1]}")
    return out


def titles(b: dict) -> list[str]:
    cols = b.get("columns") if isinstance(b.get("columns"), list) else []
    return [str(c.get("title", "") if isinstance(c, dict) else c) for c in cols]


def form_problems(spec: dict, top: int | None) -> list[str]:
    """The form of a report (`claims.how_problems`, `claims.is_conditional`, `claims.row_problems`, `claims.form_problems`):
    «How obtained» in the first part of a report spec; a conditional conclusion — only in the section «Unverified and
    inexact»; a «Confirmation» cell — a status of the dictionary. `top` — the index of the top section so titled."""
    out: list[str] = []
    if spec.get("report") is True and isinstance(spec["sections"][0], dict):
        out += claims.how_problems(card_lines(spec["sections"][0]), "sections[0]")
    for i, s in enumerate(spec["sections"]):
        if not isinstance(s, dict):
            continue
        opened = i == top  # inside the section «Unverified and inexact» at this block
        for j, b in enumerate(s.get("blocks") if isinstance(s.get("blocks"), list) else []):
            p = f"sections[{i}].blocks[{j}]"
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text" and isinstance(b.get("md"), str):
                out += claims.form_problems(b["md"], p, inside=opened)
                lines = b["md"].splitlines() or [""]
                if span := claims.section_span(lines):
                    opened = i == top or span[1] >= len(lines)
            elif b.get("type") == "table" and isinstance(b.get("rows"), list):
                head = titles(b)
                if not claims.is_conditional(head):  # the audit findings table holds «—» in «Confirmation» for non-[SECURITY]
                    continue
                if not opened:
                    out.append(f"{p}: a conditional conclusion outside the section «{en('claim.section')}»")
                for k, r in enumerate(b["rows"]):
                    row = r.get("cells") if isinstance(r, dict) else r
                    if isinstance(row, list):
                        out += claims.row_problems(head, ["" if c is None else str(c) for c in row], f"{p}.rows[{k}]")
    return out


def claim_problems(spec: dict, labels: set[str] | None = None, folder: Path | None = None) -> list[str]:
    """The section of unchecked and inexact statements (`core/principles.md#checked-only`): it must exist (a top section
    titled so, or a heading in a text block); a mark `[estimate]`… outside it, a task-internal reference outside it — errors
    with the block path. A spec is a document for people: `tools/guard/claims.py` is the one reader of the section."""
    top = next((i for i, s in enumerate(spec["sections"]) if isinstance(s, dict) and isinstance(s.get("title"), str)
                and claims.is_section_line("## " + s["title"].strip())), None)
    rows = []  # (path, line, kind: plain | title | md, in the section or a code block?)
    for k in ("title", "subtitle", "state", "stamp"):
        if isinstance(spec.get(k), str):
            rows.append((k, spec[k], "plain", False))
    inside = top is not None
    for i, s in enumerate(spec["sections"]):
        if not isinstance(s, dict):
            continue
        if isinstance(s.get("title"), str):
            rows.append((f"sections[{i}].title", "## " + s["title"], "title", i == top))
        for j, b in enumerate(s.get("blocks") if isinstance(s.get("blocks"), list) else []):
            where = where_columns(b)
            for path, text in _fields(b, f"sections[{i}].blocks[{j}]") if isinstance(b, dict) else ():
                if (c := re.search(r"\.rows\[\d+\](?:\.cells)?\[(\d+)\]$", path)) and int(c.group(1)) in where:
                    text = claims.where_cell(text, folder)
                md = isinstance(b, dict) and b.get("type") == "text" and path.endswith(".md")
                lines = text.splitlines() or [""]
                span = claims.section_span(lines) if md else None
                if span and not inside:
                    inside, top = True, -1
                fence = claims.fenced(lines) if md else [False] * len(lines)
                for n, line in enumerate(lines):
                    rows.append((path, line, "md" if md else "plain",
                                 fence[n] or i == top or bool(span and span[0] <= n < span[1])))
    out: list[str] = []
    if not inside:
        out.append(f"sections: no section «{en('claim.section')}» (a top section or a `#` heading of a text block; "
                   "nothing — one line «—»)")
    else:
        stray = [(p, m.group(0)) for p, line, _, ok in rows if not ok for m in claims.MARK.finditer(line)]
        out += [f"{p}: mark {m} outside the section «{en('claim.section')}» — move the item into it"
                for p, m in stray[:claims.SHOW]]
        if len(stray) > claims.SHOW:
            out.append(f"spec: … and {len(stray) - claims.SHOW} more marks outside the section")
    doc, origin = [], []
    for p, line, kind, ok in rows:
        if ok:
            continue
        if kind == "md":  # a heading of a text block is two levels under the section title (`#` -> `###`)
            line = re.sub(r"^(\s*)(#{1,4})(?=\s)", r"\1##\2", line)
        doc.append(line if kind != "plain" else "· " + line)
        origin.append(p)
    for f in claims.self_contained("\n".join(doc), "doc", labels, folder=folder):
        m = re.match(r"doc:(\d+): (.*)$", f)
        out.append(f"{origin[int(m.group(1)) - 1]}: {m.group(2)}" if m else f.replace("doc:", "spec:", 1))
    return out + form_problems(spec, top)


def check_anchor(obj, p: str, seen: set) -> list[str]:
    """An «anchor» of a section, block, row or finding: the id form, not reserved, unique in the spec."""
    if not isinstance(obj, dict) or "anchor" not in obj:
        return []
    return check_id(obj["anchor"], f"{p}.anchor", seen)


def check_id(a, p: str, seen: set) -> list[str]:
    if not isinstance(a, str) or not ANCHOR.fullmatch(a):
        return [f"{p}: an id expected — a letter, then letters, digits, _ or - (up to 64)"]
    if RESERVED.fullmatch(a):
        return [f"{p}: «{a}» is reserved by the page (toc, s<N>, s<N>-<M>)"]
    if a in seen:
        return [f"{p}: «{a}» is used twice"]
    seen.add(a)
    return []


def anchors_in(b, p: str, seen: set) -> list[str]:
    """Anchors of a block: its own, its table rows', its findings', its Markdown headings' «{#id}»."""
    if not isinstance(b, dict):
        return []
    err = check_anchor(b, p, seen)
    for k, r in enumerate(b.get("rows") or [] if b.get("type") == "table" else []):
        err += check_anchor(r, f"{p}.rows[{k}]", seen)
    for k, f in enumerate(b.get("items") or [] if b.get("type") == "findings" else []):
        err += check_anchor(f, f"{p}.items[{k}]", seen)
    if b.get("type") == "text" and isinstance(b.get("md"), str):
        for line in b["md"].split("\n"):
            m = re.match(r"^#{1,3}\s+.*?" + HEADING_ID.pattern, line)
            if m:
                err += check_id(m.group(1), f"{p}: heading {{#{m.group(1)}}}", seen)
    return err


def check_block(b, p: str, badges: dict | None = None) -> list[str]:
    badges = badges or {}
    if not isinstance(b, dict) or b.get("type") not in BLOCKS:
        return [f"{p}: type — one of {', '.join(BLOCKS)}"]
    t, err = b["type"], []
    p = f"{p} ({t})"
    if t == "text" and not isinstance(b.get("md"), str):
        err.append(f"{p}: md — a string expected")
    elif t == "table":
        cols = b.get("columns")
        if not isinstance(cols, list) or not cols:
            return [f"{p}: columns — a non-empty list expected"]
        for k, c in enumerate(cols):
            if isinstance(c, dict):
                if not isinstance(c.get("title"), str):
                    err.append(f"{p}: columns[{k}].title — a string expected")
                if c.get("align", "left") not in ALIGNS:
                    err.append(f"{p}: columns[{k}].align — one of {', '.join(ALIGNS)}")
                if "digits" in c and not (isinstance(c["digits"], int) and 0 <= c["digits"] <= 6):
                    err.append(f"{p}: columns[{k}].digits — an integer 0…6")
                if "width" in c and not (num(c["width"]) and 0 < c["width"] <= 100):
                    err.append(f"{p}: columns[{k}].width — a number 1…100 (% of the table)")
                if "badge" in c and c["badge"] != "level" and c["badge"] not in badges:
                    err.append(f"{p}: columns[{k}].badge — \"level\" or a name of «badges» ({', '.join(badges) or 'none given'})")
            elif not isinstance(c, str):
                err.append(f"{p}: columns[{k}] — a string or {{title, align, digits, width, badge}}")
        rows = b.get("rows")
        if not isinstance(rows, list):
            err.append(f"{p}: rows — a list expected")
        else:
            for k, r in enumerate(rows):
                r = r.get("cells") if isinstance(r, dict) else r
                if not isinstance(r, list) or len(r) != len(cols):
                    err.append(f"{p}: rows[{k}] — a list of {len(cols)} cells (or {{anchor, cells}}) expected")
                    continue
                for c, v in zip(cols, r):
                    words = badges.get(c.get("badge")) if isinstance(c, dict) else None
                    if words and str(v or "").strip() and mark(v, words) is None:
                        err.append(f"{p}: rows[{k}]: «{v}» — not a word of badge «{c['badge']}» ({', '.join(words)})")
    elif t == "chart":
        if b.get("kind") not in KINDS:
            err.append(f"{p}: kind — one of {', '.join(KINDS)}")
        x, series = b.get("x"), b.get("series")
        if not isinstance(x, list) or not x:
            return err + [f"{p}: x — a non-empty list of labels expected"]
        if not isinstance(series, list) or not series:
            return err + [f"{p}: series — a non-empty list expected"]
        for k, s in enumerate(series):
            vals = s.get("values") if isinstance(s, dict) else None
            if not isinstance(vals, list) or not all(num(v) or v is None for v in vals):
                err.append(f"{p}: series[{k}].values — a list of numbers expected")
            elif len(vals) != len(x):
                err.append(f"{p}: series[{k}].values — {len(vals)} values, x has {len(x)}")
        if len(series) > len(COLORS):
            err.append(f"{p}: series — at most {len(COLORS)}; fold the rest into «other»")
        for k, r in enumerate(b.get("ref") or []):
            if not isinstance(r, dict) or not (num(r.get("value")) or r.get("value") == "median"):
                err.append(f"{p}: ref[{k}].value — a number or \"median\"")
        if "highlight" in b and b["highlight"] not in x:
            err.append(f"{p}: highlight — a label of x")
    elif t == "diagram":
        if not isinstance(b.get("mermaid"), str) or not b["mermaid"].strip():
            err.append(f"{p}: mermaid — a non-empty string expected")
    elif t == "findings":
        items = b.get("items")
        if items is None and not isinstance(b.get("file"), str):
            err.append(f"{p}: items (a list) or file (a .jsonl path) expected")
        elif items is not None:
            if not isinstance(items, list):
                err.append(f"{p}: items — a list expected")
            else:
                for k, f in enumerate(items):
                    if not isinstance(f, dict) or f.get("level") not in LEVELS or not f.get("what"):
                        err.append(f"{p}: items[{k}] — a finding with level ({', '.join(LEVELS)}) and what")
    elif t == "image":
        if not isinstance(b.get("file"), str) or not b["file"].strip():
            err.append(f"{p}: file — a non-empty string expected")
        for k in ("caption", "alt"):
            if k in b and not isinstance(b[k], str):
                err.append(f"{p}: {k} — a string expected")
    elif t == "stats":
        items = b.get("items")
        if not isinstance(items, list) or not items:
            return [f"{p}: items — a non-empty list expected"]
        for k, it in enumerate(items):
            if not isinstance(it, dict) or not isinstance(it.get("label"), str) or \
                    not (isinstance(it.get("value"), str) or num(it.get("value"))):
                err.append(f"{p}: items[{k}] — {{label: str, value: str | number}} expected")
            elif it.get("tone", "neutral") not in TONES:
                err.append(f"{p}: items[{k}].tone — one of {', '.join(TONES)}")
    elif t == "kv":
        items = b.get("items")
        if isinstance(items, list):
            for k, it in enumerate(items):
                if not isinstance(it, list) or len(it) != 2:
                    err.append(f"{p}: items[{k}] — a pair [key, value] expected")
        elif not isinstance(items, dict):
            err.append(f"{p}: items — a list of pairs or an object expected")
    return err


# ---------- masking ----------

def mask_all(value, counter: list):
    """Every string (keys too) through `redact`."""
    if isinstance(value, str):
        text, n = redact(value)
        counter[0] += n
        return text
    if isinstance(value, list):
        return [mask_all(v, counter) for v in value]
    if isinstance(value, dict):
        return {mask_all(k, counter): mask_all(v, counter) for k, v in value.items()}
    return value


# ---------- Markdown subset ----------

INLINE_CODE = re.compile(r"`([^`]+)`")
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
SAFE_URL = re.compile(r"(?i)^(?:https?://|mailto:|#)")


def inline(text: str) -> str:
    """Inline Markdown → HTML; the text is escaped first, code spans and links are kept out of bold/italic."""
    kept, text = [], text.replace("\x00", "")

    def keep(rendered: str) -> str:
        kept.append(rendered)
        return f"\x00{len(kept) - 1}\x00"
    text = INLINE_CODE.sub(lambda m: keep(f"<code>{html.escape(m.group(1), quote=False)}</code>"), text)
    text = LINK.sub(lambda m: keep(f'<a href="{html.escape(m.group(2))}">{html.escape(m.group(1), quote=False)}</a>'
                                   if SAFE_URL.match(m.group(2)) else  # a file path: no link in a PDF — the text and the path
                                   f'{html.escape(m.group(1), quote=False)} (<code>{html.escape(m.group(2), quote=False)}</code>)'),
                    text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: f"<strong>{m.group(1) or m.group(2)}</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])|(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])",
                  lambda m: f"<em>{m.group(1) or m.group(2)}</em>", text)
    text = LEVEL_WORD.sub(lambda m: pill(m.group(1)), text)
    text = claims.MARK.sub(lambda m: claim_badge(m.group(1)), text)
    return re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], text)


LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


def cells(line: str) -> list[str]:
    """The cells of a table row (`claims.cells`, GFM: `\\|` is text), trimmed, `\\|` → `|` as the reader sees it."""
    return [c.strip().replace("\\|", "|") for c in claims.cells(line)]


def markdown(md: str) -> str:
    """The Markdown subset (see SCHEMA) → HTML. `#` → h3: h1 is the document title, h2 — a section."""
    lines, out, i = md.replace("\r\n", "\n").split("\n"), [], 0
    para: list[str] = []

    def flush():
        if para:
            rows, cur = [], []  # a line ending in two spaces ends its row: a hard break on the page
            for x in para:
                cur.append(x.strip())
                if x.endswith("  "):
                    rows.append(cur)
                    cur = []
            rows += [cur] if cur else []
            out.append("<p>" + "<br>".join(inline(" ".join(r)) for r in rows) + "</p>")
            para.clear()
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            flush()
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j]), quote=False) + "</code></pre>")
            i = j + 1
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", line)
        if m:
            flush()
            n, text = len(m.group(1)) + 2, m.group(2)
            hid = HEADING_ID.search(text)
            attr = ""
            if hid and ANCHOR.fullmatch(hid.group(1)):
                text, attr = text[:hid.start()], f' id="{hid.group(1)}"'
            out.append(f"<h{n}{attr}>{inline(text.strip())}</h{n}>")
            i += 1
            continue
        if "|" in line and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]):
            flush()
            head, aligns = cells(line), []
            for c in cells(lines[i + 1]):
                aligns.append("center" if c.startswith(":") and c.endswith(":") else "num" if c.endswith(":") else "")
            j, rows = i + 2, []
            while j < len(lines) and "|" in lines[j] and lines[j].strip():
                rows.append(cells(lines[j]))
                j += 1

            def cls(k):
                return f' class="{aligns[k]}"' if k < len(aligns) and aligns[k] else ""
            out.append("<table><thead><tr>" + "".join(f"<th{cls(k)}>{inline(c)}</th>" for k, c in enumerate(head))
                       + "</tr></thead><tbody>" + "".join(
                           "<tr>" + "".join(f"<td{cls(k)}>{inline(c)}</td>" for k, c in enumerate(r[:len(head)]))
                           + "</tr>" for r in rows) + "</tbody></table>")
            i = j
            continue
        if LIST_ITEM.match(line):
            flush()
            i = md_list(lines, i, out)
            continue
        if line.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i][1:].strip())
                i += 1
            out.append("<blockquote>" + inline(" ".join(quote)) + "</blockquote>")
            continue
        if not line.strip():
            flush()
        else:
            para.append(line)
        i += 1
    flush()
    return "\n".join(out)


def md_list(lines: list[str], i: int, out: list[str]) -> int:
    """A list from line i (nested by indent, an indented line continues the item); returns the next line index."""
    items: list[list] = []  # [indent, tag, text]
    while i < len(lines):
        m = LIST_ITEM.match(lines[i])
        if m:
            items.append([len(m.group(1).expandtabs(4)), "ol" if m.group(2)[0].isdigit() else "ul", m.group(3)])
        elif items and lines[i].startswith("  ") and lines[i].strip():
            items[-1][2] += " " + lines[i].strip()
        else:
            break
        i += 1
    out.append(nest(items))
    return i


def nest(items: list[list]) -> str:
    tag, res, k = items[0][1], "", 0
    while k < len(items):
        j = k + 1
        while j < len(items) and items[j][0] > items[k][0]:
            j += 1
        res += f"<li>{inline(items[k][2])}{nest(items[k + 1:j]) if j > k + 1 else ''}</li>"
        k = j
    return f"<{tag}>{res}</{tag}>"


# ---------- blocks ----------

def esc(v) -> str:
    return html.escape("" if v is None else str(v))


def soft(v) -> str:
    """A table cell escaped, with break points after «/» and «.» of paths: cells wrap at words (CSS), a long path — at its
    separators, not inside a word like «[SECURITY]»."""
    return re.sub(r"(?<=[/.])(?=\w)", "<wbr>", esc(v))


def soft_md(v) -> str:
    """A text table cell: inline Markdown (`code`, **bold**, a level as a pill; an agent's «<br>» — a line break), break
    points after «/» and «.» outside the tags."""
    html_ = inline(str(v)).replace("&lt;br&gt;", "<br>").replace("&lt;br/&gt;", "<br>")
    return "".join(x if x.startswith("<") else re.sub(r"(?<=[/.])(?=\w)", "<wbr>", x)
                   for x in re.split(r"(<[^>]+>)", html_))


def claim_badge(form: str) -> str:
    """A claim mark `[estimate]`… as a badge of the built-in dictionary: a coloured dot and the word."""
    return f'<span class="mark mark-{CLAIM_MARKS[form.casefold()]}"><span class="dot"></span>{form}</span>'


def pill(level: str) -> str:
    """A level word as a coloured pill (`[SECURITY]` → «SECURITY»)."""
    return f'<span class="pill pill-{level.lower()}">{level}</span>'


def mark(v, words: dict) -> str | None:
    """The colour of a cell word in a badge dictionary (case and «ё» ignored); None — not a word of it."""
    key = str(v or "").strip().lower().replace("ё", "е")
    return next((c for w, c in words.items() if w.strip().lower().replace("ё", "е") == key), None)


def badge(v, kind: str | None, badges: dict | None = None) -> str | None:
    """A table cell as a badge: a level ([SECURITY]…) — in any column; a word of the column's dictionary (spec
    «badges») — a coloured dot and the word, readable in grey print; None — a plain cell."""
    text = "" if v is None else str(v).strip()
    m = LEVEL_WORD.fullmatch(text)
    if m and kind in (None, "level"):
        return pill(m.group(1))
    tone = mark(text, (badges or {}).get(kind) or {}) if kind and kind != "level" and text else None
    if tone:
        return f'<span class="mark mark-{tone}"><span class="dot"></span>{esc(text)}</span>'
    return None


def fmt(v, digits=None) -> str:
    if num(v):
        if digits is not None:
            return f"{v:,.{digits}f}".replace(",", " ")
        if isinstance(v, int) or float(v).is_integer():
            return f"{int(v):,}".replace(",", " ") if abs(v) >= 10000 else str(int(v))
        return f"{v:g}"
    return "" if v is None else str(v)


CHARS = {False: 100, True: 150}  # table text characters across the page: portrait, landscape (8.5 pt, A4)


def plain_len(v) -> tuple[int, int]:
    """(the length of a cell's text without Markdown and tags, its longest unbreakable word: paths break after «/»
    and «.»)."""
    text = re.sub(r"<[^>]+>|[`*]", "", fmt(v))
    words = re.split(r"[\s/.]+", text)
    return len(text), max((len(w) for w in words), default=0)


def auto_widths(cols: list[dict], rows: list, landscape: bool) -> list[float]:
    """Column widths in % when none is given: each column gets its longest word (and its header's longest word —
    uppercase, wider), the rest of the line goes to the columns with longer text by how much longer: a table always fits
    the page, short columns stay narrow, long text gets the room."""
    page = CHARS[landscape]
    need, extra = [], []
    for k, c in enumerate(cols):
        lens = [plain_len(r[k]) for r in rows] or [(0, 0)]
        avg = min(sum(n for n, _ in lens) / len(lens), 120)
        head = max((len(w) for w in str(c["title"]).split()), default=0) * 1.2
        n = max(3.0, min(max(w for _, w in lens), 26) + 1.5, min(head, 20) + 1.5)
        need.append(n)
        extra.append(max(avg - n, 0.0))
    room = page - sum(need)
    if room > 0 and sum(extra):
        width = [n + e * min(room / sum(extra), 1.0) for n, e in zip(need, extra)]
    else:
        width = need
    total = sum(width)
    return [round(w * 100 / total, 1) for w in width]


def row_id(obj) -> str:
    """` id="…"` of a row or block with an «anchor»."""
    a = obj.get("anchor") if isinstance(obj, dict) else None
    return f' id="{esc(a)}"' if a else ""


def table(b: dict, landscape: bool = False, badges: dict | None = None) -> str:
    cols = [c if isinstance(c, dict) else {"title": c} for c in b["columns"]]
    given_rows = b.get("rows") or []
    rows = [r["cells"] if isinstance(r, dict) else r for r in given_rows]
    classes = []
    for k, c in enumerate(cols):
        align = c.get("align")
        if align is None:
            vals = [r[k] for r in rows if r[k] not in (None, "")]
            align = "right" if vals and all(num(v) for v in vals) else "left"
        classes.append({"right": ' class="num"', "center": ' class="center"'}.get(align, ""))
    given = [c["width"] if num(c.get("width")) else None for c in cols]
    if not any(given):
        given = auto_widths(cols, rows, landscape)
    width = [f' style="width:{w:g}%"' if w else "" for w in given]
    head = "".join(f"<th{classes[k]}{width[k]}>{esc(c['title'])}</th>" for k, c in enumerate(cols))

    def cell(k: int, v) -> str:
        got = badge(v, cols[k].get("badge"), badges)
        text = soft(fmt(v, cols[k].get("digits"))) if num(v) else soft_md(fmt(v))
        return f"<td{classes[k]}>{got if got is not None else text}</td>"
    body = "".join(f"<tr{row_id(g)}>" + "".join(cell(k, v) for k, v in enumerate(r)) + "</tr>"
                   for g, r in zip(given_rows, rows))
    return (caption(b) + f'<table class="fixed">'
            f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>" + note(b))


def caption(b: dict) -> str:
    return f'<p class="caption">{esc(b["caption"])}</p>' if b.get("caption") else ""


def note(b: dict) -> str:
    return f'<p class="note">{inline(b["note"])}</p>' if b.get("note") else ""


def image_data(file: str, base: Path, root: Path, used: list) -> tuple[str, str]:
    """(data URI, "") of an image block's file, or ("", why not): inside `root` (the path normalized, `..` counted), no
    symbolic link from the root to the file, a PNG, JPEG or WebP by its first bytes, up to IMAGE_MAX bytes and IMAGES_MAX for the document (`used` — [bytes])."""
    try:
        top = root.resolve()
        lexical = Path(os.path.normpath(base.resolve() / file))
    except (OSError, RuntimeError):
        return "", "not resolved"
    if top != lexical and top not in lexical.parents:
        return "", "outside the document root"
    q = lexical
    while q != top:  # a link anywhere between the root and the file
        if q.is_symlink():
            return "", "a symbolic link"
        q = q.parent
    real = lexical
    if not real.is_file():
        return "", "no such file"
    size = real.stat().st_size
    if size > IMAGE_MAX:
        return "", f"over {IMAGE_MAX // (1024 * 1024)} MB"
    if used[0] + size > IMAGES_MAX:
        return "", f"over {IMAGES_MAX // (1024 * 1024)} MB of images in the document"
    data = real.read_bytes()
    kind = next((m for m, (_, sigs) in IMAGES.items() if any(data.startswith(s) for s in sigs)
                 and (m != "webp" or data[8:12] == b"WEBP")), None)
    if not kind:
        return "", "not a PNG, JPEG or WebP"
    used[0] += size
    return f"data:{IMAGES[kind][0]};base64,{base64.b64encode(data).decode('ascii')}", ""


def image(b: dict, base: Path, root: Path, used: list, lab: dict) -> str:
    uri, why = image_data(b["file"], base, root, used)
    cap = f'<figcaption class="caption">{esc(b["caption"])}</figcaption>' if b.get("caption") else ""
    if not uri:
        return f'<p class="note">{esc(lab["no_image"].format(why=why))} — {esc(b["file"])}</p>'
    return f'<figure class="image"><img src="{uri}" alt="{esc(b.get("alt") or b.get("caption") or "")}">{cap}</figure>'


def kv(b: dict) -> str:
    items = b["items"].items() if isinstance(b["items"], dict) else b["items"]
    return caption(b) + '<dl class="kv">' + "".join(f"<dt>{esc(k)}</dt><dd>{inline(fmt(v))}</dd>" for k, v in items) + "</dl>"


def stats(b: dict) -> str:
    """Big number tiles: the label, the value, a tone colour, a small note."""
    tiles = "".join(f'<div class="tile tone-{it.get("tone", "neutral")}"><div class="value">{esc(fmt(it["value"]))}</div>'
                    f'<div class="label">{esc(it["label"])}</div>'
                    + (f'<div class="tnote">{inline(it["note"])}</div>' if it.get("note") else "") + "</div>"
                    for it in b["items"])
    return caption(b) + f'<div class="stats">{tiles}</div>'



def findings_block(b: dict, base: Path, lab: dict, counter: list) -> str:
    items = b.get("items")
    if items is None:
        from findings import read  # noqa: PLC0415
        items = mask_all(read(base / b["file"]), counter)
    order = {lv: k for k, lv in enumerate(LEVELS)}
    items = sorted(items, key=lambda f: (order.get(f.get("level"), len(LEVELS)), f.get("file") or "", f.get("line") or 0))
    counts = [f"{lv.strip('[]')} {sum(1 for f in items if f.get('level') == lv)}" for lv in LEVELS
              if any(f.get("level") == lv for f in items)]
    if not items:
        return caption(b) + f'<p class="counts">{lab["none"]}</p>'
    rows = []
    for f in items:
        lv = f.get("level", "")
        where = f.get("file") or f.get("key") or ""
        if f.get("file") and f.get("line"):
            where += f":{f['line']}"
        off = f.get("status") == "suppressed"
        what = esc(f.get("what")) + (f' <em>({lab["suppressed"]})</em>' if off else "")
        rows.append(f'<tr{row_id(f)}{" class=suppressed" if off else ""}><td><span class="level level-{lv.strip("[]").lower()}">'
                    f'{esc(lv.strip("[]"))}</span></td><td><code>{esc(f.get("tag"))}</code></td><td>{what}</td>'
                    f'<td class="where">{soft(where)}</td></tr>')
    return (caption(b) + f'<div class="findings"><p class="counts">{lab["findings"]}: {len(items)} — '
            f'{esc(", ".join(counts))}</p><table class="fixed"><thead><tr><th style="width:11%">{lab["level"]}</th>'
            f'<th style="width:20%">{lab["tag"]}</th><th>{lab["what"]}</th><th style="width:24%">{lab["where"]}</th>'
            f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def chart(b: dict, idx: int, lab: dict) -> str:
    title = f'<p class="caption">{esc(b["title"])}</p>' if b.get("title") else ""
    try:
        svg = chart_svg(b, idx, lab)
    except ImportError:
        return f'<figure class="chart">{title}<p class="nochart">{esc(lab["no_chart"])}</p>{note(b)}</figure>'
    return f'<figure class="chart">{title}{svg}{note(b)}</figure>'


def chart_svg(b: dict, idx: int, lab: dict) -> str:
    """matplotlib → SVG text (text kept as text: the page fonts render Cyrillic); ImportError — no matplotlib."""
    import matplotlib  # noqa: PLC0415
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415
    rc = {"svg.fonttype": "none", "svg.hashsalt": f"doc-chart-{idx}", "font.family": "sans-serif",
          "font.size": 9, "axes.edgecolor": RULE, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
          "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.grid.axis": "y",
          "grid.color": RULE, "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False}
    with plt.rc_context(rc):
        fig, ax = plt.subplots(figsize=(7.0, 3.0))
        x, series, kind = [str(v) for v in b["x"]], b["series"], b["kind"]
        pos = list(range(len(x)))
        vals = [[v if v is not None else float("nan") for v in s["values"]] for s in series]
        if kind == "line":
            for k, s in enumerate(series):
                ax.plot(pos, vals[k], color=COLORS[k], linewidth=2, marker="o", markersize=4, label=s.get("name", ""))
        elif kind == "stacked":
            bottom = [0.0] * len(x)
            for k, s in enumerate(series):
                cur = [0.0 if v != v else v for v in vals[k]]
                ax.bar(pos, cur, bottom=bottom, color=COLORS[k], width=0.6, edgecolor="white", linewidth=1,
                       label=s.get("name", ""))
                bottom = [a + c for a, c in zip(bottom, cur)]
        else:
            n = len(series)
            width = 0.7 / n
            for k, s in enumerate(series):
                shift = [p - 0.35 + width * (k + 0.5) for p in pos]
                colors = [COLORS[k]] * len(x)
                if n == 1 and b.get("highlight") is not None:
                    colors = [COLORS[1] if lbl == str(b["highlight"]) else COLORS[0] for lbl in x]
                ax.bar(shift, vals[k], width=width * 0.92, color=colors, label=s.get("name", ""))
        for r in b.get("ref") or []:
            value = r["value"]
            if value == "median":
                clean = [v for v in vals[0] if v == v]
                value = statistics.median(clean) if clean else 0
            ax.axhline(value, color=INK2, linewidth=1.2, linestyle=(0, (4, 3)))
            ax.annotate(f'{r.get("label") or lab["median"]}: {fmt(round(value, 2))}', xy=(1, value),
                        xycoords=("axes fraction", "data"), xytext=(0, 3), textcoords="offset points",
                        ha="right", va="bottom", color=INK2, fontsize=8)
        ax.set_xticks(pos)
        ax.set_xticklabels(x, rotation=30 if max(len(v) for v in x) * len(x) > 70 else 0,
                           ha="right" if max(len(v) for v in x) * len(x) > 70 else "center")
        if b.get("y_label"):
            ax.set_ylabel(b["y_label"])
        if len(series) > 1:
            ax.legend(loc="upper left", bbox_to_anchor=(0, 1.15), ncol=min(len(series), 4), fontsize=8)
        fig.tight_layout()
        buf = io.StringIO()
        fig.savefig(buf, format="svg")
        plt.close(fig)
    svg = buf.getvalue()
    svg = svg[svg.find("<svg"):]  # no XML declaration or doctype inside HTML
    return re.sub(r'<svg([^>]*?) width="[^"]+" height="[^"]+"', r'<svg\1 role="img"', svg, count=1)


def diagram(b: dict, idx: int, lab: dict) -> str:
    title = f'<p class="caption">{esc(b["title"])}</p>' if b.get("title") else ""
    mmdc = shutil.which("mmdc")
    svg = mermaid_svg(mmdc, b["mermaid"], idx) if mmdc else ""
    if svg:
        return f'<figure class="chart diagram">{title}{svg}{note(b)}</figure>'
    line = lab["mmdc_failed"] if mmdc else lab["no_mmdc"]
    return (f'<figure class="chart diagram">{title}<p class="nochart">{esc(line)}</p><pre><code>'
            f'{html.escape(b["mermaid"], quote=False)}</code></pre>{note(b)}</figure>')


def mermaid_svg(mmdc: str, text: str, idx: int) -> str:
    """Mermaid → SVG by mermaid-cli (it prints in its own headless browser, locally); '' — it failed."""
    with tempfile.TemporaryDirectory(prefix="jdi-diagram-") as tmp:
        src, out = Path(tmp) / "in.mmd", Path(tmp) / "out.svg"
        src.write_text(text, encoding="utf-8")
        cmd = [mmdc, "-q", "-i", str(src), "-o", str(out), "-b", "transparent", "-I", f"diagram-{idx}"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:  # root in a container: Chrome refuses its sandbox
            (Path(tmp) / "p.json").write_text('{"args": ["--no-sandbox"]}', encoding="utf-8")
            cmd += ["-p", str(Path(tmp) / "p.json")]
        try:
            subprocess.run(cmd, capture_output=True, timeout=TIMEOUT, check=False)
            svg = out.read_text(encoding="utf-8", errors="replace") if out.is_file() else ""
        except (OSError, subprocess.TimeoutExpired):
            return ""
    return clean_svg(svg)


def clean_svg(svg: str) -> str:
    """An SVG made safe to inline: from `<svg`, no scripts, event handlers, links out (`javascript:`, `data:`, http),
    `@import`, embedded frames; the size — by the page."""
    start = svg.find("<svg")
    if start < 0:
        return ""
    svg = svg[start:]
    svg = re.sub(r"(?is)<script\b.*?</script\s*>|<script\b[^>]*>", "", svg)
    svg = re.sub(r"(?is)<(iframe|object|embed)\b.*?(?:</\1\s*>|/>)", "", svg)
    svg = re.sub(r"""(?i)\s+on[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""", "", svg)
    svg = re.sub(r"""(?i)\s+(?:xlink:)?href\s*=\s*(["'])\s*(?:javascript|data|https?|//)[^"']*\1""", "", svg)
    svg = re.sub(r"(?i)@import[^;]*;?", "", svg)
    return re.sub(r'<svg([^>]*?) width="[^"]+"', r'<svg\1 role="img"', svg, count=1)


# ---------- assembly ----------

def render(spec: dict, base: Path, root: Path | None = None, warn: list | None = None) -> tuple[str, int]:
    """Spec → HTML; (html, masked count). The spec is checked before; `root` — where image files may be (default —
    `base`, the spec's folder); `warn` gets the warnings (a link to a missing anchor)."""
    counter, used = [0], [0]
    root = root or base
    spec = mask_all(spec, counter)
    lab = LABELS[spec.get("lang", "ru")]
    body, charts, diagrams, toc = [], 0, 0, []
    for n, s in enumerate(spec["sections"], 1):
        sid = f"s{n}"
        parts = [f'<h2 id="{sid}">{esc(s["title"])}</h2>'] if s.get("title") else []
        subs: list = []
        for j, b in enumerate(s["blocks"]):
            t = b["type"]
            if t == "pagebreak":
                parts.append('<div class="pagebreak"></div>')
                continue
            if t == "chart":
                charts += 1
                inner = chart(b, charts, lab)
            elif t == "diagram":
                diagrams += 1
                inner = diagram(b, diagrams, lab)
            elif t == "text":
                inner = markdown(b["md"])
            elif t == "table":
                inner = table(b, bool(s.get("landscape")), spec.get("badges"))
            elif t == "findings":
                inner = findings_block(b, base, lab, counter)
            elif t == "image":
                inner = image(b, base, root, used, lab)
            elif t == "kv":
                inner = kv(b)
            elif t == "stats":
                inner = stats(b)
            if t == "text":  # the headings of every section — in the contents, portrait and landscape alike
                def anchor(m):
                    subs.append((m.group(1) or f"{sid}-{len(subs) + 1}", m.group(2)))
                    return f'<h3 id="{subs[-1][0]}">{m.group(2)}</h3>'
                inner = re.sub(r'<h3(?: id="([^"]+)")?>(.*?)</h3>', anchor, inner)
            parts.append(f'<div{row_id(b)} class="block block-{t}" data-p="sections[{n - 1}].blocks[{j}]">{inner}</div>')
        if s.get("title"):
            toc.append(f"<li>{toc_entry(sid, esc(s['title']))}"
                       + ("<ol>" + "".join(f"<li>{toc_entry(i, h)}</li>" for i, h in subs) + "</ol>" if subs else "")
                       + "</li>")
        body.append(f'<section{row_id(s)} class="section{" lead" if n == 1 else ""}'
                    f'{" landscape" if s.get("landscape") else ""}">' + "\n".join(parts) + "</section>")
    meta = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in (
        (lab["date"], esc(spec.get("date", ""))), (lab["state"], soft(spec.get("state", ""))),
        (lab["recipients"], esc(", ".join(spec.get("recipients") or [])))) if v)
    running = re.sub(r"[\\\"\n\r]", " ", running_text(spec)).replace("<", "\\3c ")  # a CSS string in <style>
    stamp = f'<p class="stamp">{esc(spec["stamp"])}</p>' if spec.get("stamp") else ""
    contents = (f'<nav class="toc" id="toc"><h2>{lab["contents"]}</h2><ol>{"".join(toc)}</ol></nav>'
                if len(toc) > 1 else "")
    back = f'<a class="back" href="#toc">{lab["back"]}</a>' if contents else ""  # position: fixed — on every page
    values = {"lang": esc(spec.get("lang", "ru")), "title": esc(spec["title"]),
              "css": (HERE / "document.css").read_text(encoding="utf-8"), "running": running,
              "subtitle": f'<p class="subtitle">{esc(spec["subtitle"])}</p>' if spec.get("subtitle") else "",
              "meta": f'<dl class="meta">{meta}</dl>' if meta else "", "stamp": stamp, "toc": contents,
              "body": dead_refs("\n".join(body), contents, warn), "back": back}
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], (HERE / "template.html").read_text(encoding="utf-8"))
    return page, counter[0]


def running_text(spec: dict) -> str:
    """The running header: «running» of the spec, else the stamp and the title."""
    return spec.get("running") or (f"{spec['stamp']} · " if spec.get("stamp") else "") + spec["title"]


def toc_entry(target: str, title: str) -> str:
    """A contents line: the title as a link, a dotted leader, the page number (filled after the first print)."""
    return (f'<a href="#{target}"><span class="toc-t">{title}</span><span class="toc-d"></span>'
            f'<span class="toc-n" data-for="{target}"></span></a>')


DOC_LINK = re.compile(r'<a href="#([^"]*)">(.*?)</a>', re.S)


def dead_refs(body: str, contents: str, warn: list | None) -> str:
    """A link to an id the page has not — its text without a link and a warning: no dead link in the PDF."""
    ids = set(re.findall(r'\sid="([^"]+)"', body + contents))

    def fix(m):
        if m.group(1) in ids:
            return m.group(0)
        if warn is not None:
            warn.append(f"a link to a missing anchor #{html.unescape(m.group(1))} — shown as text")
        return f'<span class="dead-ref">{m.group(2)}</span>'
    return DOC_LINK.sub(fix, body)


# ---------- PDF: the contents' page numbers ----------

def pdf_obj(data: bytes, n: int) -> bytes:
    """The text of object `n 0 obj … endobj` (a dictionary object, not a stream); b'' — none."""
    m = re.search(rb"(?:^|[\r\n])%d 0 obj\s*(.*?)endobj" % n, data, re.S)
    return m.group(1) if m else b""


def ref(text: bytes, key: bytes) -> int | None:
    m = re.search(rb"/" + key + rb"\s+(\d+) 0 R", text)
    return int(m.group(1)) if m else None


def dest_pages(data: bytes) -> dict[str, int]:
    """{anchor id: page number from 1} by the PDF's named destinations (Chrome writes one per linked id); {} — not read."""
    cat = re.search(rb"<<\s*/Type\s*/Catalog(.*?)endobj", data, re.S)
    if not cat:
        return {}
    order: list[int] = []

    def walk(n: int | None, depth: int = 0) -> None:
        text = pdf_obj(data, n) if n is not None else b""
        kids = re.search(rb"/Kids\s*\[([^\]]*)\]", text)
        if kids and depth < 20:
            for k in re.findall(rb"(\d+) 0 R", kids.group(1)):
                walk(int(k), depth + 1)
        elif n is not None:
            order.append(n)
    walk(ref(cat.group(1), b"Pages"))
    page_no = {n: k + 1 for k, n in enumerate(order)}
    pairs: list[tuple[bytes, int]] = []
    dests = ref(cat.group(1), b"Dests")
    if dests is not None:  # /Dests << /name [page 0 R /XYZ …] … >>
        pairs = [(m[0], int(m[1])) for m in re.findall(rb"/([^\s/\[\]<>()]+)\s*\[\s*(\d+) 0 R", pdf_obj(data, dests))]
    names = ref(cat.group(1), b"Names")
    tree = ref(pdf_obj(data, names), b"Dests") if names is not None else None
    stack = [tree] if tree is not None else []
    while stack and len(stack) < 1000:  # a name tree: /Names [(name) [page 0 R …] …], /Kids
        text = pdf_obj(data, stack.pop())
        pairs += [(m[0], int(m[1])) for m in re.findall(rb"\(([^)]*)\)\s*\[\s*(\d+) 0 R", text)]
        kids = re.search(rb"/Kids\s*\[([^\]]*)\]", text)
        stack += [int(k) for k in re.findall(rb"(\d+) 0 R", kids.group(1))] if kids else []
    out = {}
    for name, page in pairs:
        key = re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), name).decode("utf-8", "replace")
        if page in page_no:
            out[key] = page_no[page]
    return out


def fill_toc(page: str, pages: dict[str, int]) -> str:
    """The contents' page numbers into the HTML; their room is reserved by CSS, so the layout does not move."""
    return re.sub(r'<span class="toc-n" data-for="([^"]+)"></span>',
                  lambda m: f'<span class="toc-n" data-for="{m.group(1)}">{pages.get(html.unescape(m.group(1)), "")}</span>',
                  page)


# ---------- browser ----------

def browser_candidates() -> list[str]:
    """Where a Chrome/Chromium may be: the env path, standard install paths, PATH names, Playwright's Chromium."""
    out = []
    if os.environ.get(ENV):
        return [os.environ[ENV]]  # an explicit choice: nothing else is tried
    home = Path.home()
    mac = ["Google Chrome.app/Contents/MacOS/Google Chrome", "Chromium.app/Contents/MacOS/Chromium",
           "Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for root in ("/Applications", str(home / "Applications")):
        out += [f"{root}/{m}" for m in mac]
    out += ["/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/chromium", "/usr/bin/chromium-browser",
            "/snap/bin/chromium", "/usr/bin/microsoft-edge"]
    for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.environ.get(var):
            out += [os.path.join(os.environ[var], "Google", "Chrome", "Application", "chrome.exe"),
                    os.path.join(os.environ[var], "Microsoft", "Edge", "Application", "msedge.exe")]
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            out.append(found)
    roots = [os.environ.get("PLAYWRIGHT_BROWSERS_PATH", ""), str(home / "Library" / "Caches" / "ms-playwright"),
             str(home / ".cache" / "ms-playwright"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright")]
    pw = ["chromium_headless_shell-*/*/chrome-headless-shell", "chromium_headless_shell-*/*/chrome-headless-shell.exe",
          "chromium-*/chrome-mac*/*.app/Contents/MacOS/*", "chromium-*/chrome-linux*/chrome",
          "chromium-*/chrome-win*/chrome.exe"]  # the headless shell first: made for printing, starts fast
    for root in (r for r in roots if r and os.path.isdir(r)):
        for pattern in pw:
            out += sorted(glob.glob(os.path.join(root, pattern)), key=build_no, reverse=True)  # the newest first
    return out


def build_no(path: str) -> int:
    m = re.search(r"-(\d+)[/\\]", path)
    return int(m.group(1)) if m else 0


def find_browser() -> str | None:
    for c in browser_candidates():
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def pdf_done(pdf: Path) -> bool:
    try:
        data = pdf.read_bytes()
    except OSError:
        return False
    return data[:4] == b"%PDF" and data.rstrip().endswith(b"%%EOF")


def print_pdf(browser: str, page: Path, pdf: Path) -> str:
    """HTML → PDF; '' — done, else the reason. A complete PDF ends the run: some builds keep running after it."""
    profile = tempfile.mkdtemp(prefix="jdi-pdf-")
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
           "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-component-update",
           "--disable-default-apps", "--mute-audio", f"--user-data-dir={profile}", "--no-pdf-header-footer",
           "--print-to-pdf-no-header", "--generate-pdf-document-outline", f"--print-to-pdf={pdf}",
           page.resolve().as_uri()]  # the outline (bookmarks) from the headings: Chrome 121+, an older one ignores the flag
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd.insert(1, "--no-sandbox")  # root in a container: Chrome refuses its sandbox
    if pdf.exists():
        pdf.unlink()
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except OSError as e:
        shutil.rmtree(profile, ignore_errors=True)
        return str(e)
    deadline, size = time.monotonic() + TIMEOUT, -1
    try:
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            if pdf_done(pdf):
                cur = pdf.stat().st_size
                if cur == size:  # written and not growing
                    break
                size = cur
            time.sleep(0.5)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        shutil.rmtree(profile, ignore_errors=True)
    if pdf_done(pdf):
        return ""
    if time.monotonic() >= deadline:
        return f"time limit {TIMEOUT} s"
    return f"exit {proc.returncode}: {err.strip()[-300:]}"


# ---------- layout check after the print ----------

PAPER = {"portrait": 210 - 32, "landscape": 297 - 32}  # mm of text across the page: A4 minus the side margins
RUNNING_SHARE = 0.95  # of the text width: longer, the running header wraps in the top margin and leaves the page
LAYOUT_JS = """(function(){
var MM=96/25.4,out=[],W=%s,R=%s;
document.querySelectorAll('.cover,.toc,main').forEach(function(e){e.style.maxWidth='none';e.style.padding='0';e.style.margin='0'});
document.body.style.padding='0';
document.querySelectorAll('section.section').forEach(function(s){
 s.style.width=(s.classList.contains('landscape')?W.landscape:W.portrait)*MM+'px';s.style.boxSizing='border-box'});
function mm(px){return Math.round(px/MM)}
document.querySelectorAll('.block[data-p]').forEach(function(b){
 var p=b.getAttribute('data-p');
 var bad=null;
 b.querySelectorAll('td,th,.tile,pre,dd').forEach(function(e){
  if(!bad&&e.scrollWidth>e.clientWidth+2)bad=e});
 if(bad){var what=bad.classList.contains('tile')?'a tile':bad.tagName=='PRE'?'code':'a cell';
  out.push(p+': '+what+' wider than its box by '+mm(bad.scrollWidth-bad.clientWidth)+' mm: «'+
   (bad.textContent||'').trim().slice(0,40)+'»')}
 else if(b.scrollWidth>b.clientWidth+2)out.push(p+': wider than its page by '+mm(b.scrollWidth-b.clientWidth)+' mm');
});
var s=document.createElement('span');s.style.font='8pt system-ui, Arial, sans-serif';s.style.whiteSpace='nowrap';
s.textContent=R;document.body.appendChild(s);
if(s.getBoundingClientRect().width>W.portrait*MM*%s)
 out.push('running header: '+mm(s.getBoundingClientRect().width)+' mm, the margin holds '+mm(W.portrait*MM*%s)+
  ' mm — it wraps and leaves the page; a shorter «running» in the spec');
var pre=document.createElement('pre');pre.id='jdi-layout';pre.textContent=JSON.stringify(out);document.body.appendChild(pre);
})();"""


def layout(browser: str, page: Path) -> list[str]:
    """Blocks wider than their page and a running header longer than its margin box, by the page laid out at the width
    of its paper in the same browser (`--dump-dom`); [] — fine or not measured (the browser failed — a warning)."""
    text = page.read_text(encoding="utf-8")
    m = re.search(r'@top-left \{ content: "((?:[^"\\]|\\.)*)"', text)
    running = re.sub(r"\\3c ", "<", m.group(1)) if m else ""
    js = LAYOUT_JS % (json.dumps(PAPER), json.dumps(running), RUNNING_SHARE, RUNNING_SHARE)
    probe = text.replace("default-src 'none';", "default-src 'none'; script-src 'unsafe-inline';", 1)
    probe = probe.replace("</body>", f"<script>{js}</script>\n</body>", 1)
    folder = tempfile.mkdtemp(prefix="jdi-pdf-layout-")
    try:
        f = Path(folder) / "probe.html"
        f.write_text(probe, encoding="utf-8")
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
               "--disable-extensions", "--disable-background-networking", "--disable-sync", "--mute-audio",
               f"--user-data-dir={Path(folder) / 'profile'}", "--window-size=1400,1000", "--dump-dom", f.as_uri()]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            cmd.insert(1, "--no-sandbox")
        try:
            dom = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT).stdout
        except (OSError, subprocess.TimeoutExpired) as e:
            return [f"layout not checked: {e}"]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    got = re.search(r'<pre id="jdi-layout">(.*?)</pre>', dom, re.S)
    if not got:
        return ["layout not checked: the browser gave no page"]
    return json.loads(html.unescape(got.group(1)))


# ---------- Markdown of the spec ----------

DOTS = {"red": "🔴", "orange": "🟠", "yellow": "🟡", "green": "🟢", "blue": "🔵", "grey": "⚪"}


def md_cell(v, col: dict | None = None, badges: dict | None = None) -> str:
    """A Markdown table cell: the value as text, «|» escaped, a line break — <br>; a badge word — its dot first."""
    col = col or {}
    text = fmt(v, col.get("digits")) if num(v) else ("" if v is None else str(v))
    words = (badges or {}).get(col.get("badge")) if col.get("badge") not in (None, "level") else None
    tone = mark(text, words) if words and text.strip() else None
    text = (f"{DOTS[tone]} " if tone else "") + text
    return text.replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def md_table(head: list[str], rows: list[list[str]], right: list[bool] | None = None) -> list[str]:
    right = right or [False] * len(head)
    return ["| " + " | ".join(h.replace("|", "\\|") for h in head) + " |",
            "|" + "|".join("---:" if r else "---" for r in right) + "|"] + ["| " + " | ".join(r) + " |" for r in rows]


def md_text(md: str) -> list[str]:
    """A text block: headings one level down (`#` → `###`: `#` is the title, `##` — a section), «{#id}» → `<a id>`."""
    out, fence = [], False
    for line in md.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        elif not fence and re.match(r"^#{1,3}\s", line):
            hid = HEADING_ID.search(line)
            line = "##" + HEADING_ID.sub("", line).rstrip() + (f' <a id="{hid.group(1)}"></a>' if hid else "")
        out.append(line)
    return out


def md_anchor(obj) -> str:
    """` <a id="…"></a>` of a section, block, table row or finding with an «anchor» — «[t](#id)» works in the Markdown too."""
    a = obj.get("anchor") if isinstance(obj, dict) else None
    return f' <a id="{a}"></a>' if isinstance(a, str) and ANCHOR.fullmatch(a) else ""  # a finding from a file is unchecked


def to_markdown(spec: dict, base: Path) -> tuple[str, int]:
    """The spec (checked) as Markdown, masked like the page: the same title, sections and blocks; (text, masked)."""
    counter = [0]
    spec = mask_all(spec, counter)
    lab, badges = LABELS[spec.get("lang", "ru")], spec.get("badges") or {}
    out = [f"# {spec['title']}", ""]
    if spec.get("stamp"):
        out += [f"**{spec['stamp']}**", ""]
    if spec.get("subtitle"):
        out += [f"*{spec['subtitle']}*", ""]
    meta = [(lab["date"], spec.get("date")), (lab["state"], spec.get("state")),
            (lab["recipients"], ", ".join(spec.get("recipients") or []))]
    out += [f"- **{k}:** {v}" for k, v in meta if v] + ([""] if any(v for _, v in meta) else [])
    for s in spec["sections"]:
        if s.get("title"):
            out += [f"## {s['title']}" + md_anchor(s), ""]
        elif s.get("anchor"):
            out += [md_anchor(s).strip(), ""]
        for b in s["blocks"]:
            t, lines = b["type"], ([md_anchor(b).strip(), ""] if b.get("anchor") else [])
            if b.get("caption"):
                lines += [f"**{b['caption']}**", ""]
            if t == "text":
                lines += md_text(b["md"])
            elif t == "table":
                cols = [c if isinstance(c, dict) else {"title": c} for c in b["columns"]]
                rows = [r["cells"] if isinstance(r, dict) else r for r in b.get("rows") or []]
                right = [c.get("align") == "right" or (c.get("align") is None and any(num(r[k]) for r in rows)
                         and all(num(r[k]) or r[k] in (None, "") for r in rows)) for k, c in enumerate(cols)]
                lines += md_table([c["title"] for c in cols],
                                  [[(md_anchor(raw).strip() + " " if k == 0 and md_anchor(raw) else "") + md_cell(v, cols[k], badges)
                                    for k, v in enumerate(r)] for raw, r in zip(b.get("rows") or [], rows)], right)
            elif t == "chart":
                if b.get("title"):
                    lines += [f"**{b['title']}**", ""]
                lines += md_table([b.get("y_label") or ""] + [str(x["name"]) for x in b["series"]],
                                  [[md_cell(x)] + [md_cell(x_["values"][i]) for x_ in b["series"]]
                                   for i, x in enumerate(b["x"])], [False] + [True] * len(b["series"]))
            elif t == "diagram":
                if b.get("title"):
                    lines += [f"**{b['title']}**", ""]
                lines += ["```mermaid", b["mermaid"].rstrip(), "```"]
            elif t == "findings":
                items = b.get("items")
                if items is None:
                    from findings import read  # noqa: PLC0415
                    items = mask_all(read(base / b["file"]), counter)
                lines += md_table([lab["level"], lab["tag"], lab["what"], lab["where"]], [
                    [(md_anchor(f).strip() + " " if md_anchor(f) else "") + md_cell(f.get("level")), md_cell(f.get("tag")), md_cell(f.get("what")),
                     md_cell((f.get("file") or f.get("key") or "") + (f":{f['line']}" if f.get("file") and f.get("line") else ""))]
                    for f in items]) if items else [lab["none"]]
            elif t == "kv":
                items = b["items"].items() if isinstance(b["items"], dict) else b["items"]
                lines += [f"- **{k}:** {fmt(v)}" for k, v in items]
            elif t == "stats":
                lines += [f"- **{fmt(it['value'])}** — {it['label']}" + (f" ({it['note']})" if it.get("note") else "")
                          for it in b["items"]]
            elif t == "image":
                lines += [f"![{b.get('alt') or b.get('caption') or ''}]({b['file']})"]
            if b.get("note"):
                lines += ["", f"*{b['note']}*"]
            if lines:
                out += lines + [""]
    return "\n".join(out).rstrip() + "\n", counter[0]


# ---------- commands ----------

def load(path: str):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")), ""
    except OSError as e:
        return None, f"{path}: {e.strerror}"
    except ValueError as e:
        return None, f"{path}: not JSON ({e})"


def check_file(spec, path: Path) -> list[str]:
    """`check` of a spec file: the labels and the folder of the task folder holding it."""
    folder = claims.task_folder(path)
    return check(spec, claims.task_labels(folder), folder)


def from_markdown(src: Path, out: Path | None, lang: str | None) -> int:
    """`from-md`: the spec of a report kind from its Markdown, written and checked; no file or no title — nothing written."""
    try:
        md = src.read_text(encoding="utf-8")
    except OSError as e:
        print(f"pdf: {src}: {e.strerror}", file=sys.stderr)
        return 1
    try:
        spec = from_md.convert(md, src.name, lang)
    except ValueError as e:
        print(f"pdf: {src}: {e}", file=sys.stderr)
        return 1
    out = out or src.resolve().parent / f"{src.stem}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"pdf: {out}")
    errors = check_file(spec, out)
    for e in errors[:30]:
        print(f"pdf: {e}", file=sys.stderr)
    return 1 if errors else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("spec")
    b.add_argument("--out", required=True)
    b.add_argument("--name", default="document", help="file names <name>.html, <name>.pdf (default «document»)")
    b.add_argument("--md", help="also write the spec as Markdown to this file")
    b.add_argument("--html-only", action="store_true")
    b.add_argument("--root", help="the folder image files may come from (default — the spec's folder)")
    c = sub.add_parser("check")
    c.add_argument("spec")
    f = sub.add_parser("from-md")
    f.add_argument("file")
    f.add_argument("--out", help="the spec file (default — <the file's folder>/<stem>.json)")
    f.add_argument("--lang", choices=sorted(LABELS), help="default — ru if the title has Cyrillic, else en")
    sub.add_parser("schema")
    sub.add_parser("browser")
    a = ap.parse_args()
    if a.cmd == "schema":
        print(SCHEMA)
        return 0
    if a.cmd == "browser":
        found = find_browser()
        print(found or LABELS["en"]["no_pdf"].format(env=ENV))
        return 0 if found else 1
    if a.cmd == "from-md":
        return from_markdown(Path(a.file), Path(a.out) if a.out else None, a.lang)
    spec, why = load(a.spec)
    errors = [why] if why else check_file(spec, Path(a.spec))
    if not why and a.cmd == "build" and a.md and isinstance(spec, dict) and isinstance(spec.get("source"), str) \
            and Path(a.md).resolve() == (Path(a.spec).resolve().parent / spec["source"]).resolve():
        print("pdf: the Markdown is the source of this spec — build without --md", file=sys.stderr)
        return 2
    if errors:
        for e in errors[:30]:
            print(f"pdf: {e}", file=sys.stderr)
        return 1
    if a.cmd == "check":
        print("pdf: spec ok")
        return 0
    warn: list[str] = []
    try:
        page, masked = render(spec, Path(a.spec).resolve().parent, Path(a.root).resolve() if a.root else None, warn)
    except ValueError as e:  # a findings file with a bad line
        print(f"pdf: {e}", file=sys.stderr)
        return 1
    for w in warn[:20]:
        print(f"pdf: warning: {w}", file=sys.stderr)
    if len(warn) > 20:
        print(f"pdf: warning: … {len(warn) - 20} more", file=sys.stderr)
    if not NAME.fullmatch(a.name):
        print("pdf: --name — letters, digits, _ . - (no folder)", file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    page_file, pdf_file = out / f"{a.name}.html", out / f"{a.name}.pdf"
    page_file.write_text(page, encoding="utf-8")
    print(f"pdf: {page_file}" + (f" (secrets masked: {masked})" if masked else ""))
    if a.md:
        md, _ = to_markdown(spec, Path(a.spec).resolve().parent)
        Path(a.md).parent.mkdir(parents=True, exist_ok=True)
        Path(a.md).write_text(md, encoding="utf-8")
        print(f"pdf: {a.md}")
    if a.html_only:
        return 0
    lab = LABELS[spec.get("lang", "ru")]
    browser = find_browser()
    if not browser:
        print(lab["no_pdf"].format(env=ENV))
        return 2
    why = print_pdf(browser, page_file, pdf_file)
    if not why and 'class="toc-n"' in page:  # the second print: the contents with page numbers
        pages = dest_pages(pdf_file.read_bytes())
        if pages:
            page_file.write_text(fill_toc(page, pages), encoding="utf-8")
            why = print_pdf(browser, page_file, pdf_file)
        else:
            print("pdf: warning: the contents without page numbers — the PDF destinations not read", file=sys.stderr)
    if why:
        print(f"{lab['pdf_failed']} ({why})")
        return 2
    for w in layout(browser, page_file)[:20]:
        print(f"pdf: warning: {w}", file=sys.stderr)
    print(f"pdf: {pdf_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
