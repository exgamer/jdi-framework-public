#!/usr/bin/env python3
"""Reproducibility of an analysis report (slot `verify.commands` of module data, form — `results/data-analysis.md`).

  verify.py <project root> <task key>

Report — `{TASKS}/<key>/data-analysis.md`. Checks:
- lines «Period:» (an end date not before today — marked «partial»), «Sample:», «Answer:», «So what:»,
  «Confidence: high | medium | low» are filled;
- table «metric | value | script» and section «Reconciliation» with table «check | value | expected | script»: each
  script (`.py` — python3, `.sh` — sh; path from the task folder) runs from its folder with exit 0 and prints a line
  `<metric>: <value>` (the name may hold «:»); the report value matches up to its last digit; a check value = expected;
- a value cell may carry a unit or an ID — the number is its last one (`C-102 — 15 orders` → 15);
- section «Definitions»: every metric of the table starts with a defined name;
- every number in «Answer:», «So what:» and «Findings» (outside «…» and `…`) is a value of the tables;
- no e-mail or phone in the report or the script output (pseudonymous IDs are fine).
Russian line and column names are accepted too (tools/lang/terms.py). Check date — today or `DATA_TODAY=YYYY-MM-DD`.
Scripts belong to the project: run only in a project you trust, like its tests.
Exit: 0 — consistent; 1 — findings as `file:line: message`; 2 — no report.
"""
import datetime
import os
import re
import subprocess
import tempfile
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from terms import en, forms, is_term, rx  # noqa: E402
import workdir  # noqa: E402 — the task folder

RUN = {".py": [sys.executable], ".sh": ["sh"]}
METRICS = ("data.col.metric", "data.col.value", "data.col.script")
CHECKS = ("data.col.check", "data.col.value", "data.col.expected", "data.col.script")
NUM = re.compile("-?(?:\\d{1,3}(?:[   ]\\d{3})+|\\d+)(?:[.,]\\d+)?")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+\d[\d ()-]{9,}\d")
LEVEL = re.compile(rx("data.confidence") + r"\s*" + rx("business.conf.high", "business.conf.medium", "business.conf.low"), re.I)


def number(cell):
    """(last number of the cell, its decimals) or (None, 0)."""
    found = NUM.findall(cell.replace("`", ""))
    if not found:
        return None, 0
    s = re.sub("[   ]", "", found[-1]).replace(",", ".")
    return float(s), len(s.split(".")[1]) if "." in s else 0


def close(got, want, digits):
    return abs(got - want) <= 0.5 * 10 ** -digits + 1e-9


# checklist.md#readonly: a script that may write is not run by the verifier
WRITES = re.compile(r"\b(?:INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|DROP\s+(?:TABLE|SCHEMA|DATABASE)|ALTER\s+TABLE|"
                    r"TRUNCATE|CREATE\s+(?:TABLE|SCHEMA|INDEX))\b|\.to_(?:csv|sql|excel|parquet|json)\(|"
                    r"\bopen\([^)]*,\s*['\"][wax]|\.write_(?:text|bytes)\(|\bos\.(?:remove|unlink|rmdir)\(|"
                    r"\bshutil\.(?:rmtree|move|copy\w*)\(|(?:^|\s)(?:rm|mv|tee)\s|[^<>&|0-9]>>?\s*[\w./$]", re.I | re.M)


def run(script):
    """Script stdout, or an error text in a tuple. Runs on a temp copy of its folder; a script with a write — not run."""
    m = WRITES.search(script.read_text(encoding="utf-8", errors="replace"))
    if m:
        return (f"not run: possible write «{m.group(0).strip()[:40]}» — scripts only read data (data-write-in-analysis)",)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / script.parent.name
        shutil.copytree(script.parent, work)
        try:
            r = subprocess.run(RUN[script.suffix] + [script.name], cwd=work, capture_output=True, text=True,
                               timeout=300)
        except subprocess.TimeoutExpired:
            return ("did not finish in 300 s",)
    if r.returncode:
        return (f"exit {r.returncode}: {(r.stderr or r.stdout).strip().splitlines()[-1:] or ''}",)
    return r.stdout


def printed(out, name):
    """The value a script prints for `name` (line `<name>: <value>`, case-insensitive)."""
    return next((ln[len(name) + 1:].strip() for ln in out.splitlines() if ln.lower().startswith(name.lower() + ":")), None)


def tables(lines):
    """[(section, header lower, [(line no, cells)])]."""
    out, section, cur = [], "", None
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            section = line[3:].strip()
        if not line.startswith("|"):
            cur = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cur is None:
            cur = (section, [c.lower() for c in cells], [])
            out.append(cur)
        elif not re.fullmatch(r"[\s|:-]+", line):
            cur[2].append((i, cells))
    return out


def has(head, keys):
    return len(head) >= len(keys) and all(is_term(h, k) for h, k in zip(head, keys))


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).resolve()
    try:
        task = workdir.task_dir(root, sys.argv[2])
    except ValueError as e:
        print(f"verify.py: {e}")
        return 2
    rel = (task / "data-analysis.md").relative_to(root).as_posix()
    if not (task / "data-analysis.md").is_file():
        print(f"no {rel} — nothing to check")
        return 2
    env = os.environ.get("DATA_TODAY")
    today = datetime.date.fromisoformat(env) if env else datetime.date.today()
    lines = (task / "data-analysis.md").read_text(encoding="utf-8").split("\n")
    errors, outputs, values = [], {}, []

    def line_of(key):
        return next(((i, ln[len(f):].strip()) for i, ln in enumerate(lines, 1) for f in forms(key) if ln.startswith(f)),
                    (1, ""))
    for key in ("data.period", "data.sample", "data.answer", "data.so_what", "data.confidence"):
        if not line_of(key)[1].strip("<>"):
            errors.append(f"{rel}:1: «{en(key)[:-1]}» not named — line «{en(key)} …»")
    i, period = line_of("data.period")
    dates = DATE.findall(period)
    if dates and datetime.date.fromisoformat(dates[-1]) >= today and not re.search(rx("data.partial"), period, re.I):
        errors.append(f"{rel}:{i}: the period ends {dates[-1]}, not before today — mark it «{en('data.partial')}»")
    i, conf = line_of("data.confidence")
    if conf and not LEVEL.search(f"{en('data.confidence')} {conf}"):
        errors.append(f"{rel}:{i}: «{en('data.confidence')}» — not high | medium | low")
    all_tables = tables(lines)
    metrics = [(i, c) for _, h, rows in all_tables if has(h, METRICS) for i, c in rows if len(c) >= 3]
    checks = [(i, c) for s, h, rows in all_tables if is_term(s, "data.section.reconciliation") and has(h, CHECKS)
              for i, c in rows if len(c) >= 4]
    defined = [c[0].lower() for s, _, rows in all_tables if is_term(s, "data.section.definitions") for _, c in rows]
    if not metrics:
        errors.append(f"{rel}:1: no table «{' | '.join(en(k) for k in METRICS)}»")
    if not checks:
        errors.append(f"{rel}:1: no section «## {en('data.section.reconciliation')}» with table "
                      f"«{' | '.join(en(k) for k in CHECKS)}» (parts sum to the total, row counts per filter)")
    for i, (name, value, script) in [(i, (c[0], c[1], c[-1])) for i, c in metrics + checks]:
        want, digits = number(value)
        if want is None:
            errors.append(f"{rel}:{i}: value «{value}» — no number")
            continue
        values.append((want, digits))
        path = task / script.strip("`")
        if path.suffix not in RUN or not path.is_file():
            errors.append(f"{rel}:{i}: script «{script}» — no .py or .sh file")
            continue
        out = outputs.setdefault(path, run(path))
        if isinstance(out, tuple):
            errors.append(f"{rel}:{i}: {script} failed to run — {out[0]}")
            continue
        got = number(printed(out, name) or "")[0]
        if got is None:
            errors.append(f"{rel}:{i}: {script} does not print «{name}: <number>»")
        elif not close(got, want, digits):
            errors.append(f"{rel}:{i}: {name} = {value} in the report, the script gives {got:g}")
    for i, c in checks:
        v, d = number(c[1])
        e = number(c[2])[0]
        if v is not None and e is not None and not close(v, e, d):
            errors.append(f"{rel}:{i}: check «{c[0]}» — {c[1]}, expected {c[2]}")
        if e is not None:
            values.append(number(c[2]))
    if defined:
        errors += [f"{rel}:{i}: metric «{c[0]}» — not in «{en('data.section.definitions')}»" for i, c in metrics
                   if not any(c[0].lower().startswith(d) for d in defined)]
    else:
        errors.append(f"{rel}:1: no section «## {en('data.section.definitions')}» (formula, numerator / denominator, unit, grain)")
    section = ""
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        claim = is_term(section, "data.section.findings") or any(line.startswith(f) for k in ("data.answer", "data.so_what")
                                                                for f in forms(k))
        if claim:
            text = re.sub(r"«[^»]*»|`[^`]*`|\d{4}-\d{2}-\d{2}", "", line)
            for n in NUM.findall(text):
                got, d = number(n)
                if not any(close(got, v, d) or close(v, got, vd) for v, vd in values):
                    errors.append(f"{rel}:{i}: number {n} — not a value of the metrics or reconciliation tables")
        for rx_, what in ((EMAIL, "e-mail"), (PHONE, "phone")):
            if rx_.search(line):
                errors.append(f"{rel}:{i}: {what} in the report — personal data; a pseudonymous ID only")
    for path, out in outputs.items():
        if isinstance(out, str) and (EMAIL.search(out) or PHONE.search(out)):
            errors.append(f"{rel}:1: {path.name} prints an e-mail or phone — personal data; a pseudonymous ID only")
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
