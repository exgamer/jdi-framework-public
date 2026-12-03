#!/usr/bin/env python3
"""Check of a task plan `{TASKS}/<key>/plan.md` before developers start (`approaches/process/planning.md`, «Waves»).

  plan.py check <plan.md> [--project P]   code 0 — ok, 1 — findings, 2 — no task table
  plan.py check <plan.md> --draft         the architect after writing: no «Now» line required (now=False)
  plan.py groups <plan.md>                small rows of one surface and wave — one agent each group (planning.md, «Team»)
  library: problems(path, project, now) — the findings (result.py, architect acceptance: now=False); delta_lines(task dir)
           — the one `delta.md` parser (type `contract` / `sync`), delta_open, delta_sections — lines not closed, section names
           missing from design.md, delta_early — a delta run inside a stage without a `contract` line (planning.md#delta)

Task table — rows `| id | task | files | context | depends on | wave | status |` (Russian column names too,
`tools/lang/terms.py`). Findings:
- two tasks with overlapping files, neither depending on the other (directly or through a chain) — they would run
  at the same time in one working tree;
- a dependency on a task missing from the table; a dependency cycle;
- the «Now» line in the head (before the task table) is missing (the orchestrator writes it, `planning.md`), off the
  `tools/journal/journal.py` format (`NOW_RE`) or not single;
- a row without files or a QA/review row: a plan row is a development task, QA and review are chain phases;
- files by a pattern (`*`, `?`, `**`, `...`) instead of exact paths;
- «context» mark `builds after: T…` (a signature change fixed by those tasks): a listed task is unknown or does not depend
  on the marked one (directly or through a chain);
- `threats.md` next to the plan: a measure `Th…` no task row names (`threats: Th…` in «context», ranges `Th2–Th4`);
- `requirements.md` next to the plan and an `AC: AC1, AC3–AC5` mark in «context» of any row (the AC the task closes): an
  AC of `requirements.md` no row closes, a mark naming an AC missing from it (a plan without `AC:` marks — not checked);
- «status» missing or not pending / in progress / done / deferred / blocked (`planning.md`, «How to cut»);
- `design.md` next to the plan: a «context» mark `design: <Section>` names no `## ` or `### ` heading of it (verbatim names, backticks in either ignored; a section added later — a `### ` subsection under a template `## `; a heading with `:` or `,` — as is: comma-separated parts that together make a heading are one name);
- the header (before the table, skills/jdi-architect, Step 4): no task kind or one off feature / fix / refactor / migrate, no
  size or one off the row count (S — 1–3, M — up to 10, L — more), no `estimate:` line or one not of `estimate.py`
  (`tools/usage/session.py` EST_TOK reads it);
- a row adding a dependency (`go get`, a version, «dependency» in the task) with `go.mod` / `composer.json` /
  `package.json` and without its lock file in the same row (planning.md, «How to cut»);
- a row with a migration (a `migrat…` file, not a test file, or the word in the task — unless `design.md` next to the plan
  has no «DB schema» section) and no line «DB schema: yes» in `answers.md` next to the plan (skills/jdi, Phase 2: a migration only after the user's «yes» to the schema; architect acceptance and `--draft`
  (`now=False`) before Phase 2 — no «DB schema» line, no «Decisions» answers in `answers.md`, no «Now» line — not checked); a row with status `blocked`
  (waits for an external prerequisite, does not start) — not yet.
Notes (not findings): with the project root — a row sharing at least half its words (file names, task text; words in
more than half of past rows dropped) with a past plan row whose spend was heavy (`tools/metrics/stats.py` `row_tokens`, `heavy_fence`: above Q3 + 1.5 × IQR of
the project's past rows; under 6 past rows — silent) — split it; up to 3 lines.
Ids with a letter suffix (`ACC1`, `ThC1` — numbering not crossing other branches) count as their own ids. A table cell may
hold an escaped `\\|` — it does not split the row.
With `--project <project root>` and a project model config (`.jdi/models.json`, `approaches/process/models.md`,
«Task size») — also by the model card of the code role: row files as text, not paths (`tariff module of all layers`) —
the limit cannot be checked; row files (without tests) and layers (by the map) above `task_limit`, lines of existing
files above `task_limit.lines`; for a model with `rules: pack` — the task's rules and context pack
(`tools/context/pack.py`) does not fit the window: the mandatory rules part above `pack_budget` or the context without
«Layer contracts» above the rest of the window (`models.role_budget`: window − output − reserve − runtime fixed part − rules pack). No config — as
without `--project`.
Files — exact paths separated by commas, `{a,b}` expanded; a pattern (`*`, `?`, `**`, `...`) — a finding: the list goes
to `selfcheck.py --files` and the role-finish gate; a directory path — everything in it. Overlap errs on the side of excess: in doubt — they overlap. A code
dependency (a signature from another task) is invisible to the script — the architect writes it in «depends on».
"""
from __future__ import annotations
import argparse
import os
import re
import sys
from fnmatch import fnmatchcase
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
from journal import NOW_LINE, NOW_RE  # noqa: E402
from terms import en, is_term, rx, starts, which  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
import workdir  # noqa: E402 — the task folder

RANGE = re.compile(r"^([A-Za-z]+)(\d+)\s*[–—-]\s*(?:[A-Za-z]+)?(\d+)$")
CYR = str.maketrans("ТтАаВЕеКМНОоРрСсХх", "TtAaBEeKMHOoPpCcXx")  # Cyrillic letters that look Latin, in task ids
COLS = ("plan.col.id", "plan.col.files", "plan.col.deps")
BUILDS_AFTER = re.compile(rf"{rx('plan.builds-after')}\s*:\s*((?:[A-Za-zТ]+\d+[a-z]?(?:\s*[,–—-]\s*)?)+)", re.I)
PHASE_ROW = re.compile(rf"^\W*{rx('plan.phase-row')}(?!\w)", re.I)
TH = re.compile(r"\b(Th[A-Z]{0,3})(\d+)(?:\s*[–—-]\s*(?:Th[A-Z]{0,3})?(\d+))?")  # Th3, ThC1 (a branch's own numbering)
AC = re.compile(r"\b(AC[A-Z]{0,3})-?(\d+)(?:\s*[–—-]\s*(?:AC[A-Z]{0,3}-?)?(\d+))?")  # AC3, ACC1
AC_DEF = re.compile(r"^[\s>*|#-]*(?:\d+[.)]\s*)?\**(AC[A-Z]{0,3})-?(\d+)\b", re.M)  # `- AC1 …`, `1. AC1 …`, `### AC1 …`, `| AC1 |`
CELL = re.compile(r"(?<!\\)\|")  # a cell border; `\|` — a pipe inside a cell (Markdown)
AC_OUT = re.compile(r"^\s*[-*]?\s*\**(?:AC outside the task|AC вне задачи)\**\s*:\s*(.+)$", re.M | re.I)  # planning.md
STATUSES = ("plan.status.pending", "plan.status.progress", "plan.status.done", "plan.status.deferred", "plan.status.blocked")
MIGRATION = re.compile(r"migrat|миграц", re.I)
GLOB = re.compile(r"[*?]|(^|/)\.\.\.(/|$)")  # `*`, `?`, `**`, `...` — not exact paths
APPROVED = re.compile(rf"{rx('answers.db-schema')}(?:\s*\([^)\n]*\))?[\s:—–\-]*(?<!\w){rx('answers.yes')}(?!\w)", re.I)  # «not approved» does not count


def expand(pattern: str) -> list[str]:
    m = re.search(r"\{([^{}]*)\}", pattern)
    if not m:
        return [pattern]
    return [x for alt in m.group(1).split(",") for x in expand(pattern[:m.start()] + alt.strip() + pattern[m.end():])]


def segments(pattern: str) -> list[str]:
    return ["**" if s == "..." else s for s in pattern.strip().strip("`").rstrip("/").split("/") if s not in ("", ".")]


def overlap(a: list[str], b: list[str]) -> bool:
    """Do the path sets of two patterns overlap; a path also means everything under it (a directory)."""
    if not a or not b:
        return True
    x, y = a[0], b[0]
    if x == "**" or y == "**":
        return True
    wild = lambda s: any(c in s for c in "*?[")  # noqa: E731
    if wild(x) and wild(y):
        same = True  # both segments are patterns — in doubt: overlap
    elif wild(x) or wild(y):
        same = fnmatchcase(y, x) if wild(x) else fnmatchcase(x, y)
    else:
        same = x == y
    return same and overlap(a[1:], b[1:])


def shared_file(pa: list[str], pb: list[str]) -> tuple[str, str] | None:
    """The first pair of patterns of two rows whose path sets overlap (`overlap`), or None. Exact paths — through prefix
    sets (one path is a prefix of the other), not pairwise: brace lists expand to thousands of paths; patterns
    with a wildcard — pairwise against everything."""
    def split(ps):
        exact, wild = {}, []
        for p in ps:
            s = segments(p)
            if any(c in x for x in s for c in "*?[") or "**" in s or not s:
                wild.append((p, s))
            else:
                exact.setdefault(tuple(s), p)
        return exact, wild
    ea, wa = split(pa)
    eb, wb = split(pb)
    for x, sx in wa:
        for y, sy in wb + [(v, list(k)) for k, v in eb.items()]:
            if overlap(sx, sy):
                return x, y
    for y, sy in wb:
        for x, sx in ((v, list(k)) for k, v in ea.items()):
            if overlap(sx, sy):
                return x, y
    prefixes = {}
    for k, v in ea.items():
        for n in range(1, len(k) + 1):
            prefixes.setdefault(k[:n], v)
    for k, y in eb.items():
        if k in prefixes:
            return prefixes[k], y
        for n in range(1, len(k)):
            if k[:n] in ea:
                return ea[k[:n]], y
    return None


def row_cells(line: str) -> list[str]:
    """Cells of a table row; an escaped `\\|` stays inside its cell (as `|`)."""
    return [c.strip().replace("\\|", "|") for c in CELL.split(line.strip().strip("|"))]


def id_key(x: str):
    """Sort key of `AC10`, `ACC2`: the prefix, then the number."""
    m = re.match(r"(\D*)(\d+)", x)
    return (m.group(1), int(m.group(2))) if m else (x, 0)


def join_names(parts: list[str], known) -> list[str]:
    """Comma-separated parts → names: neighbours joined by `, ` that make a known name (a heading with a comma) — one."""
    out, i = [], 0
    while i < len(parts):
        j = next(j for j in range(len(parts), i, -1) if j == i + 1 or known(", ".join(parts[i:j])))
        out.append(", ".join(parts[i:j]))
        i = j
    return out


def parse(text: str, full: bool = False):
    """[(id, [patterns], [dependencies])] from the task table; full — also (task text, context, whole row, raw files, status)."""
    tasks, cols = [], None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            cols = None
            continue
        cells = row_cells(line)
        if cols is None:
            found = {which(c, *COLS, "plan.col.task", "plan.col.context", "plan.col.status"): i for i, c in enumerate(cells)}
            if all(k in found for k in COLS):
                cols = found
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        tid = cells[cols["plan.col.id"]].translate(CYR).strip("*")
        fcell = cells[cols["plan.col.files"]]
        files = [] if fcell in ("—", "-", "") else re.sub(r"<br\s*/?>", ",", fcell)
        pats = [p for f in (split_files(files) if files else []) for p in expand(f)]
        task = (tid, pats, deps(cells[cols["plan.col.deps"]]))
        if full:
            get = lambda k: cells[cols[k]] if k in cols and cols[k] < len(cells) else ""  # noqa: E731
            task += (get("plan.col.task"), get("plan.col.context"), line, fcell, get("plan.col.status"))
        tasks.append(task)
    return tasks


def split_files(cell: str) -> list[str]:
    """Split by commas outside curly braces."""
    out, depth, cur = [], 0, ""
    for ch in cell:
        depth += ch == "{"
        depth -= ch == "}"
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    return [re.sub(r"\s*\([^)]*\)$", "", x) for x in out + [cur.strip()] if x]  # "x.go (new)" — path x.go


def deps(cell: str) -> list[str]:
    out = []
    for part in re.split(r"[,;]", re.sub(r"\([^)]*\)", "", cell.translate(CYR))):  # "T1 (contract)" — T1
        part = part.strip().strip("*")
        if part in ("", "—", "-"):
            continue
        m = RANGE.match(part)
        if m:
            out += [f"{m.group(1)}{n}" for n in range(int(m.group(2)), int(m.group(3)) + 1)]
        else:
            out.append(part)
    return out


def now_problems(text: str) -> list[str]:
    head = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            break
        head.append(line)
    found = [x.strip() for x in head if NOW_LINE.match(x)]
    out = [f"«Now» line off the format «Now: Phase N, next step — …»: {x[:80]}" for x in found if not NOW_RE.fullmatch(x)]
    if not found:
        out.append("no «Now» line in the head — the orchestrator writes «Now: Phase 4, next step — …» before the check")
    return out + ([f"«Now» lines in the head: {len(found)} — need one"] if len(found) > 1 else [])


TEST_FILE = re.compile(r"_test\.|Test\.|\.test\.|(^|/)tests?/")


ROOT_FILES = {"Dockerfile", "Makefile", "Procfile", "Jenkinsfile", "Containerfile"}  # known files without an extension


def not_path(pat: str) -> bool:
    """Text instead of a path or pattern: a space inside, or no directory, extension or pattern (`tariff module`);
    a known file without an extension (`Dockerfile`) is a path."""
    return bool(re.search(r"\s", pat)) or not (re.search(r"[/.*?\[]", pat) or pat in ROOT_FILES)


def en_files() -> str:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
    from terms import en  # noqa: E402
    return en("plan.col.files")


def text_lines(path: Path) -> int:
    """Lines of a text file; a folder walk's non-text files (`__pycache__`, `*.pyc`, a zero byte, not utf-8) — 0: skipped."""
    if "__pycache__" in path.parts or path.suffix in (".pyc", ".pyo"):
        return 0
    try:
        data = path.read_bytes()
        return 0 if b"\0" in data[:8192] else len(data.decode("utf-8").split("\n"))
    except (OSError, UnicodeDecodeError):
        return 0


def limit_problems(project: Path, row: dict, lim: dict) -> tuple[list[str], str | None]:
    """(a plan row over the card's `task_limit`: files without tests, layers by the map, lines of existing files;
    the first row file given as text, not a path — the limit cannot be checked). Shared with `models.py next` (split)."""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "context"))
    import pack  # noqa: E402 — tools/context/pack.py
    if any("gen.py module" in str(v) for v in row.values()):  # a skeleton row (planning.md#skeleton): generated, not written
        return [], None
    files = [(pat, fs) for pat, fs in pack.task_files(project, row) if not TEST_FILE.search(pat)]
    vague = [pat for pat, fs in files if not fs and not_path(pat)]
    if not lim or vague:
        return [], vague[0] if lim and vague else None
    out = []
    base = pack.row_base(project, row)
    # registration files (bootstrap, factories, routes registration — the map layer `registration`) are not counted:
    # planning.md puts them into wave 3 (split by domain when over the limit, shared files — the last task)
    counted = [pat for pat, _ in files
               if pack.task_layers(project, {en_files(): pat, "_base": base})[0] != ["registration"]]
    if lim.get("files") and len(counted) > lim["files"]:
        out.append(f"files {len(counted)} > task_limit.files {lim['files']} — split the task"
                   + (f" ({len(files) - len(counted)} registration files not counted)" if len(counted) < len(files) else ""))
    layers, _ = pack.task_layers(project, row)
    if lim.get("layers") and layers and len(layers) > lim["layers"]:
        out.append(f"layers {len(layers)} ({', '.join(layers)}) > task_limit.layers {lim['layers']} — split by layers")
    n = sum(text_lines(project / f) for _, fs in files for f in fs)
    if lim.get("lines") and n > lim["lines"]:
        out.append(f"lines in changed files {n} > task_limit.lines {lim['lines']} — split, or a model with a larger window")
    return out, None


def like_paths(project: Path, row: dict | None) -> tuple[list[str], list[str]]:
    """(paths of the row's `like:` mark found under the project — from its root or the row's base, not found)."""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "context"))
    import pack  # noqa: E402 — tools/context/pack.py
    vals = [v for k, vs in pack.context_of(row).items() if is_term(k, "plan.ctx.like") for v in vs]
    base = pack.row_base(project, row) if vals else ""
    found = [v for v in vals if (project / v).exists() or (base and (project / base / v).exists())]
    return found, [v for v in vals if v not in found]


def row_limit(project: Path, row: dict | None, card: dict) -> tuple[dict, str | None]:
    """(the card's limit for a plan row, the `like:` path when the card's `like_limit` applies instead of `task_limit`):
    a row repeating the form of an existing file or folder (`approaches/process/models.md`, «Task size»)."""
    lim = card.get("task_limit") or {}
    if not card.get("like_limit") or not row:
        return lim, None
    found, _ = like_paths(project, row)
    return (card["like_limit"], found[0]) if found else (lim, None)


def model_problems(path: Path, project: Path, tasks) -> list[str]:
    """Findings by the model card of the code role; no config or card — empty."""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "modules"))
    from workdir import work_path  # noqa: E402
    sys.path.insert(0, str(root / "models"))
    from models import config_path  # noqa: E402 — the model config's owner
    if not config_path(project).is_file():
        return []
    sys.path.insert(0, str(root / "context"))
    import json
    import pack  # noqa: E402 — tools/context/pack.py
    from models import role_budget, runtime_fixed, work_tokens  # noqa: E402 — on sys.path via pack
    card = pack.model_card(project, "code")
    if not card:
        return []
    name, key = card.get("name"), path.resolve().parent.name
    rc = json.loads(pack.RECIPES.read_text(encoding="utf-8"))
    cpt = float(card.get("chars_per_token") or pack.CHARS_PER_TOKEN)
    out, fixed = [], runtime_fixed(project, card) if card.get("rules") == "pack" else 0
    for tid, _, _ in tasks:
        row = pack.plan_row(project, key, tid)
        status = next((v for k, v in (row or {}).items() if is_term(k, "plan.col.status")), "")
        if not row or starts(status.strip(), "plan.status.done"):
            continue
        lim, like = row_limit(project, row, card)
        w = f"{tid} on model {name}" + (f" (like: {like} — like_limit)" if like else "")
        over, vague = limit_problems(project, row, lim)
        if vague:
            out.append(f"{w}: task files not parsed («{vague[:60]}») — task_limit cannot be checked, "
                       f"list paths or patterns")
            continue
        out += [f"{w}: {x}" for x in over]
        if card.get("rules") != "pack":
            continue
        work = work_tokens(card)
        r = pack.build_rules(project, key, tid, "code", card["pack_budget"], cpt, rc)
        if r["code"] == 3:
            out.append(f"{w}: mandatory part of the rules pack ~{r['need']} tok. > pack_budget {card['pack_budget']}")
            continue
        c = pack.build_task(project, key, tid, role_budget(card, fixed, r["used"]), cpt)
        if c["code"] == 3 or any(b.p == 1 for b in c["left"]):
            out.append(f"{w}: rules pack ~{r['used']} + task context do not fit the window "
                       f"({card['context_tokens']} − output {card.get('output_tokens', 0)} − reserve {work} − runtime {fixed})")
    return out


def builds_after(context: str) -> list[str]:
    """Tasks of the «context» mark `builds after: T3, T6` (ranges too)."""
    m = BUILDS_AFTER.search(context)
    return deps(m.group(1)) if m else []


def th_ids(text: str, pat: re.Pattern = TH) -> set[str]:
    """Ids of `Th2–Th4`, `ThC1`, `AC3–AC5`, `ACC1` (prefix + number)."""
    out = set()
    for m in pat.finditer(text):
        a, b = int(m.group(2)), int(m.group(3) or m.group(2))
        out |= {f"{m.group(1)}{n}" for n in range(a, b + 1)}
    return out


def ac_ids(context: str) -> set[str]:
    """AC of the «context» mark `AC: AC1, AC3–AC5`."""
    return set().union(*(th_ids(v, AC) for n, sep, v in (x.partition(":") for x in context.split(";"))
                         if sep and n.strip(" `*").upper() == "AC"))


def ac_problems(path: Path, rows) -> list[str]:
    """`requirements.md` AC no row closes, marks naming a missing AC, no `AC:` marks at all while AC are defined; AC of a
    line `AC outside the task: AC7, AC9 — <where>` under the table are not required."""
    req = path.with_name("requirements.md")
    marks = {r[0]: ac_ids(r[4]) for r in rows}
    if not req.is_file():
        return []
    defined = {p + n for p, n in AC_DEF.findall(req.read_text(encoding="utf-8"))}
    outside = set().union(*(th_ids(m.split("—")[0], AC) for m in AC_OUT.findall(path.read_text(encoding="utf-8"))))
    defined -= outside  # closed outside this task (frontend, an external system) — no stub row
    if not any(marks.values()):  # marks are required when requirements.md defines AC
        return [f"no `AC:` marks while requirements.md defines AC — mark in «context» which AC each task closes (planning.md)"] if defined else []
    out = [f"{tid}: {n} — no such AC in requirements.md" for tid, ns in marks.items() for n in sorted(ns - defined, key=id_key)]
    return out + [f"{n} not covered by any task — `AC: {n}` in «context» of the task that closes it (planning.md)"
                  for n in sorted(defined - set().union(*marks.values()), key=id_key)]


def phase2_passed(path: Path, said: str) -> bool:
    """Phase 2 of /jdi passed: the plan head has a «Now» line (the orchestrator writes it before launch) or `answers.md`
    has a non-empty «Decisions» section (the user's answers; «Preferences» may be written earlier)."""
    head = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("|"):
            break
        head.append(line)
    if any(NOW_LINE.match(x) for x in head):
        return True
    inside = False
    for line in said.splitlines():
        m = re.match(r"^#+\s+(.*)$", line)
        if m:
            inside = is_term(m.group(1).strip(" *"), "answers.decisions")
        elif inside and line.strip():
            return True
    return False


def row_problems(path: Path, rows, closure, now: bool = True) -> list[str]:
    """Rows without files, chain-phase rows, the `builds after` mark, `threats.md` measures not bound to a task, AC."""
    out = []
    ids = {r[0] for r in rows}
    for tid, pats, _, task, context, _, fcell, _ in rows:
        if PHASE_ROW.match(task):
            out.append(f"{tid}: «{task[:40]}» — QA and review are chain phases (role-chain.md, Phases 5–6), not plan rows; "
                       f"remove the row")
        elif not pats:
            out.append(f"{tid}: no files — a plan row is a development task with files (a mechanism task — the architect "
                       f"assigns them)")
        globs = [x for x in pats if GLOB.search(x)]
        if globs:
            out.append(f"{tid}: files by a pattern ({', '.join(globs[:3])}) — exact paths: the list goes to "
                       f"`selfcheck.py --files` and the role-finish gate (`{{a,b}}` allowed; planning.md)")
        for d in builds_after(context):
            if d not in ids:
                out.append(f"{tid}: builds after {d} — no such task")
            elif tid not in closure.get(d, set()):
                out.append(f"{tid}: builds after {d}, but {d} does not depend on {tid} — the task fixing the build must "
                           f"come after it (add the dependency)")
    for tid, _, _, _, _, _, _, status in rows:
        if not any(starts(status.strip().strip("*`"), k) for k in STATUSES):
            out.append(f"{tid}: status «{status[:20]}» — {' / '.join(en(k) for k in STATUSES)} (planning.md, «How to cut»)")
    design = path.with_name("design.md")
    if design.is_file():
        heads = {h.replace("`", "").strip().casefold()  # code in a heading («Entrypoint `web`») — the name without backticks
                 for h in re.findall(r"^###?\s+(.*)$", design.read_text(encoding="utf-8"), re.M)}
        for tid, _, _, _, context, _, _, _ in rows:
            for part in context.split(";"):
                name, sep, vals = part.partition(":")
                if sep and is_term(name.strip("` *"), "plan.ctx.design"):
                    names = join_names([x.replace("`", "").strip(" *") for x in vals.split(",")], lambda n: n.casefold() in heads)
                    out += [f"{tid}: design: {v} — no such `## ` or `### ` heading in design.md (verbatim names, planning.md)"
                            for v in names if v and v.casefold() not in heads]
    answers = path.with_name("answers.md")
    said = answers.read_text(encoding="utf-8") if answers.is_file() else ""
    approved = APPROVED.search(said)
    # architect acceptance (now=False) before Phase 2 — not the architect's finding: the user approves the schema in
    # Phase 2; after it (a «DB schema» line, answers, the «Now» line) a run adding the first migration counts
    asked = now or re.search(rf"^\W*{rx('answers.db-schema')}", said, re.I | re.M) or phase2_passed(path, said)
    # the word in the task text counts unless design.md has no «DB schema» section (omitted when unneeded); test files never
    no_schema = design.is_file() and not any(starts(h.strip(), "design.section.schema") for h in
                                             re.findall(r"^###?\s+(.*)$", design.read_text(encoding="utf-8"), re.M))
    out += [f"{tid}: migration without «{en('answers.db-schema')}: {en('answers.yes')}» in answers.md — the user approves "
            f"the schema before the task starts (skills/jdi, Phase 2)"
            for tid, pats, _, task, *_, status in rows if asked and not approved and not starts(status.strip().strip("*`"), "plan.status.blocked")
            and ((MIGRATION.search(task) and not no_schema) or any(MIGRATION.search(x) and not TEST_FILE.search(x) for x in pats))]
    threats = path.with_name("threats.md")
    if threats.is_file():
        measures = set(re.findall(r"^\|\s*(Th[A-Z]{0,3}\d+)\s*\|", threats.read_text(encoding="utf-8"), re.M))
        bound = set().union(*(th_ids(r[5]) for r in rows)) if rows else set()
        out += [f"threats.md {n}: not bound to any task — `threats: {n}` in «context» of the task that implements it "
                f"(security engineer, skills/jdi-security/SKILL.md, Step 2a)" for n in sorted(measures - bound, key=id_key)]
    return out + ac_problems(path, rows)


def paths_note(path: Path, project: Path, tasks) -> str | None:
    """No file of any plan row found on disk (paths written from another root: a service of a multi-repo project) —
    a note, not a finding: task size and the model per task (`models.py pick`) are not checked then."""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "context"))
    import pack  # noqa: E402 — tools/context/pack.py
    key = path.resolve().parent.name
    rows_ = [pack.plan_row(project, key, tid) for tid, _, _ in tasks]
    if len(rows_) < 3 or any(fs for r in rows_ if r for _, fs in pack.task_files(project, r)):
        return None
    return ("no file of the plan rows found under the project or its nested repositories — task size and the model per "
            "task are not checked; paths from a service root — `Paths from: <dir>` in the plan header (planning.md)")


def contract_note(path: Path, project: Path, tasks) -> str | None:
    """Tasks creating a file in a package whose shared files (slot `plan.shared-files`) no plan task owns, two or more
    tasks per package — a note
    (`planning.md`, «Package contract»): not a finding, the plan cannot tell whether new errors or constants are needed."""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "context"))
    sys.path.insert(0, str(root / "selfcheck"))
    import pack  # noqa: E402 — tools/context/pack.py
    from selfcheck import stack_slots  # noqa: E402
    shared = [x.split("  #")[0].strip() for x in stack_slots(project)[1].get("plan.shared-files", [])]
    if not shared:
        return None
    key = path.resolve().parent.name
    rows_ = [(tid, pack.plan_row(project, key, tid)) for tid, _, _ in tasks]
    owned = {os.path.dirname(p) for _, r in rows_ if r for p in pack.row_patterns(r) if os.path.basename(p) in shared}
    hits = []
    for tid, r in rows_:
        if not r:
            continue
        base = pack.row_base(project, r)
        new = sorted({os.path.dirname(p) for p in pack.row_patterns(r) if p.endswith(".go") and not TEST_FILE.search(p)
                      and not any(c in p for c in "*?[") and not (project / (base + p)).exists()})
        hits += [(tid, d) for d in new if d and d not in owned]
    many = {d for _, d in hits if len({t for t, x in hits if x == d}) >= 2}  # one task creating files needs no contract
    hits = [f"{tid} ({d})" for tid, d in hits if d in many]
    if not hits:
        return None
    more = f" … +{len(hits) - 5}" if len(hits) > 5 else ""
    return (f"package contract: {', '.join(hits[:5])}{more} — new files in packages whose {', '.join(shared)} no task owns: "
            "errors, constants and fields the wave needs — one earlier task (planning.md, «Package contract»)?")


BRINGS = {"constants": re.compile(r"констант|constant|\bconst\b|\bSQL\b|\benum\b|перечислени|порог|threshold", re.I),
          "errors": re.compile(r"\bnew errors?\b|нов\w* ошибк|sentinel", re.I)}  # a row's text → what it brings;
# a `plan.shared-files` entry `enum.go  # constants` — the package's file for that kind
ERR_NAME = re.compile(r"\bErr[A-Z]\w*")  # an error named in a row: new unless an earlier row names it (the contract declared it)


NEGATED = re.compile(r"\b(?:no|not|without|нет|без|не)\b[\w\s,-]{0,12}$", re.I)


def brings_kind(pat: re.Pattern, text: str) -> bool:
    """The row's text names the kind not negated («no new constants», «без SQL» — not)."""
    return any(not NEGATED.search(text[max(0, m.start() - 24):m.start()]) for m in pat.finditer(text))


def owner_notes(path: Path, project: Path, tasks) -> list[str]:
    """Shared-file ownership notes (`planning.md`, «Package contract»), by the stack's slots: a row whose text brings
    constants (SQL too) or errors (`BRINGS`) to a package whose shared file for that kind (a `plan.shared-files` entry with
    the comment `# constants` / `# errors`) only rows it depends on own, and the file is not in its «files» — it would put them in its own file or a literal; a row creating a
    contract-types file (`plan.contract-types`, Go — `entity.go`) after a row owning the package's shared files — the
    contract's port or DTO references those types, the package does not build without them."""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "context"))
    sys.path.insert(0, str(root / "selfcheck"))
    import pack  # noqa: E402 — tools/context/pack.py
    from selfcheck import stack_slots  # noqa: E402
    slots = stack_slots(project)[1]
    shared, types = ([x.split("  #")[0].strip() for x in slots.get(k, [])] for k in ("plan.shared-files", "plan.contract-types"))
    kind = {n.strip(): c.split()[0] for n, _, c in (x.partition("  #") for x in slots.get("plan.shared-files", [])) if c.split()}
    if not shared:
        return []
    exts = {Path(x).suffix for x in shared + types if Path(x).suffix}  # the stack's code files — by its shared files
    full = {r[0]: r for r in parse(path.read_text(encoding="utf-8"), full=True)}
    graph = {t: d for t, _, d in tasks}

    def before(t):  # every row t depends on, through a chain
        seen, stack = set(), list(graph.get(t, []))
        while stack:
            n = stack.pop()
            if n not in seen:
                seen.add(n)
                stack += graph.get(n, [])
        return seen
    own = {}  # (package, shared file) → rows owning it
    for tid, pats, _ in tasks:
        for p in pats:
            if os.path.basename(p) in shared:
                own.setdefault((os.path.dirname(p), os.path.basename(p)), set()).add(tid)
    out = []
    for tid, pats, _ in tasks:
        prior = before(tid)
        r = pack.plan_row(project, path.resolve().parent.name, tid)
        base = pack.row_base(project, r) if r else ""
        code = {os.path.dirname(p) for p in pats if Path(p).suffix in exts and not TEST_FILE.search(p)
                and os.path.basename(p) not in shared + types}
        said = {k for k, pat in BRINGS.items() if brings_kind(pat, full[tid][3])}
        named = set(ERR_NAME.findall(full[tid][3])) - {e for t in prior if t in full for e in ERR_NAME.findall(full[t][3])}
        for d in sorted(code):
            pkg = project / (base + d)
            src = "\n".join(f.read_text(encoding="utf-8", errors="ignore") for e in sorted(exts) for f in pkg.glob(f"*{e}")) \
                if pkg.is_dir() else ""
            brings = said | ({"errors"} if any(not re.search(rf"\b{e}\s*=", src) for e in named) else set())
            files = sorted(f for (pd, f), ts in own.items() if pd == d and kind.get(f) in brings and tid not in ts
                           and ts <= prior)
            if files:
                by = ", ".join(sorted({t for f in files for t in own[(d, f)]}, key=id_key))
                out.append(f"{tid}: brings {' and '.join(sorted(brings))} to {d}, whose {', '.join(files)} only earlier {by} "
                           f"own — not in its files, the developer puts them in its own file or a literal: add "
                           f"{d}/{files[0]} to its files (ownership passes along the chain; planning.md, «Package contract»)?")
        for p in pats if types else []:
            d, f = os.path.dirname(p), os.path.basename(p)
            if f not in types or (project / (base + p)).exists():
                continue
            contract = sorted({t for (pd, _), ts in own.items() if pd == d for t in ts
                               if t in prior and f"{d}/{f}" not in full[t][1]}, key=id_key)
            if contract:
                out.append(f"{tid}: creates {p} after {', '.join(contract)}, the contract of {d} — types its port or DTO "
                           f"return belong to the contract task, or the package does not build: {f} to {contract[0]} "
                           f"(planning.md, «Package contract»)?")
    return out


def width_problems(text: str) -> list[str]:
    """A task table row with more or fewer cells than its header — a `|` inside a cell (a shell pipe, «a | b»): the row
    is read with shifted columns (files, dependencies, status)."""
    out, width = [], None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            width = None
            continue
        cells = row_cells(line)
        if width is None:
            found = {which(c, *COLS) for c in cells}
            width = len(cells) if all(k in found for k in COLS) else None
            continue
        if set("".join(cells)) <= set("-: ") or len(cells) == width:
            continue
        out.append(f"{cells[0].strip('*')}: {len(cells)} cells, the header has {width} — a `|` inside a cell "
                   "(a shell pipe, «a | b»)? write it in words, with `/` or as `\\|` (planning.md)")
    return out


GROUP_SMALL = 4  # a row of up to this many non-test files is small
GROUP_FILES = 10  # a group's non-test files together — within a task's guideline (planning.md, «Task size»)


def surface(files: list[str]) -> str:
    """The surface of a row's files: all `.md` — «rules text»; one file name for all (`module.json`) — «mechanical <name>»;
    else their common folder of two levels (`tools/guard`); none — ""."""
    if files and all(f.endswith(".md") for f in files):
        return "rules text"
    names = {Path(f).name for f in files}
    if len(files) > 1 and len(names) == 1:
        return f"mechanical {names.pop()}"
    dirs = {"/".join(Path(f).parent.parts[:2]) for f in files}
    return dirs.pop() if len(dirs) == 1 and "" not in dirs else ""


def groups(text: str, with_surface: bool = False) -> list:
    """Small rows (≤ GROUP_SMALL non-test files) of one wave and one surface (`surface`: rules text, one mechanical edit,
    one tools folder), not done — one row, or one agent going through them in order (planning.md, «Task size», «Team»: a
    fresh agent per row costs its start again — about half an editing agent's spend is before its first edit). Together
    within GROUP_FILES; a row depending on another of the same wave joins its group only after it (the order is the
    dependency order). Groups of two rows or more; the rest — a row each. `with_surface` — [(ids, surface)]."""
    rows, cols, all_waves = [], None, {}
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            cols = None
            continue
        cells = row_cells(line)
        if cols is None:
            found = {which(c, *COLS, "plan.col.wave", "plan.col.status"): i for i, c in enumerate(cells)}
            if all(k in found for k in COLS):
                cols = found
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        get = lambda k: cells[cols[k]] if k in cols and cols[k] < len(cells) else ""  # noqa: E731
        tid = get("plan.col.id").translate(CYR).strip("*")
        fcell = get("plan.col.files")
        pats = [x for f in (split_files(re.sub(r"<br\s*/?>", ",", fcell)) if fcell not in ("—", "-", "") else []) for x in expand(f)]
        code = [f for f in pats if not TEST_FILE.search(f)]
        done = any(starts(get("plan.col.status"), k) for k in ("plan.status.done", "plan.status.deferred"))
        wave = re.search(r"\d+", get("plan.col.wave"))
        all_waves.setdefault(wave.group() if wave else "", set()).add(tid)
        surf = surface(code)
        if code and len(code) <= GROUP_SMALL and surf and not done and not any(GLOB.search(f) for f in code):
            rows.append({"id": tid, "n": len(code), "wave": wave.group() if wave else "", "pkg": surf,
                         "deps": deps(get("plan.col.deps"))})
    out, used = [], set()
    waves = all_waves  # every row of a wave, small or not: a dependency on any of them is a wait
    for r in rows:
        if r["id"] in used or any(d in waves[r["wave"]] for d in r["deps"]):  # waits for a row of its wave — not a start
            continue
        g, n = [r["id"]], r["n"]
        for o in rows:
            if o["id"] in used or o["id"] in g or (o["wave"], o["pkg"]) != (r["wave"], r["pkg"]) or n + o["n"] > GROUP_FILES:
                continue
            if any(d in waves[r["wave"]] and d not in g for d in o["deps"]):  # waits for a row not in this group
                continue
            g.append(o["id"])
            n += o["n"]
        if len(g) > 1:
            out.append((g, r["pkg"]) if with_surface else g)
            used |= set(g)
    return out


HEAD_SEP = r"(?:^[\s>*_-]*|[;,.|—–]\s*[*_`]*)"  # a label at a line start or after a separator / sentence end («Kind: feature. Size: L»)
KIND_LINE = re.compile(rf"{HEAD_SEP}{rx('plan.head.kind')}[*_]*\s*:\s*[*_`]*([\w-]+)", re.I | re.M)
SIZE_MARK = re.compile(rf"{HEAD_SEP}{rx('plan.head.size')}[*_]*\s*:\s*[*_`]*([SML])\b", re.I | re.M)
KINDS = ("plan.kind.feature", "plan.kind.fix", "plan.kind.refactor", "plan.kind.migrate")
ESTIMATE = re.compile(r"estimate:[^\n]*")
LOCKS = {"go.mod": ("go.sum",), "composer.json": ("composer.lock",),
         "package.json": ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb", "npm-shrinkwrap.json"),
         "pyproject.toml": ("uv.lock", "poetry.lock")}
ADDS_DEP = re.compile(r"go get|go mod tidy|composer (?:require|update)|npm (?:install|i) |yarn add|pnpm add|uv (?:add|lock)|"
                      r"poetry (?:add|lock)|\bv\d+\.\d+|"
                      r"dependenc|зависимост", re.I)  # the row adds or moves a dependency — not a module rename or `go` bump


def size_of(n: int) -> str:
    """Plan size by its task rows (skills/jdi-architect, Step 4): S — 1–3, M — up to 10, L — more."""
    return "S" if n <= 3 else "M" if n <= 10 else "L"


def header_problems(text: str, rows: int, started: bool = False) -> list[str]:
    """The plan header (before the task table): task kind, size by the row count, the `estimate.py` line as is. The size
    is the metrics bucket chosen at planning: compared with the rows only while no row has started (`started` — a row
    off pending: rows added later by a delta or a review do not move it)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "usage"))
    from session import EST_TOK  # noqa: E402 — the reader of the `estimate:` line (session.py spend)
    head = text.split("\n|", 1)[0] if not text.lstrip().startswith("|") else ""
    out, where = [], "(skills/jdi-architect, Step 4)"
    kind = KIND_LINE.search(head)
    if not kind:
        out.append(f"no task kind in the header — «{en('plan.head.kind')}: {' / '.join(en(k) for k in KINDS)}» {where}")
    elif not is_term(kind.group(1), *KINDS):
        out.append(f"task kind «{kind.group(1)}» — {' / '.join(en(k) for k in KINDS)} {where}")
    size = SIZE_MARK.search(head)
    if not size:
        out.append(f"no size in the header — «{en('plan.head.size')}: S / M / L» {where}")
    elif not started and size.group(1).upper() != size_of(rows):
        out.append(f"size {size.group(1).upper()}, task rows {rows} → {size_of(rows)} (S — 1–3, M — up to 10, L — more) {where}")
    est = ESTIMATE.search(head)
    if not est:
        out.append(f"no `estimate:` line in the header — the line of `tools/metrics/estimate.py` as is {where}")
    elif not (EST_TOK.search(est.group()) or re.match(r"estimate:\s*no history|estimate:.*\?\s*tok", est.group())):
        out.append(f"«{est.group()[:60]}» — not the `tools/metrics/estimate.py` line: put its output as is {where}")
    return out


def lock_problems(rows) -> list[str]:
    """A row adding a dependency (ADDS_DEP in its task text) with a stack manifest (`go.mod`, `composer.json`,
    `package.json`, `pyproject.toml`) and without its lock file in the same row (planning.md, «How to cut»: a task adding a dependency lists both)."""
    out = []
    for tid, pats, _, task, *_ in rows:
        if not ADDS_DEP.search(task):
            continue
        have = {p.strip("`").rstrip("/") for p in pats}
        for p in sorted(have):
            d, name = os.path.split(p)
            locks = LOCKS.get(name, ())
            if locks and not any(os.path.join(d, x) in have for x in locks):
                out.append(f"{tid}: {p} without {' / '.join(os.path.join(d, x) for x in locks[:2])} in the same row — "
                           f"the manifest and its lock file together (planning.md, «How to cut»)")
    return out


DELTA_TYPES = ("delta.type.contract", "delta.type.sync")
ROW_REF = re.compile(r"(?<![\w-])([A-Z]{1,2}\d+[a-z]?)(?!\w)")  # a plan row id named in a delta line: T9, W2, T3a
NOT_ROW = re.compile(r"^(AC|R|L)\d")  # not row ids: acceptance criteria, review findings, rules-log rows


def row_refs(text: str) -> list[str]:
    """Plan row ids named in a text (a delta line, a launch label — `tools/usage/usage.py`), in order, once each."""
    return list(dict.fromkeys(x for x in ROW_REF.findall(text or "") if not NOT_ROW.match(x)))


def delta_lines(task_dir: Path) -> list[dict]:
    """`delta.md` lines (planning.md#delta) — the one parser of the file: {label, text, closed, type}. A list item, closed
    with `[x]` or «— done»; a table row, closed when its last cell is done (`plan.status.done`, deferred, reverted,
    applied — `tools/lang/terms.py`). Indented sub-items of a list item — its details (their text joins the item). `type` —
    `delta.type.contract` / `delta.type.sync` (a list item starting `contract:` / `sync:`, a table cell equal to it), None — untyped."""
    f = task_dir / "delta.md"
    if not f.is_file():
        return []
    closed = ("plan.status.done", "plan.status.deferred", "delta.reverted", "delta.applied")
    dash = re.compile(rf"(?i)[—–-]\s*\**{rx(*closed)}")
    lead = re.compile(rf"(?i)^[*_`\s]*({rx(*DELTA_TYPES)})[*_`]*\s*:")
    out, head, item = [], True, False
    for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
        t = ln.strip()
        if t and not ln[:1].isspace():
            item = False  # an unindented line ends the item: its sub-items are behind
        if t.startswith("|"):
            cells = [c.strip() for c in t.strip("|").split("|")]
            if re.fullmatch(r"[\s|:-]+", t):
                head = False
                continue
            if head:
                continue
            kind = next((k for c in cells for k in [which(c.strip("*` "), *DELTA_TYPES)] if k), None)
            out.append({"label": cells[0][:20], "text": t, "type": kind,
                        "closed": bool(starts(cells[-1].strip("*` "), *closed) or dash.search(t))})
            continue
        head = True
        m = re.match(r"(?:[-*+]|\d+[.)])\s+(\[[ xX]\]\s*)?(.*)", t)
        if m and ln[:1].isspace() and item:
            out[-1]["text"] += " " + t  # a sub-item of the list item above
            continue
        item = item or bool(m)
        if m:
            kind = lead.match(m.group(2))
            out.append({"label": m.group(2)[:30], "text": m.group(2), "type": which(kind.group(1), *DELTA_TYPES) if kind else None,
                        "closed": bool((m.group(1) or "").lower().startswith("[x") or dash.search(m.group(2)))})
    return out


def delta_open(task_dir: Path) -> list[str]:
    """`delta.md` lines not closed (planning.md#delta; also `tools/health/health.py`, `tools/guard/result.py`): their labels."""
    return [x["label"] for x in delta_lines(task_dir) if not x["closed"]]


STAGE = re.compile(rf"^[\W_]*{rx('plan.stage')}\s+([0-9A-Za-zА-Яа-я]{{1,3}})\s*[.:,(]", re.I)


def stage_of(task: str) -> str:
    """A row's stage: its task text starts `stage <X>.` (`этап X,`; X — up to 3 letters or digits); "" — no mark (a plan
    without stages — one stage)."""
    m = STAGE.match(task)
    return m.group(1).upper() if m else ""


def stage_rows(full) -> dict[str, list[tuple[str, str, list[str]]]]:
    """Rows by stage, stages in order (`1` < `2` < `10`, `A` < `B`; unmarked "" first): {stage: [(id, status key, files)]}
    (status key — `plan.status.*`, "" — off the list)."""
    out: dict = {}
    for tid, pats, _, task, _, _, _, status in full:
        key = next((k for k in STATUSES if starts(status.strip().strip("*`"), k)), "")
        out.setdefault(stage_of(task), []).append((tid, key, pats))
    return {k: out[k] for k in sorted(out, key=lambda x: (x != "", not x.isdigit(), int(x) if x.isdigit() else 0, x))}


def mid_stage(full) -> tuple[str, list[str]] | None:
    """The current stage (the first with a row not done or deferred) when it is under way: a row of it started (in progress or
    done) and rows not started (pending, blocked) — (stage, the not-started ids); None — a stage boundary: the current stage
    not started yet, all of it started, or every row done (before Phase 5 / Phase 6)."""
    for stage, rows in stage_rows(full).items():
        if all(k in ("plan.status.done", "plan.status.deferred") for _, k, _ in rows):
            continue
        started = any(k in ("plan.status.done", "plan.status.progress") for _, k, _ in rows)
        waiting = [t for t, k, _ in rows if k in ("plan.status.pending", "plan.status.blocked", "")]
        return (stage, waiting) if started and waiting else None
    return None


def delta_early(task_dir: Path) -> str | None:
    """An architect delta run inside a stage (planning.md#delta): the current stage is under way (`mid_stage`) and no
    `contract` line of `delta.md` (open or closed) names a plan row not started — `sync` lines wait for the stage end
    or Phase 6. Whether this very run closed the line is not known (no state): a contract line of a recent run whose rows
    still wait also counts. None — fine or not applicable."""
    plan_md = task_dir / "plan.md"
    lines = delta_lines(task_dir)
    if not lines or not plan_md.is_file():
        return None
    full = parse(plan_md.read_text(encoding="utf-8", errors="replace"), full=True)
    mid = mid_stage(full)
    if not mid:
        return None
    waiting = {t for rows in stage_rows(full).values() for t, k, _ in rows
               if k in ("plan.status.pending", "plan.status.blocked", "")}
    if any(x["type"] == "delta.type.contract" and set(row_refs(x["text"])) & waiting for x in lines):
        return None
    untyped = sum(x["type"] is None for x in lines)
    stage, left = mid
    return (f"architect delta inside {'stage ' + stage if stage else 'the plan'} ({', '.join(left[:4])}"
            f"{' …' if len(left) > 4 else ''} not started) and no `{en('delta.type.contract')}:` line naming a row not started — "
            f"`{en('delta.type.sync')}:` lines wait for the stage end or Phase 6 (planning.md#delta)"
            + (f"; {untyped} delta.md line(s) without a type" if untyped else ""))


def followups_note(full) -> list[str]:
    """Not-started rows of a stage whose files (exact paths) are all files of its done rows — two or more: one «stage
    follow-ups» row, not a row per remark (planning.md, «Stage follow-ups»). A hint: row sizes in lines are not known."""
    out = []
    for stage, rows in stage_rows(full).items():
        done = {f.strip("`").rstrip("/") for _, k, fs in rows if k == "plan.status.done" for f in fs}
        hit = [t for t, k, fs in rows if k == "plan.status.pending" and fs and not any(GLOB.search(f) for f in fs)
               and all(f.strip("`").rstrip("/") in done for f in fs)]
        if len(hit) > 1:
            out.append(f"{'stage ' + stage if stage else 'plan'}: {', '.join(hit)} only edit files of its done rows — one "
                       f"«stage follow-ups» row (group) if each is a small edit, over «Task size» — a row per module (planning.md, «Stage follow-ups»)")
    return out


DELTA_SECTIONS = re.compile(r"design\.md[^«\n]{0,3}((?:«[^»\n]+»(?:\s*(?:,|/|\+|and|и)\s*)?)+)")


def delta_sections(task_dir: Path) -> list[str]:
    """`delta.md` lines naming a `design.md` section (`design.md «Layer contracts»`) that is no `## `/`### ` heading of it
    (planning.md#delta: a line names the sections it touches; `tools/context/section.py` — the same match)."""
    delta, design = task_dir / "delta.md", task_dir / "design.md"
    if not delta.is_file() or not design.is_file():
        return []
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "context"))
    from section import find, headings  # noqa: E402 — the heading match of `section.py`
    heads = headings(design.read_text(encoding="utf-8", errors="replace").splitlines())
    out = []
    for m in DELTA_SECTIONS.finditer(delta.read_text(encoding="utf-8", errors="replace")):
        out += [f"«{n}» — no such heading in design.md" for n in re.findall(r"«([^»]+)»", m.group(1)) if not find(heads, n)]
    return out


def task_root(path: Path, project: Path | None) -> Path | None:
    """The project root: given, or `<root>/{TASKS}/<key>/plan.md` (the old layout's folder too)."""
    r = path.resolve()
    return project or (r.parents[3] if len(r.parents) > 3
                       and f"{r.parents[2].name}/{r.parents[1].name}/" in workdir.task_prefixes() else None)


def problems(path: Path, project: Path | None = None, now: bool = True, skip_done: bool = False) -> list[str]:
    """Findings of the plan (the module docstring); `now=False` — without the «Now» line (the orchestrator writes it after
    the architect, planning.md); `skip_done` — architect acceptance (`tools/guard/result.py`): no per-row findings of rows
    already done (old content the architect did not touch: `like:` paths, files, marks), no overlap of two done rows.
    No task table — one finding."""
    text = path.read_text(encoding="utf-8")
    tasks = parse(text)
    if not tasks:
        return ["no task table (id, files, depends on)"]
    ids = {t for t, _, _ in tasks}
    seen_ids = [t for t, _, _ in tasks]
    dup = sorted({t for t in seen_ids if seen_ids.count(t) > 1})
    graph = {t: d for t, _, d in tasks}
    full = parse(text, full=True)
    status = {r[0]: r[-1].strip().strip("*`") for r in full}
    started = any(v and not starts(v, "plan.status.pending") for v in status.values())
    out = (now_problems(text) if now else []) + header_problems(text, len(tasks), started) + width_problems(text)
    out += [f"{t}: duplicate id" for t in dup]
    out += [f"{t}: depends on {d} — no such task" for t, _, ds in tasks for d in ds if d not in ids]

    def reach(src):
        seen, stack = set(), list(graph.get(src, []))
        while stack:
            n = stack.pop()
            if n not in seen:
                seen.add(n)
                stack += graph.get(n, [])
        return seen
    closure = {t: reach(t) for t in ids}
    out += [f"{t}: dependency cycle" for t in sorted(ids) if t in closure[t]]
    for i, (a, pa, _) in enumerate(tasks):
        for b, pb, _ in tasks[i + 1:]:
            if a == b or a in closure[b] or b in closure[a]:
                continue
            hit = shared_file(pa, pb)
            if hit:
                out.append(f"{a} and {b}: shared files ({hit[0]} ∩ {hit[1]}) but no dependency between them — "
                           f"they would run at once; separate the files or add a dependency")
    out += lock_problems(full) + row_problems(path, full, closure, now)
    if project is not None:
        out += model_problems(path, project, tasks)
    root = task_root(path, project)
    if root:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "context"))
        import pack  # noqa: E402 — tools/context/pack.py
        for tid, _, _ in tasks:
            out += [f"{tid}: like: {v} — no such file or folder in the project (the form the task repeats; "
                    f"approaches/process/models.md, «Task size»)"
                    for v in like_paths(root, pack.plan_row(root, path.resolve().parent.name, tid))[1]]
    if skip_done:
        done = {t for t, v in status.items() if starts(v, "plan.status.done")}

        def old(x: str) -> bool:
            m = re.match(r"(\S+?)(?: and (\S+?))?:", x)
            return bool(m) and m.group(1) in done and (m.group(2) is None or m.group(2) in done)
        out = [x for x in out if not old(x)]
    return out


HEAVY_SIMILAR = 0.5  # Jaccard of row features: at least half shared — the row repeats that past row
HEAVY_NOTES = 3  # at most this many lines; the rest — as a count
COMMON = 0.5  # a word in more than this share of past rows (a domain name, «dto», «test») says nothing about the work


def row_features(pats: list[str], task: str) -> set[str]:
    """Words of a plan row for comparing it with past rows: file names without the folder and extension (`handler`,
    `routes`; folders — layers, the domain — are shared by every row of a module) and words of its text (4+ letters)."""
    names = {w for p in pats for w in re.split(r"[._\-]+", os.path.basename(p.rstrip("/")).lower().rsplit(".", 1)[0])
             if len(w) > 1 and not w.isdigit()}
    return names | set(re.findall(r"[a-zа-яё]{4,}", task.lower()))


def heavy_notes(path: Path, project: Path, full) -> list[str]:
    """Rows like a historically heavy row of the project: past rows' spend — `tools/metrics/stats.py` `row_tokens`
    (the project metrics journal), heavy — above `heavy_fence` (Q3 + 1.5 × IQR of past rows); features — `row_features`
    without words in more than COMMON of the past plans' rows; a row sharing at least HEAVY_SIMILAR of them with a heavy
    past row — split it. No history — silent."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "metrics"))
    import stats  # noqa: PLC0415
    key = path.resolve().parent.name
    spend = stats.row_tokens(project, skip_key=key)
    fence = stats.heavy_fence(spend.values())
    if fence is None:
        return []
    plans = {}
    for k in {k for k, _ in spend}:
        try:
            pf = workdir.task_dir(project, k) / "plan.md"
        except ValueError:  # a journal key no task folder can have
            plans[k] = {}
            continue
        plans[k] = {r[0]: row_features(r[1], r[3]) for r in parse(pf.read_text(encoding="utf-8", errors="replace"), full=True)} \
            if pf.is_file() else {}
    past = [f for rows_ in plans.values() for f in rows_.values()]
    df: dict = {}
    for f in past:
        for w in f:
            df[w] = df.get(w, 0) + 1
    common = {w for w, n in df.items() if n > COMMON * len(past)}
    heavy = [(k, tid, tok, plans[k][tid] - common) for (k, tid), tok in spend.items()
             if tok > fence and tid in plans.get(k, {})]
    hits = []
    for r in full:
        if starts(r[-1].strip().strip("*`"), "plan.status.done"):
            continue
        mine = row_features(r[1], r[3]) - common
        best = max(((len(mine & f) / len(mine | f), k, t, tok) for k, t, tok, f in heavy if mine and f), default=None)
        if best and best[0] >= HEAVY_SIMILAR:
            hits.append(f"{r[0]} is like {best[1]}/{best[2]} ({best[3] / 1e6:.1f}M tok; heavy — over {fence / 1e6:.1f}M, "
                        f"Q3 + 1.5 × IQR of {len(spend)} past rows) — split it (planning.md, «Task size»)")
    more = [f"{len(hits) - HEAVY_NOTES} more rows like heavy past rows"] if len(hits) > HEAVY_NOTES else []
    return [f"heavy by history: {h}" for h in hits[:HEAVY_NOTES] + more]


SHOW_MAX = 40  # finding, note and group lines printed; the rest — a count


def check(path: Path, project: Path | None = None, now: bool = True) -> int:
    text = path.read_text(encoding="utf-8")
    tasks = parse(text)
    if not tasks:
        print(f"{path}: no task table (id, files, depends on)")
        return 2
    found = problems(path, project, now=now)
    root = task_root(path, project)
    notes = [n for n in ((paths_note(path, root, tasks), contract_note(path, root, tasks)) if root else ()) if n]
    notes += owner_notes(path, root, tasks) if root else []
    notes += heavy_notes(path, root, parse(text, full=True)) if root else []
    notes += [f"one row: {', '.join(g)} (surface {s}) — small rows of one surface and wave: one row while within «Task size», "
              "or one agent (`plan.py groups`; planning.md, «Team»)"
              for g, s in groups(text, with_surface=True)] + followups_note(parse(text, full=True))
    lines = [f"{path}: {p}" for p in found] + [f"{path}: note: {n}" for n in notes]
    for line in lines[:SHOW_MAX]:
        print(line)
    if len(lines) > SHOW_MAX:
        print(f"… {len(lines) - SHOW_MAX} more findings and notes — fix these and run `plan.py check` again")
    print(f"tasks: {len(tasks)}; findings: {len(found)}")
    return 1 if found else 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="file overlaps without a dependency, unknown dependencies, cycles, the «Now» line")
    c.add_argument("plan", help=f"{workdir.TASKS_REL}/<key>/plan.md")
    c.add_argument("--project", help="project root: with .jdi/models.json — task size by the model card of the code role")
    c.add_argument("--draft", action="store_true", help="the architect after writing: no «Now» line required")
    g = sub.add_parser("groups", help="small rows of one surface and wave to give one agent: a line per group")
    g.add_argument("plan", help=f"{workdir.TASKS_REL}/<key>/plan.md")
    a = p.parse_args()
    if a.cmd == "groups":
        gs = groups(Path(a.plan).read_text(encoding="utf-8"))
        for i, g in enumerate(gs[:SHOW_MAX], 1):
            print(f"G{i}: {', '.join(g)}")
        if len(gs) > SHOW_MAX:
            print(f"… {len(gs) - SHOW_MAX} more groups — give these first, then `plan.py groups` again")
        print(f"groups: {len(gs)}; rows in them: {sum(len(g) for g in gs)}")
        return 0
    return check(Path(a.plan), Path(a.project).resolve() if a.project else None, now=not a.draft)


if __name__ == "__main__":
    sys.exit(main())
