#!/usr/bin/env python3
"""Record and summarize machine-local framework events and project feedback."""

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from jdi_state import is_temp, locked, state_dir
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
from journal import framework_log_rows  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
from workdir import TASKS_REL  # noqa: E402 — the one source of the task folder path

FILES = {"changes": "changes.jsonl", "feedback": "feedback.jsonl"}
DEFAULT_LIMIT = 30
VALID_TASK = re.compile(r"[\w.-]{1,120}")


def log_path(stream):
    return state_dir() / "framework" / FILES[stream]


def installed_version(project):
    try:
        path = project / ".jdi" / "framework"
        stamp = path / ("version.json" if path.is_symlink() else "VERSION")
        data = json.loads(stamp.read_text(encoding="utf-8"))
        return data.get("version") or data.get("source") or "unknown"
    except (OSError, ValueError, AttributeError):
        return "unknown"


def read_events(handle):
    for line in handle:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            yield row


def append(stream, rows, unique=False):
    """Rows of a project under the system temp folder (`jdi_state.is_temp`) are not written to a journal outside it
    (a proof or a fixture must not fill the user's journal) and are not counted; the journal itself in a temp folder
    (`JDI_HOME` of a proof) takes them."""
    if rows and not is_temp(state_dir()):
        rows = [row for row in rows if not (row.get("project") and is_temp(row["project"]))]
    if not rows:
        return 0
    path = log_path(stream)
    state_dir().mkdir(mode=0o700, parents=True, exist_ok=True)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a+", encoding="utf-8") as handle, locked(handle):
        seen = set()
        if unique:
            handle.seek(0)
            seen = {row.get("id") for row in read_events(handle)}
        count = 0
        for row in rows:
            if unique and row["id"] in seen:
                continue
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
            if unique:
                seen.add(row["id"])
        handle.flush()
        return count


def metadata(project):
    return {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project": str(project.resolve()),
        "version": installed_version(project),
    }


def installation(project, before, stage, code, action):
    row = {**metadata(project), "action": action, "before": before, "stage": stage, "exit": code}
    append("changes", [row])
    if code or stage in {"runtime-setup", "runtime-check"}:
        append("feedback", [{**row, "kind": "installer-failure"}])


def hook_failure(project):
    if project:
        try:
            append("feedback", [{**metadata(Path(project)), "kind": "hook-failure"}])
        except OSError:
            pass


def slow_hook(project, hook, seconds):
    """A hot path over its budget on a live project (`resume.py hook`): the workshop sees which project and how long."""
    try:
        append("feedback", [{**metadata(Path(project)), "kind": "slow-hook", "hook": hook, "seconds": round(seconds, 1)}])
    except OSError:
        pass


def task_feedback(project, key, usage_failed=False):
    """Index framework-scoped signals by task and row; source text stays in the project."""
    if not VALID_TASK.fullmatch(key) or key in {".", ".."}:
        return 0
    source = Path(TASKS_REL) / key / "rules-log.md"
    base = {**metadata(project), "task": key}
    rows = [{**base, "kind": kind, "artifact": source.as_posix(), "row": rid}
            for rid, kind in framework_log_rows(project / source)]
    if usage_failed:
        rows.append({**base, "kind": "runtime-usage-failure"})
    for row in rows:
        key_fields = [row["project"], key, row["kind"], row.get("row", "")]
        row["id"] = hashlib.sha256(json.dumps(key_fields).encode()).hexdigest()
    return append("feedback", rows, unique=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("paths")
    inspect = actions.add_parser("version")
    inspect.add_argument("project", type=Path)
    event = actions.add_parser("install-event")
    event.add_argument("project", type=Path)
    event.add_argument("before")
    event.add_argument("stage")
    event.add_argument("code", type=int)
    event.add_argument("operation", choices=("install", "update", "remove"))
    collect = actions.add_parser("collect")
    collect.add_argument("project", type=Path)
    collect.add_argument("task")
    report = actions.add_parser("report")
    report.add_argument("stream", choices=FILES, default="feedback", nargs="?")
    report.add_argument("--limit", type=int, choices=range(1, 1001), metavar="1..1000", default=DEFAULT_LIMIT)
    args = parser.parse_args()
    try:
        if args.action == "paths":
            print(json.dumps({stream: str(log_path(stream)) for stream in FILES}, ensure_ascii=False, indent=2))
        elif args.action == "version":
            print(installed_version(args.project))
        elif args.action == "install-event":
            installation(args.project, args.before, args.stage, args.code, args.operation)
        elif args.action == "collect":
            print(f"JDI feedback: {task_feedback(args.project, args.task)} new signals")
        else:
            path = log_path(args.stream)
            try:
                with path.open(encoding="utf-8") as handle, locked(handle, shared=True):
                    rows = list(read_events(handle))
            except FileNotFoundError:
                rows = []
            counts = Counter(row.get("kind") or row.get("stage") or "unknown" for row in rows)
            print(json.dumps({"path": str(path), "counts": counts, "omitted": max(0, len(rows) - args.limit),
                              "events": rows[-args.limit:]}, ensure_ascii=False, indent=2))
    except OSError as exc:
        parser.exit(1, f"JDI logs: {exc}\n")


if __name__ == "__main__":
    main()
