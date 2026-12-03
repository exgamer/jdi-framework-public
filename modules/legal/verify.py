#!/usr/bin/env python3
"""Contract review form check (slot `verify.commands` of module legal, form — `results/legal-review.md`).

  verify.py <project root> <task key>

File — `{TASKS}/<key>/legal-review.md`:
- the first text line after the title — a quote starting «Not a substitute for a lawyer»; no «OK to sign»;
- lines «Party:», «Contract type:», «Jurisdiction:» filled;
- «## Summary» — items with `rating: high | medium | low`;
- «## Points» — a table with every point of the form (first column), «where» filled (clause or «none»);
- «## Risks» — numbered `N. <risk> — <clause or none> — rating: …`, ratings not ascending;
- «## Proposals» — a table `risk | clause | current wording | proposed wording | priority | fallback`: priority
  deal-breaker | important | nice, fallback filled; each high or medium risk has a row.
Russian section names and markers are accepted too (tools/lang/terms.py).
Exit: 0 — clean; 1 — findings as `file:line: message`; 2 — no file.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from terms import TERMS, en, forms, is_term, rx  # noqa: E402
import workdir  # noqa: E402 — the task folder

POINTS = [k for k in TERMS if k.startswith("legal.point.")]
LEVELS = ("business.conf.high", "business.conf.medium", "business.conf.low")
RATING = re.compile(rx("legal.rating") + r"\s*(" + rx(*LEVELS)[3:-1] + r")", re.I)
CLAUSE = re.compile(r"(?:clause|section|art\.|п\.|пункт|раздел|ст\.|§)\s*\d|preamble|преамбул|—\s*" + rx("legal.none") + r"\s*—", re.I)
SIGN = re.compile(r"\bok to sign\b|\bsafe to sign\b|можно подписывать|можно подписать", re.I)
PRIO = ("legal.prio.must", "legal.prio.important", "legal.prio.nice")


def level(text):
    """0 high, 1 medium, 2 low, None."""
    m = RATING.search(text)
    return None if not m else next(k for k, key in enumerate(LEVELS) if is_term(m.group(1), key))


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    root = Path(sys.argv[1])
    try:
        path = workdir.task_dir(root, sys.argv[2]) / "legal-review.md"
    except ValueError as e:
        print(f"verify.py: {e}")
        return 2
    rel = path.relative_to(root).as_posix()
    if not path.is_file():
        print(f"no {rel} — nothing to check")
        return 2
    lines = path.read_text(encoding="utf-8").split("\n")
    errors = []
    first = next(((i, ln) for i, ln in enumerate(lines, 1) if ln.strip() and not ln.startswith("# ")), (1, ""))
    if not any(first[1].lstrip("> ").startswith(f) for f in forms("legal.disclaimer")):
        errors.append(f"{rel}:{first[0]}: the first line is not «> {en('legal.disclaimer')} …»")
    errors += [f"{rel}:{i}: «OK to sign» — the decision is the lawyer's and the requester's" for i, ln in enumerate(lines, 1)
               if SIGN.search(ln)]
    for key in ("legal.party", "legal.type", "legal.jurisdiction"):
        if not any(ln.startswith(f) and ln[len(f):].strip() for ln in lines for f in forms(key)):
            errors.append(f"{rel}:1: no filled line «{en(key)}»")
    section, head, summary, points, risks, proposals = "", None, 0, {}, [], set()
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            section, head = line[3:].strip(), None
            continue
        if is_term(section, "legal.section.summary") and re.match(r"\s*[-*]\s+\S", line):
            summary += 1
            if level(line) is None:
                errors.append(f"{rel}:{i}: summary risk without «{en('legal.rating')} high | medium | low»")
        if is_term(section, "legal.section.risks"):
            m = re.match(r"\s*(\d+)\.\s+(.*)", line)
            if m:
                lv = level(m.group(2))
                if lv is None:
                    errors.append(f"{rel}:{i}: risk {m.group(1)} without «{en('legal.rating')} high | medium | low»")
                elif risks and risks[-1][2] is not None and lv < risks[-1][2]:
                    errors.append(f"{rel}:{i}: risk {m.group(1)} rated above risk {risks[-1][1]} — order by consequences")
                if not CLAUSE.search(m.group(2)):
                    errors.append(f"{rel}:{i}: risk {m.group(1)} without a clause («clause N» or «{en('legal.none')}»)")
                risks.append((i, m.group(1), lv))
        if not line.startswith("|") or re.fullmatch(r"[\s|:-]+", line):
            continue
        row = cells(line)
        if head is None:
            head = row
            continue
        if is_term(section, "legal.section.points"):
            key = next((k for k in POINTS if is_term(row[0], k)), None)
            if key:
                points[key] = i
            if len(row) < 2 or not row[1]:
                errors.append(f"{rel}:{i}: point «{row[0]}» — «where» is empty (clause or «{en('legal.none')}»)")
        if is_term(section, "legal.section.proposals"):
            proposals.update(re.findall(r"\d+", row[0]))
            if len(row) < 6:
                errors.append(f"{rel}:{i}: {len(row)} cells, need 6: risk | clause | current | proposed | priority | fallback")
                continue
            if not any(is_term(row[4], k) for k in PRIO):
                errors.append(f"{rel}:{i}: priority «{row[4]}» — not {' | '.join(en(k) for k in PRIO)}")
            if row[5] in ("", "—", "-"):
                errors.append(f"{rel}:{i}: proposal without a fallback position")
    if not summary:
        errors.append(f"{rel}:1: no section «## {en('legal.section.summary')}» with rated key risks")
    errors += [f"{rel}:1: point «{en(k)}» is missing in «{en('legal.section.points')}» (absent in the document — "
               f"«{en('legal.none')}» and the risk)" for k in POINTS if k not in points]
    if not risks:
        errors.append(f"{rel}:1: no numbered risks in «## {en('legal.section.risks')}»")
    errors += [f"{rel}:{i}: risk {n} (high or medium) has no row in «{en('legal.section.proposals')}»"
               for i, n, lv in risks if lv is not None and lv < 2 and n not in proposals]
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
