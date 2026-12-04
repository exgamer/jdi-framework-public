#!/usr/bin/env python3
"""Facts in a non-code result and their source snapshots (`approaches/process/sources.md`, «Snapshots»).

  facts.py scan <file|dir>... [--any] [--changed] [--limit N]
  facts.py check <project root> <key> [--online] [--changed] [--limit N]
  facts.py verdict <project root> <key>

Fact: number with unit/currency/% (`12,5 %`, `$3 млн`, `40 000 users`; not after `≥ ≤ < >`), number in a
cell of a table with a column `source`, past year or date (a future one is a plan), quote «…»/"…" of 6+
words. Marked line: `S<n>` (snapshot `{TASKS}/<key>/sources/S<n>.md`), `A<n>` (assumption), `calc`,
`script: <path>` (a number a task script prints), `unverified`, `no data`. Skipped: headings, code, URLs, table header rows, sections `Sources` and «Unverified and inexact». Russian forms of the
marks, columns and headings are accepted too (tools/lang/terms.py, `facts.*`). A dir: `*.md` except service files (spec, brief, requirements,
answers, factcheck, critique, review, state, rules-log, usage, checks, sources.md) and `sources/`. `--changed` — also
`.md` files changed or new in git outside task folders (either layout), `.jdi/`, `.claude/`, `.opencode/` and the project doc `AGENTS.md` with its bridge `CLAUDE.md` (results in project files:
chapters, README).

scan — facts without a mark; in a prose line, a number with its unit that a marked line of the same file holds as the
same pair (a text repeating its own sourced table) — not a new fact; a table row, a bare number, a date, a year, a quote —
never covered so. `--any` — any facts at all (does the chain need `factcheck`).
check — in the task result: every `S<n>` has a snapshot (header `url:` or `source: user` — the user's input, `accessed:
YYYY-MM-DD`, `data:`, then `---`, then the fragment verbatim); a quote on an `S<n>` line is in its snapshot (spaces and
quote marks normalized; edge `…` allowed); a number on an `S<n>` line is in its snapshot (digit separators normalized);
`script: <path>` exists (from the task folder or project root); a fact `no`/`not verified` in `factcheck.md` is still in
the result outside the section «Unverified and inexact» (`claims.section_span`; inside it — no finding); a quote ending mid-sentence in its snapshot without `…` — truncated (a cut can reverse the
meaning: `…` and the fact-checker reads the context). Warning (exit unaffected): a snapshot whose `data:` period is older
than the data age (`Data age: <N> months` in the task's requirements.md, default 36 — `sources.md#fresh`) and no `stale:`
in its header or on a result line citing it (`source-stale`). `--online` — each snapshot URL opens (HEAD, then GET, 10 s; certificates — the system store plus `certifi`; no issuer
certificate on this machine — a warning, not a finding; an expired, self-signed or wrong-host one — a finding); without it
no network. check does not look for unmarked facts — that is scan.

verdict — before a `critic` or `review` step after `factcheck`: the last «Verdict:» line of `factcheck.md` is VERIFIED
(NOT VERIFIED — exit 1: the first verdict — fix the facts, then `factcheck` on the changed lines; a later one — the fix
was not re-checked), and no result line citing `S<n>` changed after `factcheck.md` was written. The first verdict call
after `factcheck.md` changes records hashes of the cited lines (`.jdi/state/facts-<key>.json`, with the hash of
`factcheck.md`); a later call with the same `factcheck.md` — a cited line new, changed or removed since — exit 1:
`factcheck` again on those lines. No `factcheck.md` — 0.

Output: `file:line: message`, at most --limit (20) lines, the rest as a count. Example:
  {TASKS}/T1/report.md:12: 4,2, 2025 — no source mark (S<n>, A<n>, calc)
Nothing found — a line «facts: 0 findings». Exit: 0 — clean (scan: no unmarked facts / no facts with --any); 1 — findings;
2 — path or task missing.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import urllib.request
from decimal import Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "guard"))
import claims  # noqa: E402
from terms import en, forms, rx  # noqa: E402
from workdir import TASKS_REL, state_path, task_dir, task_prefixes  # noqa: E402

SERVICE = {"spec.md", "brief.md", "requirements.md", "answers.md", "factcheck.md", "critique.md", "review.md", "state.md",
           "rules-log.md", "usage.md", "sources.md", "checks.md"}
LIMIT = 20  # findings printed (`--limit`); the rest — a count
OUTSIDE = (*task_prefixes(), ".jdi/", ".claude/", ".opencode/", "AGENTS.md", "CLAUDE.md")  # the project doc and its bridge — not a result
SOURCE_SECTION = re.compile(rf"^#{{1,6}}\s*{rx('facts.sources-section')}\b", re.I)
SID = re.compile(r"\bS(\d+)\b")
SCRIPT = re.compile(rf"\b{rx('facts.script')}:\s*`?([\w./-]+)", re.I)
MARK = re.compile(rf"\bS\d+\b|\bA\d+\b|{rx('facts.calc', 'claim.unverified', 'facts.no-data')}|{SCRIPT.pattern}", re.I)
UNVERIFIED = re.compile(rx("claim.unverified"), re.I)
SOURCE_COLUMN = re.compile(rx("facts.source-column"), re.I)
NOT_CONFIRMED = {f.casefold() for k in ("facts.outcome-no", "facts.outcome-not-verified") for f in forms(k)}
SP = "[    ]"
NUM = rf"\d{{1,3}}(?:{SP}\d{{3}})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?"
UNIT = (r"%|‰|₽|₸|€|£|\$|руб\w*|тенге|долл\w*|евро|usd|eur|rub|kzt|трлн|млрд|млн|тыс\w*|trillion|billion|million|"
        r"thousand|bn|mln|чел\w*|пользовател\w*|users?|customers?|клиент\w*|компани\w*|compan\w+|шт|раза?|times|"
        r"кг|тонн\w*|км|ч|час\w*|мин|сек|kg|tons?|tonnes?|km|pcs|hours?|minutes?|seconds?|гб|мб|тб|gb|mb|tb|п\.?\s?п\.?|pp")
WITH_UNIT = re.compile(rf"(?:[$€£₽₸]{SP}?)({NUM})|({NUM}){SP}?(?:{UNIT})(?![\w])", re.I)
DATE = re.compile(r"\b((?:19|20)\d{2})(?:-(\d{2})(?:-(\d{2}))?)?\b|\b\d{1,2}\.\d{1,2}\.((?:19|20)\d{2})\b")
QUOTE = re.compile(r"«([^»]+)»|\"([^\"]+)\"|“([^”]+)”|„([^“”]+)[“”]")
STRIP = re.compile(r"`[^`]*`|\]\([^)]*\)|https?://\S+|<!--.*?-->|<[^>]+>")
TABLE_SEP = re.compile(r"^\s*\|[\s|:-]+\|?\s*$")
HEADER = ("url", "accessed", "data")
ELLIPSIS = re.compile(r"^\s*(?:…|\.\.\.)\s*|\s*(?:…|\.\.\.)\s*$")
CLAUSE_END = re.compile(r'^"?\)?\s*(?:[.;:!?…]|$)')
AGE = 36  # months, sources.md#fresh
DATA_AGE = re.compile(rx("facts.data-age") + r":\s*(\d+)", re.I)
STALE = re.compile(rf"\b{rx('facts.stale')}\s*:", re.I)


def quotes(text: str) -> list[str]:
    return [q for g in QUOTE.findall(text) for q in g if q and len(re.findall(r"\w+", q)) >= 6]


def unit_numbers(text: str) -> list[str]:
    """Numbers with unit; a target or threshold (`≥ 95 %`, `< 2 s`) is not a fact."""
    return [m.group(1) or m.group(2) for m in WITH_UNIT.finditer(text)
            if not re.search(r"[≥≤<>]\s*$", text[:m.start()])]


def dates(text: str) -> list[str]:
    """Past dates only: a future date is a plan, not a fact."""
    today, out = datetime.date.today(), []
    for m in DATE.finditer(text):
        y, mo, d = m.group(1) or m.group(4), m.group(2), m.group(3)
        key = (int(y), int(mo or 0), int(d or 0))
        if key <= (today.year, today.month if mo else 0, today.day if d else 0):
            out.append(m.group(0))
    return out


def cells_numbers(line: str) -> list[str]:
    out = []
    for c in line.strip().strip("|").split("|")[1:]:
        c = c.strip().strip("*")
        m = re.fullmatch(rf"[~≈<>]?\s*[$€£₽₸]?\s*({NUM})\s*(?:{UNIT})?", c, re.I)
        if m and not re.fullmatch(r"(19|20)\d{2}", m.group(1)):
            out.append(m.group(1))
    return out


def lines_of(path: Path):
    """(line no, text, is data-table row) — lines that can hold facts; a data table has a column `source`."""
    fence, section_skip, table, data, head = False, False, False, False, ""
    all_lines = path.read_text(encoding="utf-8", errors="replace").split("\n")
    span = claims.section_span(all_lines) or (0, 0)  # the section of unverified items holds no facts to source
    for i, raw in enumerate(all_lines, 1):
        if raw.lstrip().startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence or span[0] <= i - 1 < span[1]:
            continue
        if raw.startswith("#"):
            section_skip = bool(SOURCE_SECTION.match(raw))
            table = False
            continue
        if section_skip or not raw.strip():
            table = raw.strip().startswith("|") and table
            continue
        if raw.lstrip().startswith("|"):
            if TABLE_SEP.match(raw):
                table, data = True, bool(SOURCE_COLUMN.search(head))
                continue
            if not table:  # header row
                head = raw
                continue
            yield i, STRIP.sub(" ", raw), data
            continue
        table = False
        yield i, STRIP.sub(" ", raw), False


def facts(text: str, row: bool) -> list[str]:
    return ([f"«{q}»" for q in quotes(text)] + unit_numbers(text) + (cells_numbers(text) if row else [])
            + dates(text))


def files(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    return sorted(p for p in target.rglob("*.md")
                  if p.name not in SERVICE and "sources" not in p.relative_to(target).parts[:-1])


def changed(root: Path) -> list[Path]:
    """`.md` changed or new in git, outside task folders and install folders: results written into project files."""
    r = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "-uall"], capture_output=True, text=True)
    out = []
    for line in r.stdout.splitlines():
        path = line[3:].split(" -> ")[-1].strip('"')
        if path.endswith(".md") and not path.startswith(OUTSIDE) and (root / path).is_file():
            out.append(root / path)
    return out


PAIR = re.compile(rf"([$€£₽₸]){SP}?({NUM})|({NUM}){SP}?({UNIT})(?![\w])", re.I)


def pairs(text: str) -> set[tuple[str, str]]:
    """(canonical number, unit) of every number written with its unit or currency in a prose line."""
    out = set()
    for m in PAIR.finditer(text):
        num, unit = (m.group(2), m.group(1)) if m.group(1) else (m.group(3), m.group(4))
        out |= {(n, unit.lower()) for n in norm_number(num)}
    return out


def row_pairs(text: str) -> set[tuple[str, str]]:
    """A facts-table row: (number, unit) — a cell's own unit, else the label's unit after its last comma («discount, %»)."""
    cells = [c.strip().strip("*") for c in text.strip().strip("|").split("|")]
    label_unit = cells[0].rsplit(",", 1)[1].strip().lower() if cells and "," in cells[0] else ""
    out = set()
    for c in cells[1:]:  # only a cell that is a number (with its own unit or bare) — not a source cell with a date in it
        if not re.fullmatch(rf"[~≈]?\s*[$€£₽₸]?\s*(?:{NUM})\s*(?:{UNIT})?", c, re.I):
            continue
        own = pairs(c)
        out |= own or ({(n, label_unit) for x in re.findall(NUM, c) for n in norm_number(x)} if label_unit else set())
    return out


def repeated(text: str, found: list[str], marked: set[tuple[str, str]]) -> bool:
    """A prose line whose every fact is a number with its unit that a marked line of the same file holds as the same pair
    (an ad repeating its own sourced table: «20 %» ← «discount, % | 20 | S1»); a bare number, a date, a year, a quote,
    the same number with another unit — never."""
    mine = pairs(text)
    every_item = all(not item.startswith("«") and not re.fullmatch(r"(?:19|20)\d\d", item.strip())
                     and any(n in norm_number(item) for n, _ in mine) for item in found)
    return every_item and bool(mine) and mine <= marked


def scan(targets: list[Path], any_fact: bool, base: Path) -> list[str]:
    """Facts without a mark; in a prose line, a number with its unit that a marked line of the same file holds as the same pair
    (a text repeating its own sourced table — an ad, a summary) is that fact again: not a finding (`repeated`). `--any` — every fact."""
    out = []
    for f in dict.fromkeys(f for t in targets for f in (files(t) if t.is_dir() else [t])):
        rows = list(lines_of(f))
        marked = {pr for _, text, row in rows if re.search(r"\bS\d+\b", text) and not UNVERIFIED.search(text)
                  for pr in (row_pairs(text) if row else pairs(text))}  # only a sourced line: not A<n>, calc, unverified
        for i, text, row in rows:
            found = facts(text, row)
            if found and not any_fact and not row and not MARK.search(text) and repeated(text, found, marked):
                continue  # a data-table row needs its own source — never covered by another row
            if found and (any_fact or not MARK.search(text)):
                what = "fact" if any_fact else "no source mark (S<n>, A<n>, calc)"
                out.append(f"{rel(f, base)}:{i}: {', '.join(found[:3])} — {what}")
    return out


def rel(p: Path, base: Path) -> str:
    try:
        return str(p.resolve().relative_to(base.resolve()))
    except ValueError:
        return str(p)


def norm_text(s: str) -> str:
    s = re.sub(r"[«»“”„\"'‘’]", '"', s.replace("*", ""))
    return re.sub(r"\s+", " ", s).strip()


def norm_number(s: str) -> set[str]:
    """Canonical forms: `1 200,5` → {1200.5}; `1,500` → {1500, 1.5} (ambiguous)."""
    s = re.sub(SP, "", s)
    if "," in s and "." in s:
        cands = [s.replace(",", "")] if s.rfind(".") > s.rfind(",") else [s.replace(".", "").replace(",", ".")]
    elif "," in s:
        cands = [s.replace(",", ".")] + ([s.replace(",", "")] if re.fullmatch(r"\d{1,3}(,\d{3})+", s) else [])
    else:
        cands = [s]
    out = set()
    for c in cands:
        try:
            out.add(format(Decimal(c).normalize(), "f"))
        except InvalidOperation:
            pass
    return out


def read_snapshot(path: Path) -> tuple[dict, str, list[str]]:
    """(header, body, problems)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    head, sep, body = text.partition("\n---")
    if not sep:
        return {}, text, ["no header: `url:`, `accessed:`, `data:`, then `---`"]
    meta = {}
    for line in head.split("\n"):
        k, _, v = line.partition(":")
        if k.strip().lower() in HEADER:
            meta[k.strip().lower()] = v.strip()
    user = re.search(r"^source:\s*user\b", head, re.I | re.M)
    probs = [f"header without `{k}:`" + (" (or `source: user`)" if k == "url" else "")
             for k in HEADER if not meta.get(k) and not (k == "url" and user)]
    acc = meta.get("accessed", "")
    if acc:
        try:
            if datetime.date.fromisoformat(acc) > datetime.date.today():
                probs.append("`accessed:` in the future")
        except ValueError:
            probs.append("`accessed:` — YYYY-MM-DD")
    return meta, body, probs


def snapshot_numbers(text: str) -> set[str]:
    return {n for m in re.findall(NUM, text) for n in norm_number(m)}


def factcheck_rows(path: Path) -> list[tuple[str, str]]:
    """(file:line, fact) of rows with outcome `no`/`not verified` (Russian forms too)."""
    out = []
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        if not line.startswith("|") or TABLE_SEP.match(line):
            continue
        cells = [c.strip().strip("*`") for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and any(c.casefold() in NOT_CONFIRMED for c in cells[2:]):
            out.append((cells[0], cells[1]))
    return out


VERDICT = re.compile(rf"^\W*{rx('report.verdict')}\W*:?\s*\**\s*(.+)", re.I)
NOT_FINAL = re.compile(rx("report.v.not_verified"), re.I)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()[:16]


def cited(task: Path, project: Path) -> dict[str, str]:
    """{hash of «file + line text»: «file:line»} — result lines citing `S<n>` (the files `check` reads)."""
    out = {}
    for f in files(task):
        r = rel(f, project)
        for i, text, _ in lines_of(f):
            if SID.search(text):
                out.setdefault(digest(f"{r}\0{text.strip()}"), f"{r}:{i}")
    return out


def changed_since(task: Path, project: Path, key: str, fc: Path) -> list[str]:
    """Cited lines changed since the factcheck.md version seen first; a new factcheck.md — record, nothing found."""
    store, now = state_path(project, f"facts-{key}.json"), cited(task, project)
    mark = digest(fc.read_text(encoding="utf-8", errors="replace"))
    try:
        seen = json.loads(store.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        seen = None
    if not isinstance(seen, dict) or seen.get("factcheck") != mark or not isinstance(seen.get("lines"), list):
        try:
            store = state_path(project, f"facts-{key}.json", write=True)
            store.write_text(json.dumps({"factcheck": mark, "lines": sorted(now)}) + "\n", encoding="utf-8")
        except OSError:
            pass
        return []
    old = set(seen["lines"])
    tail = "after factcheck.md was written — run factcheck on the changed lines before critic/review"
    out = [f"{where}: a line citing S<n> new or changed {tail}" for h, where in now.items() if h not in old]
    gone = len(old - set(now)) - len(out)  # a changed line — one new above and one gone: count the removals only
    if gone > 0:
        out.append(f"{rel(fc, project)}:1: {gone} line(s) citing S<n> removed {tail}")
    return out


def task_folder(project: Path, key: str) -> Path | None:
    """The task folder of the key; not a task key or no folder — None."""
    try:
        task = task_dir(project, key)
    except ValueError:
        return None
    return task if task.is_dir() else None


def verdict(project: Path, key: str) -> list[str] | None:
    """[finding] when the last verdict line of factcheck.md is NOT VERIFIED or a cited result line changed after it;
    [] — final or no file; None — no task."""
    task = task_folder(project, key)
    if task is None:
        return None
    path = task / "factcheck.md"
    if not path.is_file():
        return []
    found = []
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
        m = VERDICT.match(line)
        if m:
            found.append((i, m.group(1)))
    out = changed_since(task, project, key, path)
    if found and NOT_FINAL.search(found[-1][1]):
        why = ("fix the facts with [ERROR], then run factcheck on the changed lines" if len(found) == 1 else
               "the fix (a fact added, changed or removed) was not re-checked: run factcheck on the changed lines")
        out.insert(0, f"{rel(path, project)}:{found[-1][0]}: last verdict not verified — {why} before critic/review")
    return out


NO_CA = "unable to get local issuer certificate"  # this machine has no CA for it — expired, wrong host, self-signed: the source's


def tls_context():
    """The system CA store, plus `certifi`'s bundle when installed (Python from python.org on macOS has no system store)."""
    import ssl
    ctx = ssl.create_default_context()
    try:
        import certifi  # noqa: PLC0415 — optional
        ctx.load_verify_locations(certifi.where())
    except (ImportError, OSError):
        pass
    return ctx


def opens(url: str) -> str | None:
    err = "status 400+"
    ctx = tls_context()
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": "jdi-facts"})
            with urllib.request.urlopen(req, timeout=10, context=ctx) as r:  # noqa: S310 — only with --online
                if r.status < 400:
                    return None
        except Exception as e:  # noqa: BLE001 — any failure means «not opened»
            err = str(e)
    return err


def quote_problem(q: str, bodies: list[str]) -> str | None:
    """None — verbatim and ends at a clause boundary (or carries `…`); otherwise the problem."""
    core = ELLIPSIS.sub("", norm_text(q))
    hits = [b[b.index(core) + len(core):] for b in bodies if core in b]
    if not hits:
        return "not verbatim in"
    if core != norm_text(q) or re.search(r"[.;:!?…]$", core) or any(CLAUSE_END.match(h) for h in hits):
        return None
    return "truncated mid-sentence without «…» (a cut can reverse the meaning) in"


def months_old(data: str, today: datetime.date) -> int | None:
    """Age in months of the end of a `data:` period (`2024`, `2024-03`, `2023–2024`); None — no year in it."""
    found = [(int(y), int(m or 12)) for y, m in re.findall(r"\b((?:19|20)\d{2})(?:-(\d{2}))?\b", data)]
    if not found:
        return None
    y, m = max(found)
    return (today.year - y) * 12 + today.month - m


def stale(task: Path, project: Path, snaps: dict, results: list[Path]) -> list[str]:
    """`source-stale`: snapshots older than the data age without a `stale:` mark (header or a citing result line)."""
    req = task / "requirements.md"
    m = req.is_file() and DATA_AGE.search(req.read_text(encoding="utf-8", errors="replace"))
    age, today, out = int(m.group(1)) if m else AGE, datetime.date.today(), []
    marked = {s for f in results for _, text, _ in lines_of(f) if STALE.search(text) for s in SID.findall(text)}
    for sid, (meta, _, _) in snaps.items():
        old = months_old(meta.get("data", ""), today)
        head = (task / "sources" / f"{sid}.md").read_text(encoding="utf-8", errors="replace").partition("\n---")[0]
        if old is not None and old > age and not STALE.search(head) and sid[1:] not in marked:
            out.append(f"{rel(task / 'sources' / f'{sid}.md', project)}:1: data «{meta['data']}» older than {age} months, "
                       f"no «stale: <reason>» (source-stale, warning)")
    return out


def check(project: Path, key: str, online: bool, more: list[Path] = ()) -> tuple[list[str], list[str]] | None:
    task = task_folder(project, key)
    if task is None:
        return None
    snaps_dir, out, warn, snaps = task / "sources", [], [], {}
    for p in sorted(snaps_dir.glob("S*.md")) if snaps_dir.is_dir() else []:
        meta, body, probs = read_snapshot(p)
        snaps[p.stem] = (meta, norm_text(body), snapshot_numbers(p.read_text(encoding="utf-8", errors="replace")))
        out += [f"{rel(p, project)}:1: {m}" for m in probs]
        if online and meta.get("url"):
            err = opens(meta["url"])
            if err and NO_CA in err.lower():  # the machine, not the source: a warning, the URL stays unchecked
                warn.append(f"{rel(p, project)}:1: {meta['url']} — not checked: no issuer certificate — this Python has no CA "
                            f"bundle (install `certifi`) or the server sends an incomplete chain")
            elif err:
                out.append(f"{rel(p, project)}:1: {meta['url']} does not open ({err[:80]}) — not verified")
    results = files(task) + [f for f in more if f not in files(task)]
    warn += stale(task, project, snaps, results)
    for f in results:
        for i, text, row in lines_of(f):
            where = f"{rel(f, project)}:{i}"
            for sp in SCRIPT.findall(text):
                if not ((task / sp).exists() or (project / sp).exists()):
                    out.append(f"{where}: script: {sp} — no such file (task folder or project root)")
            ids = [f"S{n}" for n in SID.findall(text)]
            if not ids:
                continue
            missing = [s for s in ids if s not in snaps]
            out += [f"{where}: {s} — no snapshot sources/{s}.md" for s in dict.fromkeys(missing)]
            have = [snaps[s] for s in ids if s in snaps]
            if not have:
                continue
            for q in quotes(text):
                problem = quote_problem(q, [body for _, body, _ in have])
                if problem:
                    out.append(f"{where}: quote «{q[:60]}» — {problem} {', '.join(ids)}")
            for n in unit_numbers(text) + (cells_numbers(text) if row else []):
                if not any(norm_number(n) & nums for _, _, nums in have):
                    out.append(f"{where}: number {n} — not in {', '.join(ids)}")
    for at, fact in factcheck_rows(task / "factcheck.md"):
        needle = norm_text(fact.strip("«»\"")).lower()
        if len(needle) < 3:
            continue
        for f in results:
            body = f.read_text(encoding="utf-8", errors="replace").split("\n")
            span = claims.section_span(body) or (0, 0)
            for i, line in enumerate(body, 1):
                if needle in norm_text(line).lower() and not span[0] <= i - 1 < span[1]:
                    out.append(f"{rel(f, project)}:{i}: «{fact[:60]}» — factcheck.md {at}: no/not verified; "
                               f"move it to the section «{en('claim.section')}» or delete")
    return out, warn


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("path", nargs="+")
    s.add_argument("--any", action="store_true")
    s.add_argument("--changed", action="store_true")
    s.add_argument("--limit", type=int, default=LIMIT)
    c = sub.add_parser("check")
    c.add_argument("project")
    c.add_argument("key")
    c.add_argument("--online", action="store_true")
    c.add_argument("--changed", action="store_true")
    c.add_argument("--limit", type=int, default=LIMIT)
    v = sub.add_parser("verdict")
    v.add_argument("project")
    v.add_argument("key")
    v.set_defaults(limit=LIMIT)
    a = ap.parse_args()
    warn = []
    if a.cmd == "scan":
        targets = [Path(p) for p in a.path]
        lost = [str(t) for t in targets if not t.exists()]
        if lost:
            print(f"{', '.join(lost)}: not found")
            return 2
        found = scan(targets + (changed(Path.cwd()) if a.changed else []), a.any, Path.cwd())
    elif a.cmd == "verdict":
        found = verdict(Path(a.project), a.key)
        if found is None:
            print(f"{TASKS_REL}/{a.key}/ not found in {a.project}")
            return 2
    else:
        res = check(Path(a.project), a.key, a.online, changed(Path(a.project)) if a.changed else [])
        if res is None:
            print(f"{TASKS_REL}/{a.key}/ not found in {a.project}")
            return 2
        found, warn = res
    shown = found + warn
    for line in shown[:a.limit]:
        print(line)
    if len(shown) > a.limit:
        print(f"… {len(shown) - a.limit} more — all: --limit {len(shown)}")
    print(f"facts: {len(found)} finding(s)" + (f", {len(warn)} warning(s)" if warn else ""))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
