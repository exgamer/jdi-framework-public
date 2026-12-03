"""Shared task statistics across projects (library: `tools/usage/session.py spend` writes, `tools/metrics/estimate.py` reads).

Folder — `stats_dir` in `<project>/.jdi/settings.local.json` (not in git; `install.sh --stats-dir`); a team folder (cloud
drive, git repository) is shared between machines. File `<folder>/tasks.jsonl` — one compact line per finished task, keys
`KEYS` only: no code, no task text or title, no machine name (`h` — a short hash of the host name). Append — one `write`
on an `O_APPEND` descriptor: lines from several projects and machines do not interleave. The project journal
`.jdi/metrics.jsonl` stays the local copy.

  stats.py report <project> [--by v|month|project|stack|kind] [--kind K] [--size S] [--stack X] [--last N]
      — how the framework works, from the shared folder of the project (`--dir <folder>` — another folder): per group
        (default — framework version `v`) tasks, done share, medians of working minutes, minutes of checks, thousand
        tokens, cache hit, USD, review rounds, the failed share of role attempts, agent launches by reason (sums); the newest group last. Reads only;
        output — one line per group. Exit: 0; 2 — no shared folder.
  stats.py report <project> --compare DAYS [--kind K] [--size S] [--stack X]
      — the last DAYS days against the DAYS before (weekly summary — `--compare 7`): a line per period and the
        change line (tasks, medians of work, tokens, USD in %, cache, exploration and the failed share in points, review
        rounds); a «trend:» warning line — the median tokens per task or the exploration share grew over TREND_PCT % with at
        least TREND_MIN tasks in each period (fewer — silent).
        Scheduling it weekly — the runtime's scheduler (`runtime.ops` of the runtime module), else cron; only with the
        user's consent. `--since YYYY-MM-DD` — only lines from that date (any mode).
  library: row_tokens, heavy_fence — past plan rows' spend and the heavy-row threshold for `tools/plan/plan.py check`.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import sys
from datetime import date, datetime, timezone
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.insert(0, str(DF / "tools" / "lang"))
from terms import forms  # noqa: E402
import settings  # noqa: E402 — the owner of .jdi/settings.local.json (tools/data/registry.json)
import workdir  # noqa: E402 — the task folder

SETTINGS = settings.LOCAL_FILE
FIELD = "stats_dir"
FILE = "tasks.jsonl"
# date (UTC), project, framework version (published number, else the source commit), kind, size, stack/direction, route,
# files, agents, agent launches by reason {new, repeat, fix, again} (`usage.py launches`), working minutes (active, not the span), minutes of checks, thousand tokens, cache hit %, USD (card
# prices; a model without a price — none), review rounds, outcome, model(s),
# per model {name: {tok: thousand tokens, att: attempts, fail: failed attempts, esc: escalations away from it}}, machine,
# exploration — median `recon_pct` of the task's agent rows (`tools/usage/usage.py`, share of tool output weight, %)
KEYS = ("t", "p", "v", "k", "s", "st", "r", "f", "a", "ln", "min", "chk", "tok", "c", "usd", "rv", "o", "m", "mm", "h", "rc")
LAST = 12  # groups printed (--last), the newest
TREND_PCT, TREND_MIN = 20, 5  # `--compare`: growth of median tokens or exploration over TREND_PCT %, each period ≥ TREND_MIN tasks
FAMILY = re.compile(r"\b(haiku|sonnet|opus)\b", re.I)


def family(model: str) -> str:
    """One name per model in the statistics: a Claude id → its family (`claude-sonnet-5-5` → `sonnet`), others as they are."""
    m = FAMILY.search(model.replace("-", " "))
    return m.group(1).lower() if m else model
ROUND_FILES = ("review.md", "critique.md", "factcheck.md")  # `rv` — rounds of all three summed (a chain: critic, factcheck)
ATTEMPT = "attempt"  # checks.jsonl row mode of a role attempt (tools/models/models.py ATTEMPT)


def stats_dir(project: Path):
    """Shared folder from the project's local settings, else None."""
    v = settings.read_local(project).get(FIELD)
    return Path(v).expanduser() if isinstance(v, str) and v.strip() else None


def framework_version(project: Path):
    """The installed framework: the published base's number (`VERSION` field `version`), else the source commit."""
    try:
        v = json.loads((project / ".jdi" / "framework" / "VERSION").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return v.get("version") if isinstance(v.get("version"), int) else v.get("source")


def usd(project: Path, mm: dict | None):
    """Dollars of the task from the per-model cost (thousand input-price units) and the cards' prices; a model with a
    cost but no price, or no cost at all — None (not 0)."""
    if not mm:
        return None
    try:
        sys.path.insert(0, str(DF / "tools" / "metrics"))
        from estimate import prices
        price = prices(project)
    except Exception:  # noqa: BLE001 — modules or cards unparsable: dollars unknown
        return None
    costs = [(name, d.get("cost")) for name, d in mm.items() if d.get("cost")]
    if not costs or any(name not in price for name, _ in costs):
        return None
    return round(sum(c * price[name] / 1000 for name, c in costs), 2)


def machine() -> str:
    return hashlib.sha256(socket.gethostname().encode()).hexdigest()[:8]


def project_mods(project: Path):
    """(all manifests, the project's modules with their chains)."""
    from manifest import chain, manifests, project_modules
    allm = manifests()
    names, _ = project_modules(project, allm)
    mods = set()
    for n in names:
        try:
            mods.update(chain(n, allm))
        except ValueError:
            mods.add(n)
    return allm, mods


def stack(project: Path) -> str:
    """Stacks of the project's module chains («go+gosdk-github»), else its directions; none — n/a."""
    allm, mods = project_mods(project)
    for kind in ("stack", "direction"):
        got = sorted(n for n in mods if allm.get(n, {}).get("kind") == kind)
        if got:
            return "+".join(got)
    return "n/a"


def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def task_rows(task: Path) -> list[dict]:
    """The task's check journals — the project's and nested repositories' (`tools/journal/journal.py` `check_rows`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
    from journal import check_rows  # noqa: PLC0415
    return check_rows(task)


def rows(path: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for line in text.splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def rounds_in(p: Path) -> int:
    """Rounds in one file: no file — 0; the highest «Round N», else 1."""
    if not p.is_file():
        return 0
    text = p.read_text(encoding="utf-8", errors="replace")
    words = "|".join(re.escape(f.rsplit(" ", 1)[0]) for f in forms("review.round2"))
    return max((int(n) for n in re.findall(rf"(?:{words})\s+(\d+)", text)), default=1)


def review_rounds(task: Path) -> int:
    """Review rounds of the task: the sum over `ROUND_FILES` (review, a chain's critique and factcheck)."""
    return sum(rounds_in(task / name) for name in ROUND_FILES)


def accepted_agents(task: Path):
    """Agent runs from the `checks.jsonl` attempt rows: passed attempts, a run of passes of one role (same plan task id,
    or one id empty — `result.py` and the gate accept one run) counts once; no passed attempt — None."""
    runs, last = 0, None
    for r in task_rows(task):
        if r.get("mode") != ATTEMPT or r.get("outcome") != "pass":
            continue
        role, tid = r.get("role"), r.get("id")
        if not (last and last[0] == role and (tid == last[1] or not tid or not last[1])):
            runs += 1
        last = (role, tid or (last[1] if last and last[0] == role else None))
    return runs or None


def stamp(v):
    try:
        t = datetime.fromisoformat(str(v))
    except ValueError:
        return None
    return t if t.tzinfo else None


def task_minutes(project: Path, key: str, task: Path):
    """Minutes from the earliest timestamp (`checks.jsonl` rows, the `.jdi/resume.json` mark of the task) to the latest
    `checks.jsonl` row, to 0.1; fewer than two timestamps — None. A lower bound: work before the first row is not seen."""
    times = [t for t in (stamp(r.get("time")) for r in task_rows(task)) if t]
    if not times:
        return None
    sys.path.insert(0, str(DF / "tools" / "resume"))
    from resume import raw_marks  # noqa: PLC0415 — the resume mark's owner
    marks = raw_marks(project)
    start = [t for t in (stamp(m.get("time")) for m in (marks if isinstance(marks, list) else [])
                         if isinstance(m, dict) and m.get("task") == key) if t]
    first, end = min(times + start), max(times)
    return round((end - first).total_seconds() / 60, 1) if end > first else None


def per_model(journal: list[dict], key: str, task: Path) -> dict | None:
    """{model: {tok, cost, att, fail, esc}} of a task: tokens — the project journal's agent rows (thousands), cost — their
    `cost` (thousands of the model's input-token price units, `tools/usage/usage.py` `call_cost`), attempts and
    failures — `checks.jsonl` attempt rows (outcome `env` not counted), escalations — its `next` rows (`from`)."""
    out: dict[str, dict] = {}

    def slot(name):
        return out.setdefault(family(name), {"tok": 0, "cost": 0, "att": 0, "fail": 0, "esc": 0})
    for r in journal:
        if r.get("kind") == "agent" and r.get("key") == key and num(r.get("tokens")) is not None:
            names = [x.strip() for x in str(r.get("model") or "").split(",") if x.strip() and x.strip() not in forms("metrics.none")]
            for n in names[:1]:  # an agent on several models — its first one
                slot(n)["tok"] += round(num(r.get("tokens")) / 1000)
                if num(r.get("cost")) is not None:
                    slot(n)["cost"] += round(num(r.get("cost")) / 1000)
    for r in task_rows(task):
        if r.get("mode") == ATTEMPT and r.get("model") and r.get("outcome") != "env":
            s = slot(str(r["model"]))
            s["att"] += 1
            s["fail"] += r.get("outcome") == "fail"
        elif r.get("mode") == "next" and r.get("decision") == "escalate" and r.get("from"):
            slot(str(r["from"]))["esc"] += 1
    return {k: {f: v for f, v in d.items() if v} for k, d in sorted(out.items())} or None


def attempt_models(project: Path, task: Path) -> list[str]:
    """Models of the attempt rows; none recorded — the project config (`.jdi/models.json`) for the attempted roles;
    no config — [] (the runtime's own model is not written anywhere)."""
    att = [r for r in task_rows(task) if r.get("mode") == ATTEMPT]
    got = {str(r["model"]) for r in att if r.get("model")}
    if got or not att:
        return sorted(got)
    try:
        sys.path.insert(0, str(DF / "tools" / "models"))
        from models import Models
        m = Models(project)
        return sorted({x for x in (m.model_of(r.get("role") or "") for r in att) if x})
    except Exception:  # noqa: BLE001 — config or modules unparsable: model unknown
        return []


def files_touched(task: Path):
    """Files of the task: union of `files` over `checks.jsonl` runs (not `prefix`); no journal — None."""
    got = set()
    for r in task_rows(task):
        if r.get("mode") != "prefix" and isinstance(r.get("files"), list):
            got.update(r["files"])
    return len(got) or None


def chained(project: Path) -> bool:
    """A project module (or its chain) fills the `chain` slot — a direction chain replaces the short path."""
    allm, mods = project_mods(project)
    return any(allm.get(n, {}).get("slots", {}).get("chain") for n in mods)


def route_of(project: Path, tdir: Path):
    """Route from the artifacts: `plan.md` — full; `state.md` — its kind line `short` → short, else a direction chain
    (`chain` slot) → chain, else short; none — None."""
    if (tdir / "plan.md").is_file():
        return "full"
    state = tdir / "state.md"
    if not state.is_file():
        return None
    if re.search(r"(?mi)^[^:\n]{1,20}:\s*short\b", state.read_text(encoding="utf-8", errors="replace")):
        return "short"
    return "chain" if chained(project) else "short"


def record(project: Path, key: str, route: str | None = None, outcome: str | None = None, kind: str | None = None,
           size: str | None = None) -> dict:
    """The shared line of task `key`: the last task row of the project journal; no row — the keys from the artifacts,
    kind and size — from the arguments; agents, minutes, models — from the `checks.jsonl` attempt rows (and the model
    config); tokens — None (only a measured spend has them)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import metrics  # noqa: PLC0415 — the metrics journal's owner
    journal = metrics.project_rows(project)
    task = next((r for r in reversed(journal) if r.get("kind") == "task" and r.get("key") == key), None) or {}
    models = sorted({m.strip() for r in journal if r.get("kind") == "agent" and r.get("key") == key
                     for m in str(r.get("model") or "").split(",") if m.strip() and m.strip() not in forms("metrics.none")})
    tdir = workdir.task_dir(project, key)
    route = route or route_of(project, tdir)
    models = models or attempt_models(project, tdir)
    tok = num(task.get("tokens"))
    agents = num(task.get("agents"))
    minutes = num(task.get("active_minutes"))  # working time; the span with nights and pauses — not comparable
    minutes = minutes if minutes is not None else num(task.get("minutes"))
    none = forms("metrics.none")
    k, sz = task.get("task_kind", kind), task.get("size", size)
    mm = per_model(journal, key, tdir)
    return {"t": utc_today().isoformat(), "p": project.name, "v": framework_version(project), "k": None if k in none else k,
            "s": None if sz in none else sz, "st": stack(project), "r": route,
            "f": files_touched(tdir), "a": agents if agents is not None else accepted_agents(tdir),
            "ln": task.get("launches") if isinstance(task.get("launches"), dict) else None,
            "min": minutes if minutes is not None else task_minutes(project, key, tdir), "chk": num(task.get("check_minutes")),
            "tok": round(tok / 1000) if tok is not None else None, "c": num(task.get("cache_pct")), "usd": usd(project, mm),
            "rv": review_rounds(tdir), "o": outcome or "done", "m": ",".join(models) or None, "mm": mm, "h": machine(),
            "rc": median(num(r.get("recon_pct")) for r in journal if r.get("kind") == "agent" and r.get("key") == key)}


def append(folder: Path, row: dict):
    """One line, one `write` on an `O_APPEND` descriptor (atomic for a line this short)."""
    data = (json.dumps({k: row.get(k) for k in KEYS}, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    fd = os.open(folder / FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


def share(project: Path, key: str, route: str | None = None, outcome: str | None = None, kind: str | None = None,
          size: str | None = None) -> str:
    """Write the task's shared line (no journal task row — from the artifacts, tokens n/a); one info line in any case."""
    folder = stats_dir(project)
    if not folder:
        return "stats: off — no shared folder (install.sh --stats-dir)"
    if not folder.is_dir() or not os.access(folder, os.W_OK):
        return f"stats: not written — {folder} missing or not writable"
    try:
        row = record(project, key, route, outcome, kind, size)
        append(folder, row)
    except (OSError, ValueError) as e:
        return f"stats: not written — {type(e).__name__}"
    gaps = [w for k, w in (("tok", "tokens n/a — no spend measured"), ("m", "model n/a — none in attempts or .jdi/models.json"))
            if row.get(k) is None]
    return f"stats: a line → {folder / FILE}" + (f" ({'; '.join(gaps)})" if gaps else "")


def row_tokens(project: Path, skip_key: str | None = None) -> dict:
    """Spend of past plan rows: {(task key, row id): tokens} from the project metrics journal's agent rows with
    `rows` (plan ids of the launch label, `tools/usage/usage.py`); an agent on several rows — its tokens split evenly;
    repeat and fix launches on a row add to it. `skip_key` — the task being planned."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import metrics  # noqa: PLC0415 — the metrics journal's owner
    out: dict = {}
    for r in metrics.project_rows(project):
        ids, tok, key = r.get("rows"), num(r.get("tokens")), r.get("key")
        if r.get("kind") != "agent" or not ids or not isinstance(ids, list) or tok is None or not key or key == skip_key:
            continue
        for i in ids:
            out[(key, str(i))] = out.get((key, str(i)), 0) + tok / len(ids)
    return out


HEAVY_MIN_ROWS = 6  # fewer past rows — no threshold: a fence over a handful of numbers is noise


def heavy_fence(values) -> float | None:
    """Threshold of a heavy row from history: the upper Tukey fence Q3 + 1.5 × IQR of past rows' tokens (an outlier among
    the project's own rows, not a number picked by hand); fewer than HEAVY_MIN_ROWS rows — None."""
    xs = sorted(v for v in values if isinstance(v, (int, float)) and v > 0)
    if len(xs) < HEAVY_MIN_ROWS:
        return None

    def q(p):
        k = (len(xs) - 1) * p
        lo = int(k)
        return xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (k - lo)
    return q(0.75) + 1.5 * (q(0.75) - q(0.25))


def median(xs):
    xs = sorted(x for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool))
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def summary(rs: list[dict]) -> dict:
    """Numbers of a group of shared lines: tasks, done, medians (work and check minutes, thousand tokens, cache %, USD,
    review rounds), failed and all role attempts, launches by reason."""
    med = lambda k: median(r.get(k) for r in rs)  # noqa: E731
    return {"n": len(rs), "done": sum(r.get("o") == "done" for r in rs), "min": med("min"), "chk": med("chk"),
            "tok": med("tok"), "c": med("c"), "usd": med("usd"), "rv": med("rv"), "rc": med("rc"),
            "att": sum(d.get("att", 0) for r in rs for d in (r.get("mm") or {}).values()),
            "fail": sum(d.get("fail", 0) for r in rs for d in (r.get("mm") or {}).values()),
            "ln": {k: sum((r.get("ln") or {}).get(k, 0) for r in rs) for k in ("new", "repeat", "fix", "again")}}


def fmt(v, unit="", nd=0):
    return "n/a" if v is None else f"{round(v, nd) if nd else round(v)}{unit}"


def line(by: str, g: str, d: dict) -> str:
    """One report line of a group's `summary`."""
    ln, att = d["ln"], f"{d['fail']}/{d['att']}" if d["att"] else "n/a"
    return (f"{by}={g}: tasks {d['n']}, done {d['done']}/{d['n']}, work {fmt(d['min'], ' min')}, "
            f"checks {fmt(d['chk'], ' min')}, {fmt(d['tok'], 'K tok')}, cache {fmt(d['c'], '%')}, ${fmt(d['usd'], '', 2)}, "
            f"review rounds {fmt(d['rv'], '', 1)}, failed attempts {att}"
            + (f", launches new/repeat/fix/again {ln['new']}/{ln['repeat']}/{ln['fix']}/{ln['again']}" if any(ln.values()) else ""))


def report(lines: list[dict], by: str = "v") -> list[str]:
    """One line per group of shared lines, groups in the order of their first date (the newest last)."""
    key = {"month": lambda r: (r.get("t") or "")[:7]}.get(by, lambda r: r.get({"kind": "k", "stack": "st"}.get(by, by)))
    groups: dict = {}
    for r in sorted(lines, key=lambda r: r.get("t") or ""):
        groups.setdefault(str(key(r)), []).append(r)
    return [line(by, g, summary(rs)) for g, rs in groups.items()]


def change(a, b, unit="", nd=0, pct=True) -> str:
    """b against a: percent of a (pct), else the difference in `unit`; either missing — n/a."""
    if a is None or b is None:
        return "n/a"
    if pct:
        return "±0%" if a == b else ("n/a" if not a else f"{(b - a) * 100 / a:+.0f}%")
    d = round(b - a, nd) if nd else round(b - a)
    return f"{d:+}{unit}"


def utc_today() -> date:
    """The day in UTC — the line's `t` and the `--compare` periods alike, whatever the machine's zone."""
    return datetime.now(timezone.utc).date()


def compare(lines: list[dict], days: int, today: date | None = None) -> list[str]:
    """The last `days` days against the `days` before (weekly — 7): a line each, then the change line — tasks,
    medians of work minutes, thousand tokens and USD in percent, cache and the failed share in points, review rounds
    as a difference. Dates — the line's `t` (the UTC day the task was shared), today — in UTC too."""
    today = today or utc_today()
    cur_from = today.toordinal() - days + 1
    prev_from = cur_from - days

    def day(r):
        try:
            return date.fromisoformat(str(r.get("t"))[:10]).toordinal()
        except ValueError:
            return None
    prev = summary([r for r in lines if (d := day(r)) is not None and prev_from <= d < cur_from])
    cur = summary([r for r in lines if (d := day(r)) is not None and cur_from <= d <= today.toordinal()])
    span = lambda a, b: f"{date.fromordinal(a).isoformat()}..{date.fromordinal(b).isoformat()}"  # noqa: E731
    failed = lambda d: d["fail"] * 100 / d["att"] if d["att"] else None  # noqa: E731
    return [line("period", span(prev_from, cur_from - 1), prev), line("period", span(cur_from, today.toordinal()), cur),
            f"change: tasks {cur['n'] - prev['n']:+}, work {change(prev['min'], cur['min'])}, tokens "
            f"{change(prev['tok'], cur['tok'])}, USD {change(prev['usd'], cur['usd'])}, cache {change(prev['c'], cur['c'], ' pp', pct=False)}, "
            f"exploration {change(prev['rc'], cur['rc'], ' pp', pct=False)}, "
            f"failed attempts {change(failed(prev), failed(cur), ' pp', pct=False)}, review rounds "
            f"{change(prev['rv'], cur['rv'], '', 1, pct=False)}"] + trend(prev, cur)


def trend(prev: dict, cur: dict) -> list[str]:
    """A «trend:» line when the median tokens per task or the exploration share grew over TREND_PCT % — both periods with
    at least TREND_MIN tasks; else nothing (too few tasks say nothing)."""
    if min(prev["n"], cur["n"]) < TREND_MIN:
        return []
    grown = [f"{name} {change(prev[k], cur[k])}" for k, name in (("tok", "median tokens per task"), ("rc", "exploration share"))
             if prev[k] and cur[k] is not None and (cur[k] - prev[k]) * 100 / prev[k] > TREND_PCT]
    return [f"trend: {', '.join(grown)} over {TREND_PCT} % — look at what changed (framework version, rules, project map)"] if grown else []


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Shared task statistics: report")
    ap.add_argument("cmd", choices=["report"])
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--dir", help="shared folder (default — stats_dir of the project)")
    ap.add_argument("--by", default="v", choices=["v", "month", "project", "stack", "kind"])
    ap.add_argument("--kind")
    ap.add_argument("--size")
    ap.add_argument("--stack")
    ap.add_argument("--last", type=int, default=LAST, help="at most N groups, the newest")
    ap.add_argument("--since", help="only lines from this date (YYYY-MM-DD)")
    ap.add_argument("--compare", type=int, metavar="DAYS", help="the last DAYS days against the DAYS before (weekly — 7): "
                    "two lines and the change")
    a = ap.parse_args(argv)
    if a.since:
        try:
            date.fromisoformat(a.since)
        except ValueError:
            ap.error("--since: a date YYYY-MM-DD")
    if a.compare is not None and a.compare < 1:
        ap.error("--compare: days ≥ 1")
    folder = Path(a.dir).expanduser() if a.dir else stats_dir(Path(a.project).resolve())
    if not folder or not (folder / FILE).is_file():
        print("stats: no shared folder or no tasks.jsonl (install.sh --stats-dir)")
        return 2
    lines = [r for r in rows(folder / FILE) if (not a.kind or r.get("k") == a.kind) and (not a.size or r.get("s") == a.size)
             and (not a.stack or a.stack in str(r.get("st") or "")) and (not a.since or str(r.get("t") or "") >= a.since)]
    if a.compare:
        print(f"stats: {len(lines)} tasks in {folder / FILE}; the last {a.compare} days against the {a.compare} before")
        print("\n".join(compare(lines, a.compare)))
        return 0
    by = {"project": "p"}.get(a.by, a.by)
    out = report(lines, by)
    print(f"stats: {len(lines)} tasks in {folder / FILE}" + ("" if out else " — nothing matches"))
    for text in out[-a.last:]:
        print(text.replace("p=", "project=", 1) if by == "p" else text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
