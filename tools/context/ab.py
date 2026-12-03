#!/usr/bin/env python3
"""Context pack for a developer on a strong model — A/B on the project's own tasks: a developer agent spends a
median 45 % of its tokens before its first project edit exploring files, contracts and rules; the task pack
(`pack.py task`: the row's files, «Layer contracts», calls of its symbols, neighbours' signatures) may replace that.

  ab.py arm <project> --task KEY --id T   — the arm of plan row T (a group `T3+T4`; short path — `S`): line 1
                                            `context: pack|full — <reason>`; then the brief lines to paste as they are:
                                            `Context A/B: <arm> <T>` and, for `pack`, `Context: <pack> — …` (the pack is
                                            built here by `pack.py task`; it fails — the row goes as `full`). A code model
                                            with `rules: pack` — line 1 only: its packs follow `models.md`, not the A/B
  ab.py code <project> --task KEY        — who writes the code of a short-path or `/jdi-fix` task: `code: self|agent
                                            — <reason>`; recorded in `{TASKS}/KEY/ab.json` (`code`) — the task's spend row
                                            carries it (`usage.py`: `code_by`); asked again — the recorded arm
  ab.py report <project> [--json]         — first launches of developers by arm (the metrics fields `context`, `row`):
                                            count, medians of start tokens (before the first edit) and tokens, the share of
                                            failed `code` attempts of their rows (`checks.jsonl`, `id` = the row); verdict

Mode — `.jdi/settings.json` `context_pack`: `ab` (default) — by the row: a stable half of the rows (a hash of the key and
the row id) gets the pack, the other half reads as usual — the measurement costs no extra runs; `on` — every row;
`off` — none. A model with `rules: pack` (`approaches/process/models.md`) gets the pack always — not part of the A/B.
The arm of an agent — only from the brief line `Context A/B: <arm> <T>` (`usage.py`: fields `context`, `row`): agents
without it (`/jdi-fix`, rows measured before the A/B, `rules: pack` models) are not compared; a fix round of the row —
not a first launch, not counted.

The code A/B (`code`): mode `.jdi/settings.json` `self_code` — `ab` (default, a stable half of the tasks by a hash
of the key), `on` (the orchestrator writes it), `off` (a fresh `jdi-code`, as before); a compact orchestrator (the session
model's window under COMPACT_WINDOW) — always `agent`, not in the A/B. `report` adds `code`: finished tasks (metrics rows
`kind: task` with `code_by`; still short or fix — no `plan.md`; finished — `result.md`) by arm — medians of task tokens,
the first-pass review share, failed gate attempts (`selfcheck.py gate` — the one check both arms pass); no review or gate
attempts in an arm — measuring; at
least CODE_MIN tasks an arm; `self` — tokens at least GAIN lower, first pass and attempts not worse by more than WORSE.

Verdict (`report`): fewer than MIN first launches with start tokens in an arm, or no `code` attempt with a row id in an
arm — `measuring`; the pack arm's median start tokens at least GAIN lower,
its median tokens not higher and its failed-attempt share not over the full arm's by more than WORSE — `pack`
(«set context_pack: on»); otherwise — `full` («set context_pack: off»). The user decides: the verdict is a recommendation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
for sub in ("models", "journal", "modules", "metrics"):  # tools/metrics last — first on the path: its metrics.py, not
    sys.path.insert(0, str(DF / "tools" / sub))            # the namesake in tools/models
import journal  # noqa: E402
import metrics  # noqa: E402
from models import ATTEMPT, Models, compact, current_model, journal_rows  # noqa: E402
from roles import role_key  # noqa: E402
import settings  # noqa: E402 — `.jdi/settings.json`'s owner (tools/modules)
from workdir import TASK_TMP, WORK, task_dir, tasks_root  # noqa: E402 — the task folder and the task's run files folder

MODES = ("ab", "on", "off")
MIN, GAIN, WORSE = 8, 0.2, 0.1
CODE_MIN = 6  # finished tasks an arm of the code A/B (short and fix tasks are fewer than plan rows)
RECORD = "ab.json"  # {TASKS}/<key>/ab.json — the task's recorded arms
BUDGET = 40000  # tokens of the pack without a code model card (pack.py task — the card's role_budget otherwise)
PACK_LINE = (f"Context: {WORK}/{TASK_TMP}/pack-{{tid}}-context.md — start from it; open a file only for what it lacks "
             "(its «do not change the signature» marks are for rules-pack models: you — impact-analysis.md as usual)")


def mode(project: Path, field: str = "context_pack") -> str:
    v = settings.get(project, field, "ab")
    return v if v in MODES else "ab"


def code_arm_of(task_dir: Path) -> str | None:
    """The recorded code arm of a task (`self` / `agent`), none — not in the code A/B. One reader for `usage.py`."""
    try:
        v = json.loads((task_dir / RECORD).read_text(encoding="utf-8")).get("code")
    except (OSError, ValueError, AttributeError):
        return None
    return v if v in ("self", "agent") else None


def code_arm(project: Path, key: str) -> tuple[str, str]:
    d = task_dir(project, key)  # ValueError — not a task key
    if (known := code_arm_of(d)) is not None:
        return known, "recorded in ab.json"
    try:
        m = Models(project)
        small = compact(m.card(m.session_model() or ""))
    except Exception:  # noqa: BLE001 — no config: a strong session model
        small = False
    if small:
        return "agent", "compact orchestrator — not in the A/B"
    md = mode(project, "self_code")
    if md != "ab":
        which, why = ("self" if md == "on" else "agent"), f"self_code: {md}"
    else:
        h = int(hashlib.sha256(f"code/{key}".encode()).hexdigest(), 16) % 2
        which, why = ("self" if h else "agent"), "self_code: ab — this task's half (report: ab.py report)"
    d.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads((d / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    (d / RECORD).write_text(json.dumps({**(data if isinstance(data, dict) else {}), "code": which}) + "\n", encoding="utf-8")
    return which, why


def code_report(project: Path) -> dict:
    """Finished tasks of the code A/B by arm (the last task row of a key)."""
    last = {}
    for r in metrics.project_rows(project):
        if r.get("kind") == "task" and r.get("key"):
            last[r["key"]] = r
    tasks = tasks_root(project)
    # still a short or fix task (no plan.md — it did not move to the full path) and finished (result.md)
    last = {k: r for k, r in last.items() if not (tasks / k / "plan.md").is_file() and (tasks / k / "result.md").is_file()}
    out = {}
    for a in ("self", "agent"):
        rs = [r for r in last.values() if r.get("code_by") == a and isinstance(r.get("tokens"), int)]
        fp = [r["first_pass"] for r in rs if isinstance(r.get("first_pass"), bool)]
        f, n = failed_share(project, {(r["key"], "S") for r in rs}, gate_only=True)
        out[a] = {"tasks": len(rs), "tokens_median": statistics.median([r["tokens"] for r in rs]) if rs else None,
                  "first_pass": round(sum(fp) / len(fp), 2) if fp else None, "failed_share": round(f / n, 2) if n else None}
    s, g = out["self"], out["agent"]
    if min(s["tasks"], g["tasks"]) < CODE_MIN:
        out["verdict"], out["why"] = "measuring", f"under {CODE_MIN} finished tasks in an arm (self {s['tasks']}, agent {g['tasks']})"
    elif None in (s["first_pass"], g["first_pass"], s["failed_share"], g["failed_share"]):
        out["verdict"], out["why"] = "measuring", "no review or gate attempts in an arm — quality unknown"
    elif s["tokens_median"] <= (1 - GAIN) * g["tokens_median"] and s["first_pass"] >= g["first_pass"] - WORSE \
            and s["failed_share"] <= g["failed_share"] + WORSE:
        out["verdict"], out["why"] = "self", "task tokens lower, review and attempts not worse — set .jdi/settings.json self_code: on"
    else:
        out["verdict"], out["why"] = "agent", "the orchestrator writing the code does not pay — set .jdi/settings.json self_code: off"
    return out


def arm(project: Path, key: str, tid: str) -> tuple[str, str]:
    m = mode(project)
    if m != "ab":
        return ("pack" if m == "on" else "full"), f"context_pack: {m}"
    h = int(hashlib.sha256(f"{key}/{tid}".encode()).hexdigest(), 16) % 2
    return ("pack" if h else "full"), "context_pack: ab — this row's half (report: ab.py report)"


def rules_pack(project: Path, key: str, tid: str) -> bool:
    """The row's code model (the last escalation of the row, else the config's — `models.py current_model`; call after
    `pick`) reads a rules pack (`rules: pack`): its context pack is part of `models.md`, not the A/B."""
    try:
        m = Models(project)
        model = current_model(m, journal_rows(project, key), "code", key if tid == "S" else tid) or ""  # short path: the key
        return (m.card(model) or {}).get("rules") == "pack"
    except Exception:  # noqa: BLE001 — no config: a strong default model
        return False


def build(project: Path, key: str, tid: str) -> bool:
    """`pack.py task` for the row; True — the pack is written."""
    import subprocess  # noqa: PLC0415
    cmd = [sys.executable, str(DF / "tools" / "context" / "pack.py"), "task", "--project", str(project), "--task", key, "--id", tid]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode == 2 and "budget" in (r.stdout + r.stderr).lower():  # no code model card (a strong default model)
        r = subprocess.run(cmd + ["--budget", str(BUDGET)], capture_output=True, text=True)
    return r.returncode == 0


def failed_share(project: Path, rows: set[tuple[str, str]], gate_only: bool = False) -> tuple[int, int]:
    """(failed, all) code attempts (`checks.jsonl` attempt rows, `outcome`) of these (task, plan row id) pairs — the rows the
    arm's developers worked on (an agent row's `stage` — the row id of its brief)."""
    f = n = 0
    for key in {k for k, _ in rows}:
        ids = {key if t == "S" else t for k, t in rows if k == key}  # short path: attempts under the task key (the gate)
        if "S" in {t for k, t in rows if k == key}:
            ids.add("None")  # `/jdi-fix`: no plan or state file — the gate writes id null
        for r in journal.check_rows(tasks_root(project) / key):
            if gate_only and r.get("by") != "selfcheck.py gate":  # the code A/B: the gate is the one check both arms pass
                continue
            if r.get("mode") == ATTEMPT and r.get("role") == "code" and str(r.get("id")) in ids:
                n += 1
                f += r.get("outcome") == "fail"
    return f, n


def report(project: Path) -> dict:
    agents = [r for r in metrics.project_rows(project)
              if r.get("kind") == "agent" and role_key(r.get("role")) == "code" and r.get("context") in ("pack", "full")
              and r.get("row") and r.get("launch", "new") == "new"]
    out = {}
    for a in ("pack", "full"):
        rs = [r for r in agents if r["context"] == a]
        st = [r["start_tokens"] for r in rs if isinstance(r.get("start_tokens"), int)]
        tk = [r["tokens"] for r in rs if isinstance(r.get("tokens"), int)]
        f, n = failed_share(project, {(r["key"], str(r["row"])) for r in rs if r.get("key")})
        out[a] = {"agents": len(st), "start_median": statistics.median(st) if st else None,
                  "tokens_median": statistics.median(tk) if tk else None, "failed_share": round(f / n, 2) if n else None}
    p, f = out["pack"], out["full"]
    if min(p["agents"], f["agents"]) < MIN or None in (p["start_median"], f["start_median"], p["tokens_median"], f["tokens_median"]):
        out["verdict"] = "measuring"
        out["why"] = f"under {MIN} first developer launches with start tokens in an arm (pack {p['agents']}, full {f['agents']})"
    elif None in (p["failed_share"], f["failed_share"]):
        out["verdict"] = "measuring"
        out["why"] = "no code attempts with a row id in an arm — quality unknown (result.py check code … --id <T>)"
    elif (p["start_median"] <= (1 - GAIN) * f["start_median"] and p["tokens_median"] <= f["tokens_median"]
          and p["failed_share"] <= f["failed_share"] + WORSE):
        out["verdict"] = "pack"
        out["why"] = "start and tokens lower, attempts not worse — set .jdi/settings.json context_pack: on"
    else:
        out["verdict"] = "full"
        out["why"] = "the pack does not pay (start, tokens or attempts) — set .jdi/settings.json context_pack: off"
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Context pack A/B for developers on strong models")
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("arm")
    a.add_argument("project")
    a.add_argument("--task", required=True)
    a.add_argument("--id", required=True)
    c = sp.add_parser("code")
    c.add_argument("project")
    c.add_argument("--task", required=True)
    r = sp.add_parser("report")
    r.add_argument("project")
    r.add_argument("--json", action="store_true")
    args = ap.parse_args()
    project = Path(args.project).expanduser().resolve()
    if args.cmd == "arm":
        if rules_pack(project, args.task, args.id):
            print("context: pack — the code model reads a rules pack (`rules: pack`): packs by models.md, not in the A/B")
            return 0
        which, why = arm(project, args.task, args.id)
        if which == "pack" and not build(project, args.task, args.id):
            which, why = "full", "the pack was not built (pack.py task failed) — the row goes as full"
        print(f"context: {which} — {why}")
        print(f"Context A/B: {which} {args.id}")
        if which == "pack":
            print(PACK_LINE.format(key=args.task, tid=args.id))
        return 0
    if args.cmd == "code":
        try:
            which, why = code_arm(project, args.task)
        except ValueError as e:
            print(f"ab.py: --task: {e}")
            return 2
        print(f"code: {which} — {why}")
        return 0
    rep = report(project)
    code = code_report(project)
    if args.json:
        print(json.dumps({**rep, "code": code}, ensure_ascii=False))
        return 0
    for x in ("pack", "full"):
        v = rep[x]
        print(f"{x}: agents {v['agents']}, start median {v['start_median']}, tokens median {v['tokens_median']}, "
              f"failed attempts {v['failed_share']}")
    print(f"verdict: {rep['verdict']} — {rep['why']}")
    for x in ("self", "agent"):
        v = code[x]
        print(f"code {x}: tasks {v['tasks']}, tokens median {v['tokens_median']}, first pass {v['first_pass']}, "
              f"failed attempts {v['failed_share']}")
    print(f"code verdict: {code['verdict']} — {code['why']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
