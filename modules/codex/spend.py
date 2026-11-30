"""Write the measured Codex coordinator usage for a JDI task."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from hooks import load, transcript
import usage
import workdir

COUNTERS = ("input_tokens", "cached_input_tokens", "output_tokens")


def measure(path, project, since):
    if not path:
        return None
    baseline = dict.fromkeys(COUNTERS, 0)
    latest = None
    times = []
    belongs = False
    models = set()
    try:
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                try:
                    record = json.loads(line)
                    stamp = usage.ts(record.get("timestamp"))
                except (ValueError, TypeError, AttributeError):
                    continue
                payload = record.get("payload") or {}
                if record.get("type") == "session_meta":
                    belongs = Path(payload.get("cwd") or "/").resolve().is_relative_to(project)
                    if not belongs:
                        return None
                if stamp is None or stamp.tzinfo is None:
                    continue
                if record.get("type") == "turn_context" and stamp >= since and isinstance(payload.get("model"), str):
                    models.add(payload["model"])
                if record.get("type") != "event_msg" or payload.get("type") != "token_count":
                    continue
                info = payload.get("info") or {}
                count = info.get("total_token_usage") or {}
                if not all(type(count.get(k)) is int and count[k] >= 0 for k in COUNTERS):
                    continue
                if stamp < since:
                    baseline = count
                elif latest != count:
                    latest = count
                    times.append(stamp.isoformat())
    except OSError:
        return None
    if not belongs or latest is None or any(latest[k] < baseline[k] for k in COUNTERS):
        return None
    uncached = latest["input_tokens"] - baseline["input_tokens"]
    cached = latest["cached_input_tokens"] - baseline["cached_input_tokens"]
    return {
        "tokens": {"input_tokens": max(0, uncached - cached), "cache_read_input_tokens": cached,
                   "cache_creation_input_tokens": 0, "output_tokens": latest["output_tokens"] - baseline["output_tokens"]},
        "times": times, "models": sorted(models), "calls": len(times), "cost": None,
        "active": usage.active_sec(times), "rewrite": 0,
    }


def snapshot_path(project, task, thread):
    """Where a snapshot is written: `.jdi/state/codex-usage/<task>/<thread>.json` (folder made)."""
    return workdir.state_path(project, f"codex-usage/{task}/{thread}.json", write=True)


def archive(project, task):
    """A task's snapshots {thread: path}: the old folder `.jdi/tmp/codex-usage/<task>` first, the new one over it."""
    found = {}
    for folder in reversed(workdir.state_paths(project, f"codex-usage/{task}")):
        found.update({path.stem: path for path in folder.glob("*.json")})
    return found


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]*", value)


def save(project, task, thread, stats):
    target = snapshot_path(project, task, thread)
    from stage import write_state
    write_state(target, stats)


def snapshot(project, thread, path, agent=None, role=None):
    """Keep completed role usage and coordinator usage before a fresh CLI thread."""
    if not identifier(thread) or (agent is not None and not identifier(agent)):
        return
    marks = [mark for mark in load(project) if mark.get("session") == thread and identifier(mark["task"])]
    if len(marks) != 1:
        return
    mark = marks[0]
    stats = measure(Path(path) if path else transcript(agent or thread), project, usage.ts(mark["time"]))
    if stats:
        if agent:
            stats.update(id=agent, role=role, description=f"Codex role {role}")
        save(project, mark["task"], agent or thread, stats)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path)
    parser.add_argument("--task", required=True)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--total", action="store_true")
    parser.add_argument("--task-kind")
    parser.add_argument("--size")
    args = parser.parse_args()
    if not identifier(args.task):
        parser.error("invalid task key")
    project = args.project.resolve()
    slices = {}
    for thread, path in archive(project, args.task).items():
        try:
            slices[thread] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    marks = [mark for mark in load(project) if mark["task"] == args.task and identifier(mark.get("session"))]
    for mark in marks:
        thread = mark["session"]
        stats = measure(transcript(thread), project, usage.ts(mark["time"]))
        if stats and thread not in slices:
            slices[thread] = stats
    if not slices:
        parser.exit(1, "no measured Codex coordinator usage for this task\n")
    total = sum(usage.total(stats["tokens"]) for stats in slices.values())
    if args.total:
        print(json.dumps({"tokens": total}))
        return
    report = [f"# Codex usage — {args.task}", "",
              "Measured coordinator threads and JDI roles with local transcripts. Pricing is unavailable.", "",
              "| Thread | Role | Model | Tokens |", "|---|---|---|---:|"]
    threads = []
    agents = []
    for thread, stats in sorted(slices.items()):
        stats.update(start=usage.ts(stats["times"][0]), end=usage.ts(stats["times"][-1]))
        role = stats.get("role")
        if role:
            agents.append(stats)
        else:
            threads.append((thread, stats))
        report.append(f"| {thread} | {role or 'coordinator'} | {', '.join(stats['models']) or '—'} | {usage.total(stats['tokens']):,} |")
    report.extend(("", f"Total measured tokens: **{total:,}**", ""))
    if args.write:
        dest = project / "docs/tasks" / args.task / "usage.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("\n".join(report), encoding="utf-8")
        print(f"written: {dest}")
        usage.journal_task(project, args, agents, threads, {"usage_scope": "local-transcripts"})
    else:
        print("\n".join(report))


if __name__ == "__main__":
    main()
