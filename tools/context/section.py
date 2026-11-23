#!/usr/bin/env python3
"""Read only the named sections of a Markdown task artifact (`design.md`, `requirements.md`, `threats.md`, `qa.md`…) —
an address instead of the whole file (approaches/process/role-chain.md, «Role context»: «Artifacts by address»).

  section.py <file.md> --list                   — headings `##`/`###` with their size in lines (what to ask for)
  section.py <file.md> "<heading>" ["<heading>" …]  — those sections: the heading line and its text up to the next
                                                    heading of the same or a higher level (a `##` — with its `###`)

A heading is matched by its text (case aside, an anchor `<a id>` and backticks ignored); not exact — the heading that
starts with it, several — named so. Not found — exit 1 with the list of headings. Output — the file's own lines.
"""
import argparse
import re
import sys
from pathlib import Path

HEAD = re.compile(r"^(#{2,3})\s+(.+?)\s*$")
ANCHOR = re.compile(r"\s*<a id=\"[^\"]*\"></a>")


def clean(h: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<a id=\"[^\"]*\"></a>|`", "", h)).strip().lower()


def headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """(line index, level, text) of `##`/`###` headings outside code blocks."""
    out, code = [], False
    for i, line in enumerate(lines):
        if line.startswith("```"):
            code = not code
            continue
        m = None if code else HEAD.match(line)
        if m:
            out.append((i, len(m.group(1)), m.group(2)))
    return out


def section(lines: list[str], heads: list[tuple[int, int, str]], k: int) -> list[str]:
    i, level, _ = heads[k]
    end = next((j for j, lv, _ in heads[k + 1:] if lv <= level), len(lines))
    return lines[i:end]


def find(heads, name: str) -> list[int]:
    want = clean(name)
    exact = [k for k, (_, _, h) in enumerate(heads) if clean(h) == want]
    return exact or [k for k, (_, _, h) in enumerate(heads) if clean(h).startswith(want)]


def main() -> int:
    ap = argparse.ArgumentParser(description="Named sections of a Markdown artifact")
    ap.add_argument("file")
    ap.add_argument("names", nargs="*", help="section headings (or their beginning)")
    ap.add_argument("--list", action="store_true", help="headings with their size in lines")
    a = ap.parse_args()
    lines = Path(a.file).read_text(encoding="utf-8", errors="replace").splitlines()
    heads = headings(lines)
    if a.list or not a.names:
        for k, (i, level, h) in enumerate(heads):
            shown = ANCHOR.sub("", h)
            print(f"{'#' * level} {shown} — {len(section(lines, heads, k))} lines")
        return 0
    code = 0
    for name in a.names:
        ks = find(heads, name)
        if not ks:
            print(f"{a.file}: no section «{name}»; headings: " + "; ".join(h for _, _, h in heads), file=sys.stderr)
            code = 1
            continue
        if len(ks) > 1:
            print(f"{a.file}: «{name}» — {len(ks)} sections: " + "; ".join(heads[k][2] for k in ks), file=sys.stderr)
        for k in ks:
            print("\n".join(section(lines, heads, k)) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
