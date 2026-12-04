#!/usr/bin/env python3
"""Framework state of a project for outside readers (dashboards, monitors) — one JSON with a versioned schema.

  status.py <project> --json    — the state as JSON on stdout (exit 0; no `.jdi/` — `"jdi": false`, the rest null)
  status.py <project>           — the same, short text for a person
  status.py --projects A B … [--json|--brief]  — several projects: {schema, generated, projects: […]}
  status.py <project> --task KEY — only that task;  --brief — a line per project;  --vocab — the fixed value lists
Schema — `tools/status/schema.json` (JSON Schema); no install (`jdi: false`) — `tasks_dir` says whether task folders
exist (an old version's — not read).

Read-only: writes nothing, runs nothing but `git` in the framework repository (workshop section). Readers take only this
command, not the framework's Markdown: its formats change with the rules, the schema here changes only with `schema`.
`schema` grows on a breaking change (a field removed or its meaning changed); new fields come without a bump — readers
ignore unknown fields. A field without data is `null` (never guessed); a broken source file — that part `null`, the rest
is returned.

Sources (each — its own tool's parser where one exists):
- `framework` — `.jdi/framework/VERSION` (install), in the framework repository itself — its git HEAD;
  `modules` — the project list (`tools/modules/manifest.py`), kind from each module's `module.json`;
  `autonomy` — `tools/guard/guard.py` autonomy; `stops` — `.jdi/stops.jsonl` (`guard.record`: fired stops — ids, the runtime's own with context and threshold numbers);
- `tasks` — `{TASKS}/<key>/`: status and «Now» — `tools/journal/journal.py`; plan waves — `plan.md` task table;
  checks — `checks.jsonl` of the project and of nested repositories (`journal.check_rows`, `tools/selfcheck/selfcheck.py`); review — `review.md` Summary tables (one per round);
  open rules-log rows — journal.py, the review date — the line `Review: <date>`; role acceptance — `attempt`/`next` rows of `checks.jsonl`; usage — agent rows of
  `.jdi/metrics.jsonl` by role (fixed set), model and the coordinator's stage labels;
- `parallel` — program folders `workdir.parallel_dir(<project>, <name>)`: stages — `tools/parallel/parallel.py` (program.md), merges — `merges.jsonl`,
  open questions — `questions/`, watch events — `events.jsonl` (kind `machine` — machine load);
- `metrics` — `.jdi/metrics.jsonl`: per group the last row against the median of previous ones (`metrics.py` rule);
- `health` — `tools/health/health.py`: spend out of line, framework parts that stopped working;
- `workshop` — only in the framework repository (`maintain/` next to `tools/`): backlog rows by section and level,
  latest decisions and changelog section, diff review status (`maintain/tools/check/reviewed.py`).
"""
from __future__ import annotations
import argparse
import io
import json
import re
import subprocess
import sys
from contextlib import redirect_stderr
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = 1
DF = Path(__file__).resolve().parents[2]
for sub in ("journal", "resume", "lang", "modules", "guard", "parallel", "metrics", "plan"):
    sys.path.insert(0, str(DF / "tools" / sub))
import journal  # noqa: E402
import workdir  # noqa: E402 — task and program folders
from terms import forms, rx, starts, which  # noqa: E402

STOPS_SHOWN = 20
EVENTS_SHOWN = 20
DECISIONS_SHOWN = 5
# «Now: Phase N» → stage: /jdi (skills/jdi) and /jdi-fix (skills/jdi-fix, state in bug.md)
PHASES = {"": {0: "context", 1: "exploration", 2: "questions", 3: "answers", 4: "code", 5: "qa", 6: "review", 7: "report",
               8: "rules-log"},
          "bug.md": {0: "context", 1: "analysis", 2: "questions", 3: "fix", 4: "review", 5: "report"}}
PLAN_STATUSES = ("plan.status.done", "plan.status.progress", "plan.status.pending", "plan.status.deferred", "plan.status.blocked")
NOT_RUNS = ("baseline", "attempt", "next", "prefix", "time-base")  # checks.jsonl rows that are not a check run of the task
WORSE_THRESHOLD = 30  # %, as `metrics.py summary` by default
# fixed value lists — one source, the schema (`--vocab` prints them)
_TASK = json.loads((Path(__file__).with_name("schema.json")).read_text(encoding="utf-8"))["$defs"]["task"]["properties"]
from roles import ROLES, STAGE, role_key, role_name  # noqa: E402 — one set for every reader (tools/metrics/roles.py)
SCHEMA_ROLES = tuple(_TASK["usage"]["properties"]["roles"]["propertyNames"]["enum"])
VOCAB = {"plan_status": _TASK["plan"]["properties"]["tasks"]["items"]["properties"]["status"]["enum"],
         "checks_state": _TASK["checks"]["properties"]["state"]["enum"], "roles": list(ROLES),
         "review_verdict": _TASK["review"]["properties"]["verdict"]["enum"], "waits": _TASK["waits"]["enum"],
         "now_missing": _TASK["now_missing"]["enum"]}
def vocab_drift() -> list[str]:
    """Values the code produces that the schema lists do not hold (and back) — empty when in step; for the proof."""
    out = []
    plan = {k.split(".")[-1] for k in PLAN_STATUSES} | {"unknown"}
    for name, code in (("plan_status", plan), ("waits", set(WAITS.values()) | {None}),
                       ("checks_state", {"green", "red", "incomplete", None}),
                       ("now_missing", {"no state file", "no line", "off-format", None}),
                       ("review_verdict", set(VERDICTS.values()) | {None}), ("roles", set(ROLES))):
        if code != set(VOCAB[name]) or (name == "roles" and set(SCHEMA_ROLES) != code):
            out.append(f"{name}: code {sorted(map(str, code))} != schema {sorted(map(str, VOCAB[name]))}")
    return out


WAITS = {journal.ANSWERS: "answers", journal.COMMIT: "commit", journal.LOG_REVIEW: "rules-log review"}
COUNT_ROWS = {"security": "report.row.security", "errors": "report.row.errors", "warnings": "report.row.warnings",
              "info": "report.row.info"}


def quiet(fn, *a, default=None):
    """A part's own failure — that part null, the rest of the answer stays (also a `sys.exit` inside a tool)."""
    try:
        with redirect_stderr(io.StringIO()):
            return fn(*a)
    except (Exception, SystemExit):  # noqa: BLE001 — a reader gets the rest
        return default


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def is_workshop(project: Path) -> bool:
    return (project / "maintain").is_dir() and (project / "tools" / "status" / "status.py").is_file()


def git(root: Path, *args) -> str | None:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


# ---------------------------------------------------------------- project


def framework(project: Path) -> dict:
    if is_workshop(project):
        return {"kind": "workshop", "version": None, "source": git(project, "rev-parse", "--short", "HEAD"),
                "clone": str(project), "installed": None}
    v = read_json(project / ".jdi" / "framework" / "VERSION") or {}
    link = (project / ".jdi" / "framework").is_symlink()
    return {"kind": "link" if link else "copy", "version": v.get("version"), "source": v.get("source"),
            "clone": v.get("clone"), "installed": v.get("installed")}


def modules(project: Path) -> dict | None:
    """`listed` — the project list (`.jdi/modules.json`, else by detect) plus the always modules,
    `chain` — with what they require, general first; each with its kind (direction, stack, runtime, …) from its manifest."""
    import manifest
    all_m = manifest.manifests()
    names, source = manifest.project_modules(project, all_m)
    full = []
    for n in names:
        for c in quiet(manifest.chain, n, all_m, default=[n]):
            if c not in full:
                full.append(c)
    kind = lambda n: (all_m.get(n) or {}).get("kind")  # noqa: E731
    return {"source": source, "listed": [{"name": n, "kind": kind(n)} for n in names],
            "chain": [{"name": n, "kind": kind(n)} for n in full]}


def autonomy(project: Path) -> dict:
    from guard import autonomy as auto
    return auto(project)


def stops(project: Path) -> dict:
    from guard import stops_rows  # noqa: PLC0415 — the stops journal's owner
    rows = stops_rows(project)
    return {"total": len(rows), "recent": rows[-STOPS_SHOWN:][::-1]}


# ---------------------------------------------------------------- tasks


def now_of(task_dir: Path):
    """(place, next, state file) of the «Now» line, or (None, None, src|None)."""
    for name in journal.STATE_FILES:
        f = task_dir / name
        if f.is_file():
            now = journal.now_line(f.read_text(encoding="utf-8", errors="replace"))
            if now == "broken":
                return None, None, name
            if now:
                return now[0], now[1], name
    return None, None, None


def stage(task_dir: Path, place: str | None, src: str | None) -> str | None:
    """Stage by the «Now» line (phase or role); without the line — «report» only when `result.md` exists, else null.
    Phase 1 (exploration: analyst, then architect) — «design» once `design.md` exists, else «requirements»."""
    files = {p.name for p in task_dir.iterdir() if p.is_file()}
    if place == "done" or (not place and "result.md" in files):
        return "report"
    if place:
        word, _, rest = place.partition(" ")
        if word == "Phase" and rest.isdigit():
            s = PHASES.get(src if src == "bug.md" else "", PHASES[""]).get(int(rest))
            if s == "exploration":  # analyst, then architect: the furthest artifact
                s = "design" if "design.md" in files else "requirements"
            return s
        r = rest.strip()
        return STAGE.get(role_key(r)) if r.startswith("jdi-") else None  # a role outside the chain — no stage, not its name
    return None  # no «Now» line — not guessed from the files present


def plan(task_dir: Path) -> dict | None:
    f = task_dir / "plan.md"
    if not f.is_file():
        return None
    from plan import row_cells
    rows, cols = [], None
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.lstrip().startswith("|"):
            if rows:
                break
            cols = None
            continue
        cells = row_cells(line)
        if cols is None:
            found = {which(c, "plan.col.id", "plan.col.wave", "plan.col.status", "plan.col.task"): i for i, c in enumerate(cells)}
            if "plan.col.id" in found and "plan.col.status" in found:
                cols = found
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        get = lambda k: cells[cols[k]] if k in cols and cols[k] < len(cells) else ""  # noqa: E731
        raw = get("plan.col.status")
        status = next((k.split(".")[-1] for k in PLAN_STATUSES if starts(raw, k)), "unknown")
        wave = re.search(r"\d+", get("plan.col.wave"))
        rows.append({"id": get("plan.col.id").strip("*"), "task": get("plan.col.task")[:120] or None,
                     "wave": int(wave.group()) if wave else None, "status": status,
                     **({"raw": raw[:120]} if status == "unknown" else {})})
    if not rows:
        return None
    waves = sorted({r["wave"] for r in rows if r["wave"] is not None})
    open_waves = [w for w in waves if any(r["wave"] == w and r["status"] in ("pending", "progress", "blocked") for r in rows)]
    return {"tasks": rows, "waves": waves, "current_wave": open_waves[0] if open_waves else None,
            "by_status": {s: sum(r["status"] == s for r in rows) for s in {r["status"] for r in rows}}}


def checks(task_dir: Path) -> dict:
    """State by each check journal's last run (the project's and nested repositories'): one red — red, else one incomplete
    — incomplete, else green; no runs — null. `last` — the latest run overall."""
    red, states, runs = set(), [], []
    for rows in journal.check_rows_by_journal(task_dir):
        base = [r for r in rows if r.get("mode") == "baseline"]
        red |= set(base[-1].get("failures") or []) if base else set()
        red |= {f for r in rows for f in r.get("inherited") or []}
        own = [r for r in rows if r.get("mode") not in NOT_RUNS]
        runs += own
        if own:
            c = own[-1].get("code")
            states.append("green" if c == 0 else "red" if c == 1 else "incomplete")
    runs.sort(key=lambda r: str(r.get("time") or ""))
    last = runs[-1] if runs else None
    state = next((s for s in ("red", "incomplete", "green") if s in states), None)
    return {"state": state, "base_red": len(red), "runs": len(runs),
            "last": None if last is None else {"time": last.get("time"), "mode": last.get("mode"), "code": last.get("code"),
                                               "failures": len(last.get("failures") or []), "new": len(last.get("new") or [])}}


def attempts(task_dir: Path) -> dict | None:
    """Role acceptance in `checks.jsonl` (`tools/guard/result.py`, `tools/models/models.py`): per role — accepted (`pass`),
    not accepted (`fail`), the environment did not let the check run (`env` — not the role's fail), handed to another model
    after failures (`next` rows with decision `escalate`; `pick` — the first model choice, not a hand-over); none — null."""
    out = {}
    for r in journal.check_rows(task_dir):
        if r.get("mode") not in ("attempt", "next"):
            continue
        if r.get("mode") == "next" and r.get("decision") != "escalate":
            continue
        g = out.setdefault(role_name(r.get("role")), {"pass": 0, "fail": 0, "env": 0, "next": 0})
        if r.get("mode") == "next":
            g["next"] += 1
        else:
            g[{"pass": "pass", "env": "env"}.get(r.get("outcome"), "fail")] += 1
    return out or None


def log_review(path: Path) -> str | None:
    """Date of the line `Review: <date>` of `rules-log.md` (core/rules-evolution.md): the review was done; none — null (rows
    with statuses set after 2026-11-16 and no such line are counted open by `rules_log_open`, `journal.py` `log_rows`)."""
    return journal.review_date(path.read_text(encoding="utf-8", errors="replace")) if path.is_file() else None


def now_missing(task_dir: Path, src: str | None) -> str | None:
    """Why there is no «Now» line: `no state file` (no plan.md, state.md, bug.md), `no line`, `off-format` (in `src`)."""
    if src:
        return "off-format"
    if not any((task_dir / n).is_file() for n in journal.STATE_FILES):
        return "no state file"
    return "no line"


def review(task_dir: Path) -> dict | None:
    f = task_dir / "review.md"
    if not f.is_file():
        return None
    rounds, cur = [], None
    row = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*$")
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        m = row.match(line)
        if not m:
            continue
        key, val = m.group(1), m.group(2)
        if which(key, "report.verdict"):
            cur = cur if cur is not None and "verdict" not in cur else {}
            cur["verdict"] = verdict(val)
            rounds.append(cur)
            cur = None
            continue
        for name, term in COUNT_ROWS.items():
            if which(key, term):
                cur = {} if cur is None else cur
                num = re.match(r"\d+", val)
                cur[name] = int(num.group()) if num else None
    if cur:  # a round with counts and no verdict yet — in progress: its verdict unknown, not the previous one
        rounds.append({**cur, "verdict": None})
    if not rounds:
        return {"verdict": None, "rounds": 0, "counts": None}
    last = rounds[-1]
    return {"verdict": last.get("verdict"), "rounds": len(rounds),
            "counts": {k: last.get(k) for k in COUNT_ROWS} if any(k in last for k in COUNT_ROWS) else None}


VERDICTS = {"report.v.passed": "passed", "report.v.changes": "changes needed", "report.v.critical": "critical",
            "report.v.not_accepted": "not accepted", "report.v.accepted": "accepted"}


def verdict(text: str) -> str | None:
    for k, v in VERDICTS.items():
        if re.search(rf"(?<!\w){rx(k)}(?!\w)", text, re.I):
            return v
    return None  # off the report vocabulary — not passed on as a verdict


def usage_by_task(project: Path) -> dict:
    """Agent rows of `.jdi/metrics.jsonl` per task: totals, by role (fixed ROLES; `stages` — the coordinator's free labels,
    as written), by model; `first`/`last` — the time the rows were journaled (`usage.py` writes a task's rows when it
    collects them — a day or week filter, not agent run time). `cost` — in units of each model's input price (`usage.py`):
    summed across models it is only a rough share; a price in money — the reader's own table by `models`."""
    from metrics import project_rows  # the metrics journal's owner
    out = {}
    for r in project_rows(project):
        key = r.get("key")
        if not isinstance(key, str) or r.get("kind") != "agent":
            continue
        u = out.setdefault(key, {"tokens": 0, "cost": 0, "cost_unit": "input-price", "agents": 0, "cut": 0, "first": None,
                                 "last": None, "roles": {}, "models": {}, "stages": {}})
        t = r.get("tokens") if isinstance(r.get("tokens"), int) else 0
        c = r.get("cost") if isinstance(r.get("cost"), (int, float)) else 0
        u["tokens"] += t
        u["cost"] += c
        u["agents"] += 1
        cut = r.get("outcome") in forms("metrics.cut")
        u["cut"] += cut
        tm = r.get("time") if isinstance(r.get("time"), str) else None
        if tm:
            u["first"] = min(u["first"] or tm, tm)
            u["last"] = max(u["last"] or tm, tm)
        st = str(r.get("stage") or r.get("role") or "unknown")
        u["stages"][st] = u["stages"].get(st, 0) + t  # schema 1: label → tokens
        for field, name in (("roles", role_key(r.get("role"))), ("models", str(r.get("model") or "unknown"))):
            g = u[field].setdefault(name, {"tokens": 0, "cost": 0, "agents": 0})
            g["tokens"] += t
            g["cost"] += c
            g["agents"] += 1
    return out


def tasks(project: Path, only: str | None = None) -> list[dict]:
    usage = quiet(usage_by_task, project, default={})
    marks = {}
    for e in quiet(lambda: __import__("resume").load(project), default=[]) or []:
        marks.setdefault(journal.mark_key(str(e.get("task"))), []).append({"command": e.get("command"), "time": e.get("time"),
                                                                         "session": e.get("session")})
    out = []
    for t in journal.collect(project):
        if only and t["key"] != only:
            continue
        d = workdir.tasks_root(project) / t["key"]  # a listed folder — its name as it is
        place, nxt, src = now_of(d)
        waits = next((v for k, v in WAITS.items() if k in t["status"]), None)
        out.append({
            "key": t["key"],
            "status": t["status"],
            "waits": waits,
            "waits_since": iso((d / src).stat().st_mtime) if waits and src and (d / src).is_file() else None,
            "now": {"place": place, "next": nxt, "file": src} if place else None,
            "now_missing": None if place else quiet(now_missing, d, src),
            "stage": quiet(stage, d, place, src),
            "resume": marks.get(t["key"]) or None,
            "plan": quiet(plan, d),
            "checks": quiet(checks, d),
            "attempts": quiet(attempts, d),
            "review": quiet(review, d),
            "rules_log_open": quiet(journal.open_log_rows, d / "rules-log.md"),
            "rules_log_review": quiet(log_review, d / "rules-log.md"),
            "usage": usage.get(t["key"]),
            "updated": iso(t["mtime"]),
        })
    return out


# ---------------------------------------------------------------- parallel


def parallel(project: Path) -> list[dict] | None:
    root = project / workdir.PARALLEL_REL
    if not root.is_dir():
        return None
    import parallel as par
    out = []
    for d in sorted(p for p in root.iterdir() if (p / "program.md").is_file()):
        prog = quiet(par.load, project, d.name)
        merges = par.merges_rows(d)
        events = par.events_rows(d)
        out.append({
            "name": d.name,
            "base": prog["base"] if prog else None,
            "stages": None if not prog else [{"stage": s["stage"], "task": s["task"], "kind": s["kind"], "deps": s["deps"],
                                              "status": s["status"]} for s in prog["stages"]],
            "merges": [{k: m.get(k) for k in ("stage", "check", "date")} for m in merges] or None,
            "questions_open": [{"id": q[0], "stage": None if q[1] == "?" else q[1], "text": q[2]} for q in quiet(par.open_questions, project, d.name, default=[])],
            "events": events[-EVENTS_SHOWN:][::-1] or None,
        })
    return out or None


def health(project: Path) -> list[dict]:
    """Signals of `tools/health/health.py`: spend out of line and framework parts that stopped working; a `note`
    (nothing stopped working) is not a status signal — the schema keeps `spend` / `broken`."""
    sys.path.insert(0, str(DF / "tools" / "health"))
    from health import collect  # noqa: PLC0415
    return [s for s in collect(project) if s.get("kind") != "note"]


def context_ab(project: Path) -> dict:
    """`tools/context/ab.py report`: developers with and without the context pack, the verdict."""
    sys.path.insert(0, str(DF / "tools" / "context"))
    from ab import report  # noqa: PLC0415
    return report(project)


def code_ab(project: Path) -> dict:
    """`tools/context/ab.py` code report: short and fix tasks coded by the orchestrator or a `jdi-code` agent."""
    sys.path.insert(0, str(DF / "tools" / "context"))
    from ab import code_report  # noqa: PLC0415
    return code_report(project)


def worse(project: Path) -> list[dict]:
    """The last finished row of each journal group (kind / group) against the median of up to 10 previous ones — the rule of
    `metrics.py summary` (fields, higher-is-better, cut rows apart), threshold WORSE_THRESHOLD: [{group, key, metric, value,
    median, pct, line}], `key` — the task of that last row, `pct` — change, signed (+ is more)."""
    import statistics
    from metrics import HIGHER_BETTER, TEXT
    from metrics import project_rows  # the metrics journal's owner
    groups = {}
    for r in project_rows(project):
        if r.get("outcome") not in forms("metrics.cut"):
            groups.setdefault((r.get("kind", "?"), r.get("group", "")), []).append(r)  # schema 1: the row's group as written
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
    out = []
    for (kind, group), rs in sorted(groups.items(), key=lambda x: (str(x[0][0]), str(x[0][1]))):
        if len(rs) < 2:
            continue
        last, prev = rs[-1], rs[-11:-1]
        for field, v in last.items():
            if field in TEXT or not num(v):
                continue
            past = [x[field] for x in prev if num(x.get(field))]
            med = statistics.median(past) if past else 0
            if not med:
                continue
            pct = (v - med) * 100 / med
            if (-pct if field in HIGHER_BETTER else pct) > WORSE_THRESHOLD:
                out.append({"group": f"{kind} / {group}" if group else str(kind), "key": last.get("key"), "metric": field,
                            "value": v, "median": round(med, 1), "pct": round(pct),  # schema 1 `line` — kept
                            "line": f"{field}: {v} (median of previous {round(med, 1)}, {'+' if pct >= 0 else ''}{round(pct)}%)"})
    return out


# ---------------------------------------------------------------- workshop


def workshop(project: Path) -> dict:
    out = {"backlog": None, "decisions": None, "changelog": None, "diff_review": None}
    bl = project / "maintain" / "backlog.md"
    if bl.is_file():
        rows, section = [], None
        for line in bl.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("## "):
                section = line[3:].strip()
            m = re.match(r"^\|\s*([BD]-\d+)\s*\|\s*\[([^\]]+)\]\s*\|([^|]*)\|([^|]*)\|", line)
            if m:
                rows.append({"id": m.group(1), "section": section, "level": m.group(2),
                             "where": m.group(3).strip()[:160], "what": m.group(4).strip()[:200]})
        out["backlog"] = {"rows": len(rows), "items": rows}
    dl = project / "maintain" / "decisions-log.md"
    if dl.is_file():
        dec = [line for line in dl.read_text(encoding="utf-8", errors="replace").splitlines()
               if re.match(r"^\|\s*\d{4}-\d{2}-\d{2}\s*\|", line)]
        out["decisions"] = [{"date": c[0], "text": c[1][:300]}
                            for c in ([x.strip() for x in line.strip().strip("|").split("|", 1)] for line in dec[-DECISIONS_SHOWN:][::-1])
                            if len(c) == 2]
    cl = project / "CHANGELOG.md"
    if cl.is_file():
        m = re.search(r"^## (\S+)\n(.*?)(?=^## |\Z)", cl.read_text(encoding="utf-8", errors="replace"), re.M | re.S)
        if m:
            out["changelog"] = {"date": m.group(1),
                                "items": [x[2:].strip()[:300] for x in m.group(2).splitlines() if x.startswith("- ")]}
    tool = project / "maintain" / "tools" / "check" / "reviewed.py"
    if tool.is_file():
        r = subprocess.run([sys.executable, str(tool), "status", "--root", str(project)], capture_output=True, text=True)
        out["diff_review"] = r.stdout.strip() or None if r.returncode == 0 else None
    out["head"] = git(project, "log", "-1", "--format=%h %cI %s")
    return out


# ---------------------------------------------------------------- main


def collect(project: Path, task: str | None = None) -> dict:
    jdi = (project / ".jdi").is_dir() or is_workshop(project)
    out = {"schema": SCHEMA, "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "project": str(project), "jdi": jdi}
    if not jdi:  # task folders without an install (an old framework version) — said, not read: their format is unknown
        out["tasks_dir"] = any((project / p).is_dir() for p in workdir.task_prefixes())
        return out
    import settings as settings_owner  # noqa: PLC0415 — `.jdi/settings.json`'s owner (tools/modules is on the path)
    settings = settings_owner.read(project)
    out.update({
        "framework": quiet(framework, project),
        "language": settings.get("language"),
        "modules": quiet(modules, project),
        "autonomy": quiet(autonomy, project),
        "stops": quiet(stops, project),
        "tasks": quiet(tasks, project, task),
        "parallel": quiet(parallel, project),
        "metrics": {"worse": quiet(worse, project), "context_ab": quiet(context_ab, project), "code_ab": quiet(code_ab, project)},
        "health": quiet(health, project),
        "workshop": quiet(workshop, project) if is_workshop(project) else None,
    })
    return out


def brief(s: dict) -> dict:
    """One project in a line for a list: install, task counts by status, tasks waiting for the user, fired stops."""
    if not s.get("jdi"):
        return {k: s.get(k) for k in ("project", "jdi", "tasks_dir")}
    ts = s.get("tasks") or []
    counts = {}
    for t in ts:
        st = t["status"].split(" (")[0]
        counts[st] = counts.get(st, 0) + 1
    fw = s.get("framework") or {}
    return {"project": s["project"], "jdi": True, "framework": {k: fw.get(k) for k in ("kind", "version", "source")},
            "tasks": counts, "waiting": [{"key": t["key"], "waits": t["waits"]} for t in ts if t.get("waits")],
            "stops": (s.get("stops") or {}).get("total")}


def text(s: dict) -> str:
    if not s["jdi"]:
        return f"{s['project']}: JDI is not installed"
    fw = s.get("framework") or {}
    lines = [f"{s['project']}: framework {fw.get('kind')} {fw.get('version') or ''} {fw.get('source') or ''}".rstrip(),
             "modules: " + ", ".join(m["name"] for m in (s.get("modules") or {}).get("listed") or []),
             f"autonomy: {(s.get('autonomy') or {}).get('permissions')} / {(s.get('autonomy') or {}).get('questions')}",
             f"stops fired: {(s.get('stops') or {}).get('total', 0)}"]
    for t in [t for t in s.get("tasks") or [] if t["status"] not in (journal.DONE, journal.NO_STATUS)]:
        c = (t.get("checks") or {}).get("state")
        r = (t.get("review") or {}).get("verdict")
        w = (t.get("plan") or {}).get("current_wave")
        lines.append(f"  {t['key']}: {t['status']}; stage {t.get('stage')}" + (f"; wave {w}" if w else "")
                     + (f"; checks {c}" if c else "") + (f"; review {r}" if r else ""))
    for p in s.get("parallel") or []:
        st = ", ".join(f"{x['stage']} {x['status']}" for x in p.get("stages") or [])
        lines.append(f"  parallel {p['name']}: {st}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Framework state of a project for outside readers")
    ap.add_argument("project", nargs="?", help="one project; several — --projects")
    ap.add_argument("--projects", nargs="+", metavar="DIR", help="several projects in one call: {schema, generated, projects: […]}")
    ap.add_argument("--json", action="store_true", help="JSON with a versioned schema (`schema`)")
    ap.add_argument("--task", metavar="KEY", help="only this task in `tasks`")
    ap.add_argument("--brief", action="store_true", help="a line per project: install, task counts, waiting tasks, stops")
    ap.add_argument("--vocab", action="store_true", help="the fixed value lists of the schema (statuses, roles, …)")
    a = ap.parse_args()
    if a.vocab:
        print(json.dumps({"schema": SCHEMA, **VOCAB}, ensure_ascii=False, indent=1))
        return 0
    if a.project and a.projects:
        ap.error("a project or --projects, not both")
    dirs = a.projects or ([a.project] if a.project else [])
    if not dirs:
        ap.error("a project or --projects")
    states = [collect(Path(d).expanduser().resolve(), a.task) for d in dirs]
    if a.brief:
        states = [brief(x) for x in states]
    if a.projects:
        doc = {"schema": SCHEMA, "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "projects": states}
        print(json.dumps(doc, ensure_ascii=False, indent=1) if a.json or a.brief else "\n\n".join(map(text, states)))
    else:
        s = states[0]
        print(json.dumps(s, ensure_ascii=False, indent=1) if a.json or a.brief else text(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
