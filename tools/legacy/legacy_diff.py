#!/usr/bin/env python3
"""Register of differences between the new code and legacy (`approaches/process/legacy-refactor.md#legacy-defects`).

  legacy_diff.py add <project> --task KEY --where PLACE --was OUTCOME --now OUTCOME --why "CLASS: REASON"
                              --policy fix|legacy [--test TEST]
                                          — a row LD<n> in {TASKS}/KEY/legacy-diff.md (created by the first row);
                                            `--policy fix` needs `--test` (the test of the fixed behaviour)
  legacy_diff.py set <project> --task KEY LD<n> [--test T] [--now N] [--why W]
                                          — change cells of a row (a test that pinned the defect replaced by the new one)
  legacy_diff.py show <project> --task KEY [--policy fix|legacy] [--limit N]
                                          — the rows of the task (cells cut to 120 characters)
  legacy_diff.py summary <project> [--policy fix|legacy] [--limit N]
                                          — the rows of every {TASKS}/*/legacy-diff.md, the task key first
                                            (a folder whose name is not a task key — skipped)

KEY — a task key of `tools/modules/workdir.py` (`TASK_KEY`: letters, digits, `_`, `.`, `-`; not `.` or `..`).

`legacy` in the CLI is `as legacy` in the file. The file is written only by this module: under an exclusive lock
(`<project>/.jdi/tmp/legacy-diff.lock`), through a temporary file and `os.replace`; `show` and `summary` read without a lock.
Exit: 0 — done; 1 — wrong input (one line in stderr); 2 — no such task, file or row.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "data"))
sys.path.insert(0, str(DF / "tools" / "modules"))
from jdi_state import locked  # noqa: E402
import workdir  # noqa: E402 — the task key and folder: one source
from workdir import WORK  # noqa: E402 — the work folder

COLUMNS = ("ID", "Where", "Was", "Now", "Why", "Test", "Policy")
KEYS = ("id", "where", "was", "now", "why", "test", "policy")
POLICIES = {"fix": "fix", "legacy": "as legacy"}
EMPTY = "—"
LIMIT = 30   # rows `show` and `summary` print by default
CELL = 120   # characters of a cell in the output
FILE = "legacy-diff.md"


class Fail(Exception):
    def __init__(self, msg: str, code: int = 1):
        super().__init__(msg)
        self.code = code


def header(task: str) -> str:
    return (f"# Legacy differences — {task}\n\nBehaviour of the new code that differs from legacy "
            "(`approaches/process/legacy-refactor.md#legacy-defects`). Written only by "
            "`tools/legacy/legacy_diff.py`.\n\n")


def valid_task(task: str) -> bool:
    try:
        workdir.check_key(task)
    except ValueError:
        return False
    return True


def check_task(task: str) -> None:
    if not valid_task(task):
        raise Fail(f"wrong task key: {task!r}")


def task_dir(project: Path, task: str) -> Path:
    check_task(task)
    return workdir.task_dir(project, task)


def path_of(project: Path, task: str) -> Path:
    return task_dir(project, task) / FILE


def _cell(v) -> str:
    s = " ".join(str(v or "").split())
    return s.replace("\\", "\\\\").replace("|", "\\|") or EMPTY


def _split(line: str) -> list[str]:
    cells, cur, i = [], [], 0
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    while i < len(line):
        c = line[i]
        if c == "\\" and i + 1 < len(line) and line[i + 1] in "\\|":
            cur.append(line[i + 1])
            i += 2
            continue
        if c == "|":
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    if "".join(cur).strip():
        cells.append("".join(cur).strip())
    return cells


def load(project: Path, task: str) -> list[dict]:
    p = path_of(project, task)
    if not p.is_file():
        return []
    rows = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        if not ln.startswith("| LD"):
            continue
        cells = _split(ln)
        if len(cells) != len(KEYS):
            continue
        rows.append({k: ("" if v == EMPTY else v) for k, v in zip(KEYS, cells)})
    return rows


def _write(project: Path, task: str, rows: list[dict]) -> None:
    p = path_of(project, task)
    lines = [header(task), "| " + " | ".join(COLUMNS) + " |\n", "|" + "---|" * len(COLUMNS) + "\n"]
    lines += ["| " + " | ".join(_cell(r[k]) for k in KEYS) + " |\n" for r in rows]
    tmp = p.with_name(p.name + ".tmp")  # a reader never sees a half-written file
    tmp.write_text("".join(lines), encoding="utf-8")
    os.replace(tmp, p)


def _lock(project: Path):
    lock = project / WORK / "tmp" / "legacy-diff.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    return open(lock, "a+")


def _num(rid: str) -> int:
    return int(rid[2:]) if rid[:2] == "LD" and rid[2:].isdigit() else 0


def _need_task(project: Path, task: str) -> None:
    if not task_dir(project, task).is_dir():
        raise Fail(f"no task {task}", 2)


def add(project: Path, task: str, **f) -> str:
    policy = POLICIES.get(f.get("policy") or "")
    if not policy:
        raise Fail("--policy is fix or legacy")
    for k in ("where", "was", "now", "why"):
        if not " ".join(str(f.get(k) or "").split()):
            raise Fail(f"--{k} is empty")
    test = " ".join(str(f.get("test") or "").split())
    if policy == "fix" and not test:
        raise Fail("policy fix needs --test (the test of the fixed behaviour)")
    _need_task(project, task)
    with _lock(project) as h, locked(h):
        rows = load(project, task)
        rid = f"LD{max([_num(r['id']) for r in rows] + [0]) + 1}"
        rows.append({"id": rid, "where": f["where"], "was": f["was"], "now": f["now"], "why": f["why"],
                     "test": test, "policy": policy})
        _write(project, task, rows)
    return rid


def update(project: Path, task: str, rid: str, **f) -> dict:
    changes = {k: " ".join(str(v).split()) for k, v in f.items() if k in ("test", "now", "why") and v is not None}
    if not changes:
        raise Fail("nothing to change: give --test, --now or --why")
    if any(not v for v in changes.values()):
        raise Fail("an empty value")
    _need_task(project, task)
    if not path_of(project, task).is_file():
        raise Fail(f"no {FILE} in {task}", 2)
    with _lock(project) as h, locked(h):
        rows = load(project, task)
        row = next((r for r in rows if r["id"] == rid), None)
        if row is None:
            raise Fail(f"no row {rid} in {task}", 2)
        row.update(changes)
        _write(project, task, rows)
    return row


def summary(project: Path, policy: str | None = None) -> list[dict]:
    out = []
    for p in sorted(workdir.tasks_root(project).glob(f"*/{FILE}")):
        if not valid_task(p.parent.name):  # a folder no command can write to — skipped, the rest still listed
            continue
        for r in load(project, p.parent.name):
            if policy is None or r["policy"] == POLICIES[policy]:
                out.append({"task": p.parent.name, **r})
    return out


def _cut(v: str) -> str:
    return v if len(v) <= CELL else v[:CELL - 1] + "…"


def _table(rows: list[dict], limit: int, with_task: bool) -> list[str]:
    cols = (("task",) if with_task else ()) + KEYS
    names = (("Task",) if with_task else ()) + COLUMNS
    out = ["| " + " | ".join(names) + " |"]
    for r in rows[:max(limit, 0)]:
        out.append("| " + " | ".join(_cell(_cut(r[k])) for k in cols) + " |")
    if len(rows) > limit:
        out.append(f"… {len(rows) - max(limit, 0)} more (--limit)")
    return out


def _filter(rows: list[dict], policy: str | None) -> list[dict]:
    return rows if policy is None else [r for r in rows if r["policy"] == POLICIES[policy]]


class Parser(argparse.ArgumentParser):
    def error(self, message):
        print(f"legacy_diff.py: {message.splitlines()[0]}", file=sys.stderr)
        sys.exit(1)


def build() -> argparse.ArgumentParser:
    ap = Parser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    choices = list(POLICIES)

    a = sub.add_parser("add")
    a.add_argument("project")
    a.add_argument("--task", required=True)
    a.add_argument("--where", required=True)
    a.add_argument("--was", required=True)
    a.add_argument("--now", required=True)
    a.add_argument("--why", required=True)
    a.add_argument("--policy", required=True, choices=choices)
    a.add_argument("--test", default="")

    s = sub.add_parser("set")
    s.add_argument("project")
    s.add_argument("--task", required=True)
    s.add_argument("id")
    s.add_argument("--test")
    s.add_argument("--now")
    s.add_argument("--why")

    w = sub.add_parser("show")
    w.add_argument("project")
    w.add_argument("--task", required=True)
    w.add_argument("--policy", choices=choices)
    w.add_argument("--limit", type=int, default=LIMIT)

    m = sub.add_parser("summary")
    m.add_argument("project")
    m.add_argument("--policy", choices=choices)
    m.add_argument("--limit", type=int, default=LIMIT)
    return ap


def run(a: argparse.Namespace) -> int:
    project = Path(a.project)
    if a.cmd == "add":
        rid = add(project, a.task, where=a.where, was=a.was, now=a.now, why=a.why, policy=a.policy, test=a.test)
        print(f"{rid} added — {workdir.TASKS_REL}/{a.task}/{FILE}")
    elif a.cmd == "set":
        update(project, a.task, a.id, test=a.test, now=a.now, why=a.why)
        print(f"{a.id} updated")
    elif a.cmd == "show":
        rows = _filter(load(project, a.task), a.policy)
        if not rows:
            print(f"no legacy differences in {a.task}")
            return 0
        print("\n".join(_table(rows, a.limit, False)))
    else:
        rows = summary(project, a.policy)
        if rows:
            print("\n".join(_table(rows, a.limit, True)))
        print(f"{len(rows)} rows in {len({r['task'] for r in rows})} tasks")
    return 0


def main(argv=None) -> int:
    a = build().parse_args(argv)
    try:
        return run(a)
    except Fail as e:
        print(f"legacy_diff.py: {e}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main())
