#!/usr/bin/env python3
"""The Markdown of a report kind → the spec of `pdf.py` (the source of the spec is its Markdown: `render.md`, «From Markdown»).

`convert(md, source, lang=None)` → `{"title", "lang", "report": True, "source", "sections"}`:
- the first level-1 heading (outside a code fence) — `title` (`{#id}` at its end dropped); none — `ValueError`;
- the card (`claims.card`: the lines under the title up to the next heading of level 1–2) — the first part without a
  title, a `text` block; its text lines keep their line breaks (two trailing spaces — a hard break on the page);
- every `## X` — a part with the title X (`{#id}` — its `anchor`) and a `text` block of its body, headings in the body
  two levels up (`###` → `#`, `####` → `##`, deeper — `###`);
- every next level-1 heading (`# Appendix: …`, any) — a part with that title; all under it, `##` headings too, is its body
  (`##` → `#`, `###` → `##`);
- code in fences is not parsed; tables, lists and code go into `md` as they are; `lang` — `ru` if the title has Cyrillic,
  else `en`.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "guard"))
import claims  # noqa: E402

ID = re.compile(r"\s*\{#([A-Za-z][A-Za-z0-9_-]{0,63})\}\s*$")
CYRILLIC = re.compile(r"[Ѐ-ӿ]")
LIST_ITEM = re.compile(r"^\s*([-*+]|\d+[.)])\s+")
TOP = 3  # the deepest heading level a text block takes


def _heading(line: str):
    """(level, text) of an ATX heading line, else None."""
    m = claims.ANY_HEADING.match(line)
    return (len(m.group(1)), m.group(2).strip()) if m else None


def _split_id(text: str) -> tuple[str, str | None]:
    m = ID.search(text)
    return (text[:m.start()].strip(), m.group(1)) if m else (text.strip(), None)


def _raise(lines: list[str], fence: list[bool], by: int) -> list[str]:
    """The headings of a body `by` levels up (not above 1, not below `TOP`); lines in a fence stay."""
    out = []
    for line, fenced in zip(lines, fence):
        h = None if fenced else _heading(line)
        out.append(f"{'#' * min(TOP, max(1, h[0] - by))} {h[1]}" if h else line)
    return out


def _breaks(lines: list[str], fence: list[bool]) -> list[str]:
    """A text line followed by a text line keeps its break on the page: two trailing spaces."""
    def plain(i: int) -> bool:
        s = lines[i]
        return bool(s.strip()) and not fence[i] and not _heading(s) and not LIST_ITEM.match(s) \
            and not s.lstrip().startswith(("|", ">"))
    return [line + "  " if plain(i) and i + 1 < len(lines) and plain(i + 1) else line for i, line in enumerate(lines)]


def _body(lines: list[str], by: int, breaks: bool = False) -> list[dict]:
    fence = claims.fenced(lines)
    lines = _raise(lines, fence, by)
    if breaks:
        lines = _breaks(lines, fence)
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return [{"type": "text", "md": "\n".join(lines)}] if lines else []


def convert(md: str, source: str, lang: str | None = None) -> dict:
    lines = md.replace("\r\n", "\n").split("\n")
    fence = claims.fenced(lines)
    first = next((i for i, line in enumerate(lines) if not fence[i] and (h := _heading(line)) and h[0] == 1), None)
    if first is None:
        raise ValueError("no level-1 title")
    title, _ = _split_id(_heading(lines[first])[1])
    a, b = claims.card(lines)
    card = [x for x in lines[:first] if x.strip()] + lines[a:b]
    sections: list[dict] = []
    if any(x.strip() for x in card):
        sections.append({"blocks": _body(card, 2, breaks=True)})
    i = b
    while i < len(lines):  # i is a heading of level 1 or 2 (outside a fence) or the end
        h = None if fence[i] else _heading(lines[i])
        if not h or h[0] > 2:
            i += 1
            continue
        level = h[0]
        j = i + 1
        while j < len(lines):
            g = None if fence[j] else _heading(lines[j])
            if g and g[0] <= level:  # a level-1 part ends at the next level 1; a level-2 one at the next 1 or 2
                break
            j += 1
        name, anchor = _split_id(h[1])
        part = {"title": name, "blocks": _body(lines[i + 1:j], 2 if level == 2 else 1)}
        if anchor:
            part["anchor"] = anchor
        sections.append(part)
        i = j
    return {"title": title, "lang": lang or ("ru" if CYRILLIC.search(title) else "en"), "report": True,
            "source": source, "sections": sections}
