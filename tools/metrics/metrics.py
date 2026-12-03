#!/usr/bin/env python3
"""Metrics journal: one JSON line per run — a task and its agents, A/B, review on a real MR, framework checks.

  metrics.py add <journal> --kind KIND [field=value ...]   — append a line (a number as a number; "n/a" — no metric, not 0)
  metrics.py summary <journal> [--kind KIND] [--threshold 30] — per kind (and group — field `group`): median for estimates;
      the last line against the median of previous ones (up to 10) — worsening above the threshold is marked; share passed
      the first time; "cut" — separately; an agent row — by its role in one set (`roles.py`)
  metrics.py backfill-checks <project>   — task rows with check_minutes 0 and runs in the check journals: recomputed

Journals: project — `<project>/.jdi/metrics.jsonl` (local, not in the project's git; written by `usage.py --write`);
framework — `maintain/metrics.jsonl` (in git; written by `maintain/tools/check/all.py`, A/B and MR review lines — `add`
 by `maintain/tools/ab/prompts.md`, «Result»). Group (`group`) — what is compared with each other: for a task — kind and size.
Local model speed (`tps`, `prompt_tps`, `ttft_ms`, `mem_mb`, `provider`) — from the server reply
(`tools/models/metrics.py parse --journal`) or the runtime slot `runtime.metrics`; `tps` and `prompt_tps` — higher is better.
A line holds only what decisions are made by: no machine paths, names or secrets (`maintain/tools/check/portable.py`).
The journal does not measure quality — the judge and a human still decide it; the journal highlights spend, time and
the share passed. Old Russian values (outcome «оборвано», «нет») are still read (`tools/lang/terms.py`).
"""
import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # roles.py — also when this file is loaded by path
from terms import en, forms  # noqa: E402
from roles import role_key  # noqa: E402 — tools/metrics/roles.py, next to this file

PROJECT_JOURNAL = Path(".jdi") / "metrics.jsonl"
FRAMEWORK_JOURNAL = Path(__file__).resolve().parents[2] / "maintain" / "metrics.jsonl"
HIGHER_BETTER = {"first_pass", "found", "found_after", "tps", "prompt_tps"}  # any other number — higher is worse (tokens, time)
ESTIMATE = ("minutes", "tokens", "cost", "check_minutes")  # estimate of a task of the same kind and size (group) by them
TEXT = {"kind", "time", "group", "key", "outcome", "role", "stage", "model", "verdict", "size", "task_kind", "provider"}
MODEL = ("tps", "prompt_tps", "ttft_ms", "mem_mb")  # local model speed (`tools/models/metrics.py`): median — the "model" line


def _clean(path: Path, row: dict) -> dict:
    """A row for a journal at `path` without machine paths: every text through `workdir.journal_row` — the root (the
    journal's folder's parent) → `.`, temp and home folders; one way for `append` and `rewrite_lines`."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
    from workdir import journal_row  # noqa: PLC0415
    up = Path(os.path.abspath(path)).parents  # the given form, not resolved: `journal_text` adds the resolved one
    return journal_row(up[1] if len(up) > 1 else path.parent, row)


def append(path: Path, row: dict):
    """One row into a metrics journal (`maintain/metrics.jsonl` is committed; `.jdi/metrics.jsonl` — the same way),
    without machine paths (`_clean`)."""
    row = _clean(path, row)
    row = {**row, "time": row.get("time") or datetime.now(timezone.utc).isoformat(timespec="seconds")}
    row = {"time": row.pop("time"), **row}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def project_journal(project: Path) -> Path:
    """The project's metrics journal — `.jdi/metrics.jsonl` (an older install — its old place, `workdir.work_path`);
    every reader and writer of it goes through this module (`project_rows`, `append`, `rewrite_lines`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
    from workdir import work_path  # noqa: PLC0415
    return work_path(Path(project), PROJECT_JOURNAL.name)


def project_rows(project: Path) -> list[dict]:
    """Rows of the project's metrics journal."""
    return load(project_journal(project))


def value(text: str):
    try:
        return int(text)
    except ValueError:
        try:
            return float(text)
        except ValueError:
            return text


def group_of(r: dict) -> tuple[str, str]:
    """(kind, group) a row is compared within: an agent — by its role in the one set (`roles.role_key`: `df-architect` and
    `jdi-architect` — one group), else — the row's `group`."""
    kind = r.get("kind", "?")
    if kind == "agent" and r.get("role"):
        return kind, role_key(r.get("role"))
    return kind, r.get("group", "")


def summary(rows: list[dict], threshold: float) -> list[str]:
    groups = {}
    for r in rows:
        groups.setdefault(group_of(r), []).append(r)
    out = []
    for (kind, group), rs in sorted(groups.items()):
        title = f"{kind}{' / ' + group if group else ''}: lines {len(rs)}"
        cut = [r for r in rs if r.get("outcome") in forms("metrics.cut")]
        done = [r for r in rs if r.get("outcome") not in forms("metrics.cut")]
        firsts = [r["first_pass"] for r in done if isinstance(r.get("first_pass"), (int, bool))]
        if firsts:
            title += f"; passed the first time — {round(100 * sum(firsts) / len(firsts))}%"
        if cut:
            title += f"; {en('metrics.cut')} — {len(cut)} (not in the passed share)"
        out.append(title)
        typical = [f"{f} {round(statistics.median(vs), 1)}" for f in ESTIMATE
                   if (vs := [r[f] for r in done if isinstance(r.get(f), (int, float)) and not isinstance(r.get(f), bool)])]
        if typical:
            out.append("  median (for estimates): " + ", ".join(typical))
        speed = [f"{f} {round(statistics.median(vs), 1)}" for f in MODEL
                 if (vs := [r[f] for r in done if isinstance(r.get(f), (int, float)) and not isinstance(r.get(f), bool)])]
        if speed:
            providers = sorted({str(r["provider"]) for r in done if r.get("provider")})
            out.append("  model (median): " + ", ".join(speed) + (f"; provider {', '.join(providers)}" if providers else ""))
        last, prev = done[-1] if done else None, done[-11:-1]
        if not last or not prev:
            continue
        for field, v in last.items():
            if field in TEXT or not isinstance(v, (int, float)) or isinstance(v, bool):
                continue
            past = [p[field] for p in prev if isinstance(p.get(field), (int, float)) and not isinstance(p.get(field), bool)]
            if not past:
                continue
            med = statistics.median(past)
            if not med:
                continue
            change = (v - med) * 100 / med
            worse = -change if field in HIGHER_BETTER else change
            mark = "  " + en("metrics.worse") if worse > threshold else ""
            out.append(f"  {field}: {v} (median of previous {round(med, 1)}, {'+' if change >= 0 else ''}{round(change)}%){mark}")
    return out


def rewrite_lines(path: Path, keep=None, change=None) -> int:
    """The journal rewritten line by line, atomically (a temp file, then a rename): a parsed row — dropped when `keep(row)`
    is false, replaced when `change(row)` returns a row; anything else (an unparsable or blank line) — kept as it was.
    Returns the count of changed rows. A replaced row — without machine paths, as `append` writes it (`_clean`)."""
    out, n = [], 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if not isinstance(row, dict):
            out.append(line)
            continue
        if keep and not keep(row):
            n += 1
            continue
        new = change(row) if change else None
        out.append(json.dumps(_clean(path, new), ensure_ascii=False) if new is not None else line)
        n += new is not None
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("".join(x + "\n" for x in out), encoding="utf-8")
    tmp.replace(path)
    return n


def check_seconds(rows: list[dict]) -> float:
    """Seconds of the check runs (`checks.jsonl` rows: parts' `sec`, numbers only) — one count for every writer and reader."""
    return sum(p.get("sec") for r in rows for p in r.get("parts", []) if isinstance(p, dict)
               and isinstance(p.get("sec"), (int, float)) and not isinstance(p.get("sec"), bool))


def backfill_checks(project: Path) -> list[str]:
    """Task rows with `check_minutes` 0 or missing whose check journals (the project's and nested repositories' —
    `journal.check_rows`) hold run seconds: the minutes recomputed, `check_minutes_backfilled` — the date (older
    rows counted only the project root). Other rows — untouched. Lines: what changed."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
    from journal import check_rows  # noqa: PLC0415
    from workdir import task_dir  # noqa: PLC0415
    path = project_journal(project)
    out = []

    def change(r: dict):
        if r.get("kind") != "task" or not isinstance(r.get("key"), str) or r.get("check_minutes") not in (0, 0.0, None):
            return None
        try:
            folder = task_dir(project, r["key"])
        except ValueError:  # a key no task folder can have — nothing to recount
            return None
        sec = check_seconds(check_rows(folder))
        if sec <= 0:
            return None
        out.append(f"{r['key']}: check_minutes 0 → {round(sec / 60, 1)}")
        return {**r, "check_minutes": round(sec / 60, 1), "check_minutes_backfilled": datetime.now(timezone.utc).date().isoformat()}
    if path.is_file():
        rewrite_lines(path, change=change)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("journal")
    a.add_argument("--kind", required=True)
    a.add_argument("fields", nargs="*", help="field=value")
    b = sub.add_parser("backfill-checks", help="recompute check_minutes 0 of task rows from the check journals")
    b.add_argument("project")
    s = sub.add_parser("summary")
    s.add_argument("journal")
    s.add_argument("--kind")
    s.add_argument("--threshold", type=float, default=30)
    args = p.parse_args()
    if args.cmd == "backfill-checks":
        lines = backfill_checks(Path(args.project).expanduser().resolve())
        print("\n".join(lines) if lines else "nothing to backfill")
        return 0
    path = Path(args.journal)
    if args.cmd == "add":
        row = {"kind": args.kind}
        for f in args.fields:
            k, _, v = f.partition("=")
            row[k] = value(v)
        append(path, row)
        return 0
    rows = [r for r in load(path) if not args.kind or r.get("kind") == args.kind]
    if not rows:
        print(f"{path}: no lines — nothing to estimate by, say so")
        return 0
    print("\n".join(summary(rows, args.threshold)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
