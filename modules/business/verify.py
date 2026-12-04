#!/usr/bin/env python3
"""Program check of a business-analysis result (slot `verify.commands` of module business, checklist `checklist.md`).

  verify.py <project root> <task key>

Files and columns — module `results/README.md`: data tables (with a «source» column) in the task's `market.md`,
`competitors.md`, `unit-economics.md`, source list `sources.md`, report `conclusions.md`. Checks:
- recount: total and shares, growth, unit economics — subscription (margin, LTV, LTV/CAC, payback) and physical point
  (revenue, contribution margin, operating profit, break-even, capex payback with ramp-up) — precision by the cell's
  digits; scenarios (pessimistic, base, optimistic) and sensitivity (driver ± %) recomputed from the base table;
- market sizing: TAM, SAM, SOM each top-down and bottom-up, TAM ≥ SAM ≥ SOM, gap of bottom-up against top-down;
- competitors: a positioning table («format»); shares with an «others» row, the total — a market total of `market.md`
  in the same unit;
- a row with a number has a source: `S<n>` from the list, `A<n>` — an item `[assumption] A<n> …` of the report's section
  «Unverified and inexact» (`tools/guard/claims.py`), or `calc`; `S<n>` — a date; an `A<n>` in the text of any result
  file — the same item;
- source list: `id`, link — URL, date — format, not in the future; older than the threshold (module `sources.md`,
  `#fresh`; line `Data age: <N> months` in the task's `requirements.md` wins) without `stale: <reason>` on the row —
  a `warning:` line, not a failure (core `source-stale` is a [WARNING]); table dates — the same;
- units: a numeric column has a unit after a comma in the header, or a «unit» column;
- report: lines «Period:», «Geography:», «Currency:», «Answer:» — each with a value on the same line, section «Findings»
  (each item with confidence); every result file (report and tables) — the section «Unverified and inexact», marks only
  in it (`claims.problems`), each item of it opens with a mark; the old section «Assumptions» — a finding.
Check date — today or `BUSINESS_TODAY=YYYY-MM-DD` (module proof).
Russian column and section names of older files are accepted too (tools/lang/terms.py).
Exit: 0 — consistent; 1 — findings as `file:line: message`; 2 — no tables, nothing to check.
"""
import calendar
import datetime
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "lang"))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "modules"))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "guard"))
from terms import en, forms, is_term, rx, starts  # noqa: E402
import claims  # noqa: E402 — the section of unchecked and inexact statements
import workdir  # noqa: E402 — the task folder

TABLE_FILES = ("market.md", "competitors.md", "unit-economics.md")
URL = re.compile(r"https?://[\w.-]+\.[a-z]{2,}(?:[/?#]\S*)?", re.I)
DATE = re.compile(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?")
SRC_ID, ASM_ID = re.compile(r"S\d+"), re.compile(r"A\d+")
ASM_REF = re.compile(r"\bA\d+\b")
ASSUMPTION = re.compile(rf"\[{rx('claim.assumption')}\]\s*(A\d+)\b", re.I)
CONFIDENCE = re.compile(rx("business.confidence") + r":\s*" + rx("business.conf.high", "business.conf.medium", "business.conf.low"), re.I)
EMPTY = ("", "—", "-")


def number(cell):
    """(number, digits after the point) or (None, 0)."""
    s = cell.strip().strip("*").replace(" ", "").replace(" ", "").replace(",", ".")
    try:
        return float(s), len(s.split(".")[1]) if "." in s else 0
    except ValueError:
        return None, 0


def tables(lines):
    """[(header line no, header, [(line no, cells)])] — markdown tables."""
    out, cur = [], None
    for i, line in enumerate(lines, 1):
        if not line.startswith("|"):
            cur = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cur is None:
            cur = (i, cells, [])
            out.append(cur)
        elif not re.fullmatch(r"[\s|:-]+", line):
            cur[2].append((i, cells))
    return out


def label(cell):
    return cell.strip().strip("*").strip().lower()


def col(head, key):
    """Index of the column whose header starts with a form of the term `key` (or the literal `id`)."""
    if key == "id":
        return next((k for k, h in enumerate(head) if label(h).startswith("id")), None)
    return next((k for k, h in enumerate(head) if starts(label(h), key)), None)


def is_total(cell):
    return label(cell) in {f.lower() for f in forms("business.row.total")}


def close(got, want, digits):
    return abs(got - want) <= 0.5 * 10 ** -digits + 1e-9


def period(cell):
    """(start, end) of a period `YYYY[-MM[-DD]]` or None."""
    m = DATE.fullmatch(cell.strip())
    if not m:
        return None
    y, mo, d = int(m.group(1)), m.group(2), m.group(3)
    try:
        if d:
            day = datetime.date(y, int(mo), int(d))
            return day, day
        if mo:
            last = calendar.monthrange(y, int(mo))[1]
            return datetime.date(y, int(mo), 1), datetime.date(y, int(mo), last)
        return datetime.date(y, 1, 1), datetime.date(y, 12, 31)
    except ValueError:
        return None


WARNINGS = []


def check_date(cell, where, today, months, row=""):
    if re.search(rx("business.stale"), cell, re.I):
        cell = re.split(r"[,;(]", cell)[0].strip()
    p = period(cell)
    if p is None:
        return [f"{where}: date «{cell}» — not YYYY, YYYY-MM or YYYY-MM-DD"]
    if p[0] > today:
        return [f"{where}: date {cell} — in the future (today {today})"]
    age = (today.year - p[1].year) * 12 + today.month - p[1].month
    if age > months and not re.search(rx("business.stale"), row, re.I):
        WARNINGS.append(f"warning: {where}: date {cell} — older than the threshold {months} months ({age} months), "
                        f"no «{en('business.stale')}: <reason>»")
    return []


def threshold(task):
    req = task / "requirements.md"
    if req.is_file():
        m = re.search(rx("business.data_age") + r":\s*(\d+)\s*" + rx("business.months"), req.read_text(encoding="utf-8"), re.I)
        if m:
            return int(m.group(1))
    m = re.search(r'<a id="fresh"></a>.*?\*\*(\d+)\*\*\s*' + rx("business.months"), (HERE / "sources.md").read_text(encoding="utf-8"))
    return int(m.group(1)) if m else 24


def read_sources(path, rel, today, months):
    """({id}, errors)."""
    if not path.is_file():
        return set(), [f"{rel}:1: no task source list (slot business.sources, #list)"]
    errors, ids = [], set()
    for _, head, rows in tables(path.read_text(encoding="utf-8").split("\n")):
        c = {n: col(head, n) for n in ("id", "business.col.link", "business.col.date", "business.col.interest")}
        if c["id"] is None:
            continue
        for i, cells in rows:
            w = f"{rel}:{i}"
            if len(cells) < len(head):
                errors.append(f"{w}: {len(cells)} cells, header has {len(head)}")
                continue
            sid = cells[c["id"]].strip()
            if not SRC_ID.fullmatch(sid):
                errors.append(f"{w}: id «{sid}» — not S<n>")
            elif sid in ids:
                errors.append(f"{w}: id {sid} — duplicate")
            ids.add(sid)
            link = c["business.col.link"]
            if link is None or not URL.fullmatch(cells[link].strip()):
                errors.append(f"{w}: {en('business.col.link')} of {sid} — not an http(s):// URL")
            if c["business.col.date"] is None:
                errors.append(f"{w}: no «{en('business.col.date')}» column")
            else:
                errors += check_date(cells[c["business.col.date"]], w, today, months, " ".join(cells))
            interest = c["business.col.interest"]
            if interest is None or cells[interest].strip() in EMPTY:
                errors.append(f"{w}: {sid} has no {en('business.col.interest')} recorded («no» or what)")
    return ids, errors


def at_line(rel, msg):
    """`claims.problems` names a missing section without a line — `file:1:` for the slot `verify.failures`."""
    return msg if re.match(rf"{re.escape(rel)}:\d+:", msg) else f"{rel}:1:{msg[len(rel) + 1:]}"


def read_section(lines, rel, report):
    """({assumption ids}, errors): the section «Unverified and inexact» (`claims.py`) — marks only in it, each item opens
    with a mark; an assumption — `[assumption] A<n> …`, only in the report's section (one list); the old section
    «Assumptions» is a finding."""
    errors = [at_line(rel, p) for p in claims.problems("\n".join(lines), rel)]
    for i, line in enumerate(lines, 1):
        h = re.match(r"#+\s*(.+)", line)
        if h and starts(h.group(1).strip(), "business.section.assumptions"):
            errors.append(f"{rel}:{i}: section «{h.group(1).strip()}» — its items go to the section "
                          f"«{en('claim.section')}» as «[{en('claim.assumption')}] A<n> …»")
    ids, span = set(), claims.section_span(lines)
    for i in (range(span[0] + 1, span[1]) if span else ()):
        item = re.match(r"\s*[-*]\s+(.*)", lines[i])
        if not item or item.group(1).strip() in EMPTY:
            continue
        text = item.group(1).lstrip("*_ ")
        mark = claims.MARK.match(text)
        if not mark:
            errors.append(f"{rel}:{i + 1}: item of the section «{en('claim.section')}» without a mark "
                          f"(«[{en('claim.unverified')}]», «[{en('claim.estimate')}]», «[{en('claim.assumption')}] A<n>» …)")
        elif is_term(mark.group(1), "claim.assumption"):
            a = ASSUMPTION.match(text)
            if not report:
                errors.append(f"{rel}:{i + 1}: assumption — in the report's section «{en('claim.section')}» "
                              f"(conclusions.md, one list of A<n>)")
            elif not a:
                errors.append(f"{rel}:{i + 1}: assumption without id «[{en('claim.assumption')}] A<n> …»")
            elif a.group(1) in ids:
                errors.append(f"{rel}:{i + 1}: assumption {a.group(1)} — duplicate")
            else:
                ids.add(a.group(1))
    return ids, errors


def body_refs(lines, rel, assumptions):
    """An `A<n>` in the text outside the section and the tables (their «source» column — `check_table`) is an item of
    the report's section."""
    span = claims.section_span(lines) or (0, 0)
    return [f"{rel}:{i + 1}: {a} — not an item «[{en('claim.assumption')}] {a} …» of the report's section "
            f"«{en('claim.section')}»"
            for i, line in enumerate(lines) if not span[0] <= i < span[1] and not line.startswith("|")
            for a in dict.fromkeys(ASM_REF.findall(line)) if a not in assumptions]


def read_report(path, rel):
    """({assumption ids}, errors)."""
    if not path.is_file():
        return set(), [f"{rel}:1: no report (results/conclusions.md)"]
    lines = path.read_text(encoding="utf-8").split("\n")
    text = "\n".join(lines)
    # a value on the same line: `[ \t]*`, not `\s*` — an empty label line followed by text is a finding
    errors = [f"{rel}:1: no line «{en(k)}»" for k in ("business.report.period", "business.report.geo", "business.report.currency")
              if not re.search(rf"{rx(k)}\**[ \t]*[^\s*]", text)]
    if not re.search(rf"(?m)^\W*{rx('business.report.answer')}\**[ \t]*[^\s*]", text):
        errors.append(f"{rel}:1: no line «{en('business.report.answer')} <go | no-go | go if …> — <what it rests on>»")
    section, found = None, set()
    for i, line in enumerate(lines, 1):
        h = re.match(r"#+\s*(.+)", line)
        if h:
            section = h.group(1).strip().lower()
            found.add(section)
            continue
        item = re.match(r"\s*[-*]\s+(.*)", line)
        if item and section and starts(section, "business.section.findings") and not CONFIDENCE.search(item.group(1)):
            errors.append(f"{rel}:{i}: finding without «{en('business.confidence')}: {en('business.conf.high')} | "
                          f"{en('business.conf.medium')} | {en('business.conf.low')}»")
    if not any(starts(f, "business.section.findings") for f in found):
        errors.append(f"{rel}:1: no section «{en('business.section.findings')}»")
    assumptions, more = read_section(lines, rel, report=True)
    return assumptions, errors + more + body_refs(lines, rel, assumptions)


def check_shares(head, rows, rel):
    errors, share = [], col(head, "business.col.share")
    total = next(((i, c) for i, c in rows if is_total(c[0])), None)
    data = [(i, c, number(c[1])[0]) for i, c in rows if not is_total(c[0])]
    if total is None:
        return [f"{rel}:{rows[-1][0] if rows else 1}: no «{en('business.row.total')}» row"]
    s = sum(v for _, _, v in data if v is not None)
    t, digits = number(total[1][1])
    if t is None or not close(t, s, digits):
        errors.append(f"{rel}:{total[0]}: {en('business.row.total')} {total[1][1]} — recount gives {s:.{digits}f}")
    if not s:
        return errors
    for i, c, v in data + [(total[0], total[1], t)]:
        got, d = number(c[share])
        if v is not None and got is not None and not close(got, v / s * 100, d):
            errors.append(f"{rel}:{i}: {en('business.col.share')} {c[share]} of {c[0]} — recount gives {v / s * 100:.{d}f}")
    return errors


def check_growth(head, rows, rel):
    errors, g = [], col(head, "business.col.growth")
    if g < 2:
        return [f"{rel}:{rows[0][0] if rows else 1}: the «{en('business.col.growth')}» column has no two value columns before it"]
    for i, c in rows:
        a, b, (got, d) = number(c[g - 2])[0], number(c[g - 1])[0], number(c[g])
        if a and b is not None and got is not None and not close(got, (b / a - 1) * 100, d):
            errors.append(f"{rel}:{i}: {en('business.col.growth')} {c[g]} of {c[0]} — recount gives {(b / a - 1) * 100:.{d}f}")
    return errors


# unit-economics rows by the start of the label: term key or a literal (same in every language); order matters
UNIT_ROWS = ("business.row.capex_payback", "business.row.capex", "business.row.rampup", "business.row.breakeven",
             "business.row.contribution", "business.row.profit", "business.row.check", "business.row.sales",
             "business.row.days", "business.row.variable", "business.row.fixed", "business.row.revenue",
             "business.row.cogs", "business.row.margin", "arpu", "business.row.lifetime", "ltv/cac", "ltv", "cac",
             "business.row.payback")
REV, COGS, MARGIN, LIFE, PAYBACK = ("business.row.revenue", "business.row.cogs", "business.row.margin",
                                    "business.row.lifetime", "business.row.payback")
CHECK, SALES, DAYS, VAR, FIXED = ("business.row.check", "business.row.sales", "business.row.days",
                                  "business.row.variable", "business.row.fixed")
CONTRIB, PROFIT, BREAKEVEN, CAPEX, RAMP, CAPEX_PB = ("business.row.contribution", "business.row.profit",
                                                     "business.row.breakeven", "business.row.capex",
                                                     "business.row.rampup", "business.row.capex_payback")
POINT_ROWS = (FIXED, VAR, DAYS, CAPEX, RAMP, BREAKEVEN, CAPEX_PB)
SCENARIOS = ("business.col.pessimistic", "business.col.base", "business.col.optimistic")


def unit_row(cell):
    lab = label(cell)
    return next((k for k in UNIT_ROWS if (starts(lab, k) if "." in k else lab.startswith(k))), None)


def compute(v):
    """Rows computable from the given ones: {key: value} (results/README.md, #unit, #point)."""
    w = {}

    def g(k):
        return w.get(k, v.get(k))
    if all(k in v for k in (CHECK, SALES, DAYS)):
        w[REV] = v[CHECK] * v[SALES] * v[DAYS]
    if g(REV) and COGS in v:
        w[MARGIN] = (g(REV) - v[COGS]) / g(REV) * 100
    m = g(MARGIN)
    if m is not None and "arpu" in v and LIFE in v:
        w["ltv"] = v["arpu"] * m / 100 * v[LIFE]
    if g("ltv") is not None and v.get("cac"):
        w["ltv/cac"] = g("ltv") / v["cac"]
    if m and v.get("arpu") and "cac" in v:
        w[PAYBACK] = v["cac"] / (v["arpu"] * m / 100)
    if g(REV) is not None and VAR in v:
        w[CONTRIB] = g(REV) * (1 - v[VAR] / 100)
    if g(CONTRIB) is not None and FIXED in v:
        w[PROFIT] = g(CONTRIB) - v[FIXED]
    if FIXED in v and v.get(CHECK) and VAR in v and v[VAR] < 100 and v.get(DAYS):
        w[BREAKEVEN] = v[FIXED] / (v[CHECK] * (1 - v[VAR] / 100)) / v[DAYS]
    if CAPEX in v and (g(PROFIT) or 0) > 0:
        w[CAPEX_PB] = v.get(RAMP, 0) + v[CAPEX] / g(PROFIT)
    return w


def inputs(v):
    """Given rows that are not computed from others."""
    w = compute(v)
    return {k: x for k, x in v.items() if k not in w}


def values(rows, col):
    """{key: (line no, cells, value, digits)} of the unit rows in column `col`."""
    have = {}
    for i, c in rows:
        key = unit_row(c[0])
        if key and key not in have and col < len(c):
            v, d = number(c[col])
            if v is not None:
                have[key] = (i, c, v, d)
    return have


def compare(have, want, col, rel):
    return [f"{rel}:{i}: {c[0]} {c[col]} — recount gives {want[k]:.{d}f}"
            for k, (i, c, got, d) in have.items() if k in want and not close(got, want[k], d)]


def check_unit(head, rows, rel, ctx):
    val = col(head, "business.col.value")
    have = values(rows, val)
    v = {k: x[2] for k, x in have.items()}
    ctx["base"] = inputs(v)
    errors = compare(have, compute(v), val, rel)
    if CHECK in v:
        errors += [f"{rel}:{rows[-1][0]}: physical point without the row «{en(k)}» (results/unit-economics-point.md)"
                   for k in POINT_ROWS if k not in v]
    return errors


def check_scenarios(head, rows, rel, ctx):
    """Inputs of each scenario column override the base table; computed rows (source `calc`) are recounted."""
    errors, src = [], col(head, "business.col.source")
    calc = {f.lower() for f in forms("business.ref.calc")}
    is_calc = {i: any(r.strip().lower() in calc for r in c[src].split(",")) for i, c in rows}
    for key in SCENARIOS:
        k = col(head, key)
        have = values(rows, k)
        given = {x: h[2] for x, h in have.items() if not is_calc[h[0]]}
        if key == "business.col.base":
            errors += [f"{rel}:{h[0]}: {h[1][0]} {h[1][k]} — the base table says {ctx['base'][x]:g}"
                       for x, h in have.items() if not is_calc[h[0]] and x in ctx.get("base", {})
                       and not close(h[2], ctx["base"][x], h[3])]
        want = compute({**ctx.get("base", {}), **given})
        errors += compare({x: h for x, h in have.items() if is_calc[h[0]]}, want, k, rel)
    if not any(is_calc.values()):
        errors.append(f"{rel}:{rows[0][0] if rows else 1}: scenarios without a computed result row (source «{en('business.ref.calc')}»)")
    return errors


def check_sensitivity(head, rows, rel, ctx):
    """Driver ± change % of the base inputs → the result column (capex payback or payback)."""
    errors, change = [], col(head, "business.col.change")
    base = ctx.get("base", {})
    target = CAPEX_PB if CAPEX_PB in compute(base) else PAYBACK
    for i, c in rows:
        key, (pct, _) = unit_row(c[0]), number(c[change])
        if key not in base or pct is None:
            errors.append(f"{rel}:{i}: driver «{c[0]}» — not an input row of the base table, or change not a number")
            continue
        want = compute({**base, key: base[key] * (1 + pct / 100)}).get(target)
        got, d = number(c[2])
        if want is None and got is not None:
            errors.append(f"{rel}:{i}: {c[0]} {c[change]} — never pays back, the cell says {c[2]}")
        elif want is not None and (got is None or not close(got, want, d)):
            errors.append(f"{rel}:{i}: {c[0]} {c[change]} — recount gives {en(target)} {want:.{d}f}")
    return errors


def unit_of(header):
    return header.split(",", 1)[1].strip().lower() if "," in header else ""


def check_sizing(head, rows, rel, ctx):
    """TAM, SAM, SOM — top-down and bottom-up; TAM ≥ SAM ≥ SOM per method; gap of bottom-up against top-down."""
    errors, method, gap = [], col(head, "business.col.method"), col(head, "business.col.gap")
    vol = method + 1
    got = {}
    for i, c in rows:
        m = "td" if is_term(c[method], "business.method.top_down") else "bu" if is_term(c[method], "business.method.bottom_up") else None
        v = number(c[vol])[0]
        if m is None:
            errors.append(f"{rel}:{i}: method «{c[method]}» — not {en('business.method.top_down')} | {en('business.method.bottom_up')}")
        elif v is not None:
            got[(label(c[0]).upper(), m)] = (i, c, v)
            ctx["market"].append((v, unit_of(head[vol])))
    for lvl in ("TAM", "SAM", "SOM"):
        errors += [f"{rel}:{rows[0][0] if rows else 1}: {lvl} — no {en(k)} row" for m, k in
                   (("td", "business.method.top_down"), ("bu", "business.method.bottom_up")) if (lvl, m) not in got]
    for m in ("td", "bu"):
        for big, small in (("TAM", "SAM"), ("SAM", "SOM")):
            if (big, m) in got and (small, m) in got and got[(small, m)][2] > got[(big, m)][2]:
                errors.append(f"{rel}:{got[(small, m)][0]}: {small} {got[(small, m)][2]:g} > {big} {got[(big, m)][2]:g}")
    for lvl in ("TAM", "SAM", "SOM"):
        if gap is not None and (lvl, "bu") in got and (lvl, "td") in got and got[(lvl, "td")][2]:
            i, c, bu = got[(lvl, "bu")]
            want, (cell, d) = (bu / got[(lvl, "td")][2] - 1) * 100, number(c[gap])
            if cell is None or not close(cell, want, d):
                errors.append(f"{rel}:{i}: {en('business.col.gap')} of {lvl} {c[gap]} — recount gives {want:.{d}f}")
    return errors


def check_market_share(head, rows, rel, ctx):
    """Competitor shares: an «others» row; the total is a market total of market.md in the same unit."""
    errors = []
    if not any(is_term(c[0], "business.row.others") for _, c in rows):
        errors.append(f"{rel}:{rows[0][0] if rows else 1}: no «{en('business.row.others')}» row — shares of picked "
                      f"competitors are not market shares")
    total = next(((i, number(c[1])) for i, c in rows if is_total(c[0])), None)
    if total and total[1][0] is not None and not any(
            close(total[1][0], v, total[1][1]) and u == unit_of(head[1]) for v, u in ctx["market"]):
        errors.append(f"{rel}:{total[0]}: {en('business.row.total')} {total[1][0]:g} {unit_of(head[1])} — not a market "
                      f"total of market.md in the same unit")
    return errors


def check_table(head, rows, rel, ids, assumptions, today, months, ctx):
    errors = []
    short = [(i, c) for i, c in rows if len(c) < len(head)]
    errors += [f"{rel}:{i}: {len(c)} cells, header has {len(head)}" for i, c in short]
    rows = [r for r in rows if r not in short]
    src, date, unit = col(head, "business.col.source"), col(head, "business.col.date"), col(head, "business.col.unit")
    calc = {f.lower() for f in forms("business.ref.calc")}
    for i, c in rows:
        nums = [k for k, x in enumerate(c) if k not in (0, src, date) and number(x)[0] is not None]
        if not nums:
            continue
        refs = [r.strip() for r in c[src].split(",") if r.strip() and not re.match(rx("business.stale"), r.strip(), re.I)]
        if not refs:
            errors.append(f"{rel}:{i}: row «{c[0]}» has no source (S<n>, A<n> or {en('business.ref.calc')})")
        for r in refs:
            if SRC_ID.fullmatch(r) and r not in ids:
                errors.append(f"{rel}:{i}: source {r} — not in the task source list")
            elif ASM_ID.fullmatch(r) and r not in assumptions:
                errors.append(f"{rel}:{i}: assumption {r} — not an item «[{en('claim.assumption')}] {r} …» of the "
                              f"report's section «{en('claim.section')}»")
            elif not (SRC_ID.fullmatch(r) or ASM_ID.fullmatch(r) or r.lower() in calc):
                errors.append(f"{rel}:{i}: source «{r}» — not S<n>, A<n> or {en('business.ref.calc')}")
        cell = c[date].strip() if date is not None else ""
        if any(SRC_ID.fullmatch(r) for r in refs) and cell in EMPTY:
            errors.append(f"{rel}:{i}: row «{c[0]}» has no data date")
        elif cell not in EMPTY:
            errors += check_date(cell, f"{rel}:{i}", today, months, " ".join(c))
        if unit is not None:
            if c[unit].strip() in EMPTY:
                errors.append(f"{rel}:{i}: row «{c[0]}» has no unit («{en('business.col.unit')}» column)")
        else:
            errors += [f"{rel}:{i}: column «{head[k]}» — no unit after a comma" for k in nums if "," not in head[k]]
    name = rel.rsplit("/", 1)[-1]
    if col(head, "business.col.share") is not None:
        errors += check_shares(head, rows, rel)
        if name == "market.md":
            t = next((number(c[1])[0] for _, c in rows if is_total(c[0])), None)
            ctx["market"] += [] if t is None else [(t, unit_of(head[1]))]
        if name == "competitors.md":
            errors += check_market_share(head, rows, rel, ctx)
    if col(head, "business.col.growth") is not None:
        errors += check_growth(head, rows, rel)
    if col(head, "business.col.level") == 0 and col(head, "business.col.method") is not None:
        ctx["kinds"].add("sizing")
        errors += check_sizing(head, rows, rel, ctx)
    if col(head, "business.col.format") is not None:
        ctx["kinds"].add("positioning")
    if col(head, "business.col.metric") == 0 and col(head, "business.col.value") is not None:
        ctx["kinds"].add("unit")
        errors += check_unit(head, rows, rel, ctx)
    if col(head, "business.col.metric") == 0 and all(col(head, k) is not None for k in SCENARIOS):
        ctx["kinds"].add("scenarios")
        errors += check_scenarios(head, rows, rel, ctx)
    if col(head, "business.col.driver") == 0 and col(head, "business.col.change") is not None:
        ctx["kinds"].add("sensitivity")
        errors += check_sensitivity(head, rows, rel, ctx)
    return list(dict.fromkeys(errors))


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
    rel = lambda p: p.relative_to(root).as_posix()  # noqa: E731
    files = [task / f for f in TABLE_FILES if (task / f).is_file()]
    if not files:
        print(f"no result tables in {rel(task)} ({', '.join(TABLE_FILES)}) — nothing to check, not run")
        return 2
    env = os.environ.get("BUSINESS_TODAY")
    today = datetime.date.fromisoformat(env) if env else datetime.date.today()
    months = threshold(task)
    ctx = {"market": [], "kinds": set()}
    ids, errors = read_sources(task / "sources.md", rel(task / "sources.md"), today, months)
    assumptions, more = read_report(task / "conclusions.md", rel(task / "conclusions.md"))
    errors += more
    count, need = 0, {"market.md": ("sizing", "market sizing table «level | method | volume, <unit> | gap, % | source»"),
                      "competitors.md": ("positioning", "positioning table with a «format» column"),
                      "unit-economics.md": ("scenarios", "scenario table «metric | pessimistic | base | optimistic»")}
    for f in files:
        ctx["kinds"] = set()
        lines = f.read_text(encoding="utf-8").split("\n")
        errors += read_section(lines, rel(f), report=False)[1] + body_refs(lines, rel(f), assumptions)
        for _, head, rows in tables(lines):
            if col(head, "business.col.source") is not None:
                count += 1
                errors += check_table(head, rows, rel(f), ids, assumptions, today, months, ctx)
        if f.name in need and need[f.name][0] not in ctx["kinds"]:
            errors.append(f"{rel(f)}:1: no {need[f.name][1]} (results/README.md)")
        if f.name == "unit-economics.md" and "sensitivity" not in ctx["kinds"]:
            errors.append(f"{rel(f)}:1: no sensitivity table «driver | change, % | <result> | source» (results/README.md)")
    if not count:
        print(f"{', '.join(rel(f) for f in files)} have no table with a «{en('business.col.source')}» column — nothing to check, not run")
        return 2
    for e in errors + WARNINGS:
        print(e)
    print(f"tables: {count}, sources: {len(ids)}, data age threshold: {months} months, problems: {len(errors)}, "
          f"warnings: {len(WARNINGS)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
