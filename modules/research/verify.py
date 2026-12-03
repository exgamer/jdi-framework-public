#!/usr/bin/env python3
"""Research form check (slot `verify.commands` of module research, form — `results/research.md`).

  verify.py <project root> <task key>

File — `{TASKS}/<key>/research.md`.
- «## Criteria»: a filled line `Decision rule:`; a table with a «criterion» column and «weight» columns (one per scenario)
  of numbers; each criterion is a row of «Comparison».
- «## Sources» — lines `- [S<n>] … — YYYY-MM(-DD)` (data date): unique IDs, a date not in the future; older than the
  data age (line `Data age: <N> months` in the task's requirements.md, default 12) without `stale: <reason>` on the
  line — a `warning:` line, not a failure (core `source-stale` is a [WARNING]); a full date equal to `accessed:` of its
  snapshot `sources/S<n>.md` — a `warning:` line (the check date written as the data date, `#date`).
  Each source line has `kind: …` (`#confidence`).
- «## Comparison» — a table: a row «version …»; every cell after the first column, except «—», «-», empty, contains
  `[S<n>, YYYY-MM(-DD)]`; the source is from the list, the date is not in the future. A «—» cell — a filled line
  `Not found: … Searched: …` in the section (`#gaps`); a measurement row (`ms`, `tok/s`, `rps`, `MB/s`, latency, throughput,
  TTFT) — a filled `Conditions:` line (`#benchmark`).
- «## Findings» — each item ends with `confidence: high | medium | low`.
Russian section names and markers are accepted too (tools/lang/terms.py). Check date — today or `RESEARCH_TODAY`.
Exit: 0 — clean; 1 — findings as `file:line: message`; 2 — no file.
"""
import datetime
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from terms import en, forms, is_term, rx, starts  # noqa: E402
import workdir  # noqa: E402 — the task folder

DATE = r"(\d{4})-(\d{2})(?:-(\d{2}))?"
EMPTY = {"", "—", "-", "–"}
AGE = 12
CONFIDENCE = re.compile(rx("business.confidence") + r":\s*" + rx("business.conf.high", "business.conf.medium", "business.conf.low"), re.I)


def future(y, m, d, today):
    return (int(y), int(m), int(d or 1)) > (today.year, today.month, today.day)


def months_old(y, m, today):
    return (today.year - int(y)) * 12 + today.month - int(m)


def data_age(task):
    req = task / "requirements.md"
    m = req.is_file() and re.search(rx("business.data_age") + r":\s*(\d+)", req.read_text(encoding="utf-8"), re.I)
    return int(m.group(1)) if m else AGE


def accessed(task, sid):
    """`accessed:` of the snapshot `sources/<sid>.md`, or None."""
    snap = task / "sources" / f"{sid}.md"
    m = snap.is_file() and re.search(r"^accessed:\s*(\S+)", snap.read_text(encoding="utf-8").partition("\n---")[0], re.M)
    return m.group(1) if m else None


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    root = Path(sys.argv[1])
    try:
        task = workdir.task_dir(root, sys.argv[2])
    except ValueError as e:
        print(f"verify.py: {e}")
        return 2
    rel = (task / "research.md").relative_to(root).as_posix()
    if not (task / "research.md").is_file():
        print(f"no {rel} — nothing to check")
        return 2
    env = os.environ.get("RESEARCH_TODAY")
    today = datetime.date.fromisoformat(env) if env else datetime.date.today()
    age = data_age(task)
    errors, warnings, sources, section, head, facts = [], [], {}, "", None, 0
    rows, criteria, weights, rule, version = [], [], [], False, False
    gap, measured, notes = 0, 0, {"research.not_found": False, "research.searched": False, "research.conditions": False}
    for i, line in enumerate((task / "research.md").read_text(encoding="utf-8").split("\n"), 1):
        if line.startswith("## "):
            section, head = line[3:].strip(), None
            continue
        if is_term(section, "research.section.criteria"):
            rule = rule or any(line.startswith(f) and line[len(f):].strip() for f in forms("research.decision_rule"))
            if line.startswith("|") and not re.fullmatch(r"[\s|:-]+", line):
                if head is None:
                    head = cells(line)
                    weights = [k for k, h in enumerate(head) if starts(h, "research.col.weight")]
                    continue
                row = cells(line)
                criteria.append((i, row[0]))
                for k in weights:
                    if k < len(row) and not re.fullmatch(r"\d+(?:[.,]\d+)?", row[k]):
                        errors.append(f"{rel}:{i}: «{row[0]}» / «{head[k]}»: weight «{row[k]}» — not a number")
            continue
        if is_term(section, "research.section.sources") and line.startswith("- "):
            m = re.match(r"-\s+\[(S\d+)\]", line)
            date = re.search(r"—\s*" + DATE + r"\s*$", line)
            if not m:
                errors.append(f"{rel}:{i}: source without ID `[S<n>]`")
                continue
            if not re.search(rx("research.kind") + r"\s*\S", line, re.I):
                errors.append(f"{rel}:{i}: {m.group(1)} has no «{en('research.kind')} official | maintainer | independent | vendor about itself»")
            if m.group(1) in sources:
                errors.append(f"{rel}:{i}: ID {m.group(1)} repeats")
            sources[m.group(1)] = i
            if not date:
                errors.append(f"{rel}:{i}: {m.group(1)} has no date «— YYYY-MM-DD» at the end of the line")
            elif future(*date.groups(), today):
                errors.append(f"{rel}:{i}: date of {m.group(1)} is in the future")
            elif date.group(3) and accessed(task, m.group(1)) == date.group(0).lstrip("—").strip():
                warnings.append(f"warning: {rel}:{i}: {m.group(1)} — date {date.group(0).lstrip('—').strip()} equals the "
                                f"snapshot's «accessed:» — the data date (release, publication), not the check date?")
            elif months_old(*date.groups()[:2], today) > age and not re.search(rx("research.stale"), line, re.I):
                warnings.append(f"warning: {rel}:{i}: {m.group(1)} — data older than {age} months without «stale: <reason>»")
            continue
        if is_term(section, "research.section.findings") and re.match(r"\s*[-*]\s+\S", line) and not CONFIDENCE.search(line):
            errors.append(f"{rel}:{i}: finding without «{en('business.confidence')}: high | medium | low»")
        if is_term(section, "research.section.comparison") and not line.startswith("|"):
            for k in notes:
                m = re.search(rx(k) + r"\s*(\S)", line)
                notes[k] = notes[k] or bool(m and m.group(1) not in "<")
        if not is_term(section, "research.section.comparison") or not line.startswith("|") or re.fullmatch(r"[\s|:-]+", line):
            continue
        row = cells(line)
        if head is None:
            head = row
            continue
        rows.append(row[0].lower())
        if re.search(r"\b(ms|tok/s|rps|req/s|qps|mb/s|latency|throughput|ttft)\b", row[0], re.I):
            measured = measured or i
        version = version or starts(row[0], "research.row.version")
        for col, cell in zip(head[1:], row[1:]):
            if cell in EMPTY:
                gap = gap or i
                continue
            facts += 1
            refs = re.findall(r"\[(S\d+),\s*" + DATE + r"\]", cell)
            if not refs:
                errors.append(f"{rel}:{i}: «{row[0]}» / «{col}»: fact without [S<n>, date]")
            for sid, y, mo, d in refs:
                if sid not in sources:
                    errors.append(f"{rel}:{i}: «{row[0]}» / «{col}»: {sid} is not in «{en('research.section.sources')}»")
                if future(y, mo, d, today):
                    errors.append(f"{rel}:{i}: «{row[0]}» / «{col}»: date in the future")
    if not facts:
        errors.append(f"{rel}:1: no fact table in section «## {en('research.section.comparison')}» "
                      f"(section «{en('research.section.sources')}» — before it)")
    elif not version:
        errors.append(f"{rel}:1: «{en('research.section.comparison')}» has no row «{en('research.row.version')} compared»")
    if gap and not (notes["research.not_found"] and notes["research.searched"]):
        errors.append(f"{rel}:{gap}: a «—» cell without a line «{en('research.not_found')} … {en('research.searched')} …» under the table")
    if measured and not notes["research.conditions"]:
        errors.append(f"{rel}:{measured}: a measurement row without a filled «{en('research.conditions')}» line under the table")
    if not criteria or not weights or not rule:
        errors.append(f"{rel}:1: section «## {en('research.section.criteria')}» needs «{en('research.decision_rule')}» "
                      f"and a table with «{en('research.col.weight')}» columns")
    errors += [f"{rel}:{i}: criterion «{c}» — not a row of «{en('research.section.comparison')}»"
               for i, c in criteria if rows and c.lower() not in rows]
    for e in errors + warnings:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
