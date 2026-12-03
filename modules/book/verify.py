#!/usr/bin/env python3
"""Book structure by plan (slot `verify.commands` of module book, form — `results/book-plan.md`).

  verify.py <project root> <task key>

Plan — `{TASKS}/<key>/book-plan.md`: lines «Kind:», «Prerequisites:», «Environment:», «Style:» filled. Table
«## Chapters» (# | chapter | file | words from | words to | goal | topics | status): numbers 1, 2, … in order, goal and
topics filled; status «planned» — the chapter is not written yet, its file is not checked; otherwise the file exists
(path from the project root), first line `# <chapter>`, words (without code blocks) within «from»–«to» («~N» in «from» —
N ± 20 %); in a course (`Kind: course`) — a section «Exercise…» with a line «Expected result:». Table «## Glossary»
(term | do not write | definition): spellings from «do not write» (comma-separated, case-insensitive, whole word) are
absent from the chapters. Russian section names and markers are accepted too (tools/lang/terms.py).
Exit: 0 — clean; 1 — findings as `file:line: message`; 2 — no plan.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from terms import en, forms, is_term, starts  # noqa: E402
import workdir  # noqa: E402 — the task folder


def tables(lines):
    """{section: [(line no, cells)]} — table rows without the header."""
    out, section, seen_head = {}, "", False
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            section, seen_head = line[3:].strip(), False
        elif line.startswith("|") and not re.fullmatch(r"[\s|:-]+", line):
            if seen_head:
                out.setdefault(section, []).append((i, [c.strip() for c in line.strip().strip("|").split("|")]))
            seen_head = True
    return out


def words(text):
    return len(re.findall(r"\w+", re.sub(r"```.*?```", "", text, flags=re.S)))


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).resolve()
    try:
        rel = (workdir.task_dir(root, sys.argv[2]) / "book-plan.md").relative_to(root).as_posix()
    except ValueError as e:
        print(f"verify.py: {e}")
        return 2
    if not (root / rel).is_file():
        print(f"no {rel} — nothing to check")
        return 2
    t, errors, chapters = tables((root / rel).read_text(encoding="utf-8").split("\n")), [], []
    def section(key):
        return next((rows for name, rows in t.items() if is_term(name, key)), [])

    lines = (root / rel).read_text(encoding="utf-8").split("\n")
    value = {k: next((ln[len(f):].strip() for ln in lines for f in forms(k) if ln.startswith(f)), "")
             for k in ("book.kind", "book.prereq", "book.env", "book.style")}
    errors += [f"{rel}:1: no filled line «{en(k)}»" for k, v in value.items() if not v]
    course = is_term(value["book.kind"], "book.course")
    if not section("book.section.chapters"):
        errors.append(f"{rel}:1: no table «## {en('book.section.chapters')}»")
    for n, (i, c) in enumerate(section("book.section.chapters"), 1):
        if len(c) < 8:
            errors.append(f"{rel}:{i}: {len(c)} cells, need 8: # | chapter | file | words from | words to | goal | topics | status")
            continue
        if c[0] != str(n):
            errors.append(f"{rel}:{i}: chapter number «{c[0]}», expected {n}")
        errors += [f"{rel}:{i}: chapter «{c[1]}» — no {what}" for what, cell in (("goal", c[5]), ("topics", c[6]))
                   if cell in ("", "—", "-")]
        if starts(c[7], "book.planned"):
            continue
        file = c[2].strip("`")
        if not (root / file).is_file():
            errors.append(f"{rel}:{i}: no chapter «{c[1]}» — no file {file} (not written yet — status «{en('book.planned')}»)")
            continue
        chapters.append(file)
        text = (root / file).read_text(encoding="utf-8")
        first = text.split("\n", 1)[0].strip()
        if first != f"# {c[1]}":
            errors.append(f"{file}:1: heading «{first}», the plan says «# {c[1]}»")
        n_words = words(text)
        about = re.fullmatch(r"~\s*(\d+)", c[3])
        lo, hi = (round(int(about.group(1)) * 0.8), round(int(about.group(1)) * 1.2)) if about else (c[3], c[4])
        if not about and not (c[3].isdigit() and c[4].isdigit()):
            errors.append(f"{rel}:{i}: size «{c[3]}»–«{c[4]}» — not numbers or «~N»")
        elif not int(lo) <= n_words <= int(hi):
            errors.append(f"{file}:1: {n_words} words, the plan says {lo}–{hi}")
        heads = re.findall(r"^#{2,4}\s+(.+)", text, re.M)
        if course and not (any(starts(h, "book.exercise") for h in heads) and any(f in text for f in forms("book.expected"))):
            errors.append(f"{file}:1: a course chapter without «## {en('book.exercise')}» and «{en('book.expected')}»")
    banned = [(v.strip(), c[0]) for _, c in section("book.section.glossary") if len(c) >= 2 for v in c[1].split(",") if v.strip()]
    for file in chapters:
        for j, line in enumerate((root / file).read_text(encoding="utf-8").split("\n"), 1):
            for v, term in banned:
                if re.search(r"(?<!\w)" + re.escape(v) + r"(?!\w)", line, re.I):
                    errors.append(f"{file}:{j}: «{v}» — the glossary says «{term}»")
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
