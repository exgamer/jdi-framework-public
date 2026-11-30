#!/usr/bin/env python3
"""State of the Claude Code session in a folder (slot `runtime.session-state`, `approaches/process/parallel.md`).

  sessions.py state <folder>
      — one JSON line: `{"alive", "pids", "session", "idle_min", "busy", "agents_running", "waiting_permission",
        "pending_tool", "pending_id"}`:
        alive — a `claude` process works in the folder or under it (its cwd: macOS — `lsof`, Linux — `/proc/<pid>/cwd`),
        pids — them; session — the newest transcript of the folder or a subfolder (`<config>/projects/<folder>/<session>.jsonl`,
        the folders of `tools/usage/usage.py`: a subfolder's — by the cwd recorded in it); idle_min — minutes since a
        transcript or one of its agents (`<session>/subagents/*.jsonl`) changed (none — null); agents_running — agent
        transcripts changed within 3 min while a process is alive (none — 0: a killed session's agents left fresh
        transcripts behind); busy — while a process is alive: idle under 3 min, an agent running, or a tool call still
        within its limit (a long test run is work); no process — never (a closed or killed session: its fresh transcripts
        are leftovers), unless the process listing failed (`ps`/`lsof`) — then idle under 3 min; waiting_permission — the newest main transcript has a tool call without its result over
        its limit: 2 min; Bash — its `timeout` (or `BASH_DEFAULT_TIMEOUT_MS`, else 2 min) + 1 min, background — never;
        `LONG` tools (Monitor, a blocking TaskOutput, WebFetch, MCP tools) — 10 min; an agent call — judged by every agent
        transcript changed since the call; pending_tool — its name (`agent:<tool>` for an agent's call), `AskUserQuestion`
        — waits for the user's answer in that window.
  sessions.py state <folder> --session <id>
      — the same JSON plus `"session_alive": bool`: session `<id>` works — its transcript or an agent's changed within
        60 min and a `claude` process of the folder is not the caller's (`CLAUDE_PID`; unset — at least two processes,
        as one may be the caller); no transcript of `<id>` — false.
  sessions.py self
      — the calling session (slot `runtime.session-self`): `{"session", "runtime_pid"}` from `CLAUDE_CODE_SESSION_ID` and
        `CLAUDE_PID` of the command's environment (none — null); a watch left by a cleared session is taken over by it.
Reads only. Exit: 0; 2 — wrong arguments.
"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "usage"))
from usage import encode, first_cwd, project_dirs  # noqa: E402

BUSY_SEC = 180  # a transcript changed this recently — the session or its agent is working
PENDING_SEC = 120  # a tool call without its result longer than this — a prompt waits in the window
BASH_DEFAULT_MS = 120_000  # Claude Code cuts a foreground command at its timeout (default 2 min)
LONG_SEC = 600  # tools that legitimately run long before their result
LONG = ("Monitor", "WebFetch", "WebSearch")
TAIL = 256 * 1024
SESSION_FRESH_MIN = 60  # a named session's transcript (or its agent's) changed this recently — it may still be running


def claude_pids() -> list[int] | None:
    """Processes of Claude Code: the native binary `claude` or the npm package; the listing failed — None."""
    try:
        r = subprocess.run(["ps", "-axo", "pid=,args="], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode:
        return None
    out = r.stdout
    pids = []
    for line in out.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        first = parts[1].split()[0]
        if Path(first).name == "claude" or "@anthropic-ai/claude-code" in parts[1]:
            pids.append(int(parts[0]))
    return pids


def cwds(pids: list[int]) -> dict[int, str] | None:
    """pid → its working folder; the listing failed — None."""
    if not pids:
        return {}
    if platform.system() == "Linux":
        out = {}
        for p in pids:
            try:
                out[p] = os.readlink(f"/proc/{p}/cwd")
            except OSError:
                pass
        return out
    try:
        txt = subprocess.run(["lsof", "-a", "-p", ",".join(map(str, pids)), "-d", "cwd", "-Fpn"],
                             capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    out, cur = {}, None
    for line in txt.splitlines():
        if line.startswith("p") and line[1:].isdigit():
            cur = int(line[1:])
        elif line.startswith("n") and cur is not None:
            out[cur] = line[1:]
    return out


def records(path: Path) -> list[dict]:
    """The last records of a transcript (its tail is enough for a pending call)."""
    try:
        with path.open("rb") as f:
            f.seek(max(0, path.stat().st_size - TAIL))
            lines = f.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("type") in ("user", "assistant"):
            out.append(r)
    return out


def stamp(r: dict, default: float) -> float:
    try:
        return datetime.fromisoformat(str(r["timestamp"]).replace("Z", "+00:00")).timestamp()
    except (KeyError, ValueError):
        return default


def pending(path: Path) -> dict | None:
    """The newest tool call of the transcript without its result: {id, name, input, since}."""
    open_, mt = {}, mtime(path) or time.time()
    for r in records(path):
        content = (r.get("message") or {}).get("content")
        if not isinstance(content, list):
            if r.get("type") == "user":
                open_.clear()  # the user typed: nothing waits
            continue
        for b in content:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use" and r.get("type") == "assistant":
                open_[b.get("id")] = {"id": b.get("id"), "name": b.get("name") or "?", "input": b.get("input") or {},
                                      "since": stamp(r, mt)}
            elif b.get("type") == "tool_result":
                open_.pop(b.get("tool_use_id"), None)
    return max(open_.values(), key=lambda x: x["since"]) if open_ else None


def limit_sec(call: dict) -> float:
    """How long the call may run before its result — longer, it waits for a prompt in the window."""
    name, inp = call["name"], call["input"]
    if name == "Bash":
        try:
            ms = int(inp.get("timeout") or os.environ.get("BASH_DEFAULT_TIMEOUT_MS") or BASH_DEFAULT_MS)
        except (TypeError, ValueError):
            ms = BASH_DEFAULT_MS
        return max(PENDING_SEC, ms / 1000 + 60)
    if name in LONG or name.startswith("mcp__") or (name == "TaskOutput" and inp.get("block", True)):
        return LONG_SEC
    return PENDING_SEC


def waits(call: dict | None, now: float) -> bool:
    if not call or (call["name"] == "Bash" and call["input"].get("run_in_background")):
        return False
    return now - call["since"] > limit_sec(call)


def mtime(p: Path) -> float | None:
    try:
        return p.stat().st_mtime
    except OSError:
        return None


def under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")


def state(folder: Path, sid: str | None = None) -> dict:
    now = time.time()
    root = os.path.realpath(folder)
    found = claude_pids()
    where = cwds(found) if found is not None else None
    seen = where is not None  # the process listing worked: no process in the folder — the session is closed
    pids = sorted(p for p, c in (where or {}).items() if under(os.path.realpath(c), root))
    mains, agents = [], []
    enc = encode(Path(root))
    for base in project_dirs():
        for d in (x for x in base.iterdir() if x.is_dir() and (x.name == enc or x.name.startswith(enc + "-"))):
            if d.name != enc:  # the encoding is lossy: a subfolder's transcripts — by the cwd recorded in them
                cwd = first_cwd(d)
                if not cwd or not under(os.path.realpath(cwd), root):
                    continue
            mains += d.glob("*.jsonl")
            agents += d.glob("*/subagents/*.jsonl")
    times = {p: t for p in mains + agents if (t := mtime(p)) is not None}  # a file gone meanwhile — skipped
    mains, agents = [p for p in mains if p in times], [p for p in agents if p in times]
    newest = max(mains, key=times.get) if mains else None
    idle = round((now - max(times.values())) / 60, 1) if times else None
    running = sum(now - times[a] < BUSY_SEC for a in agents) if pids else 0  # no process — no agent runs any more
    call, tool, waiting = (pending(newest) if newest else None), None, False
    if call and call["name"] in ("Agent", "Task"):
        for sub_t in (a for a in agents if a.parent.parent.name == newest.stem and times[a] >= call["since"] - 1):
            sub = pending(sub_t)
            if sub and waits(sub, now) and now - times[sub_t] > PENDING_SEC:
                waiting, tool, call = True, f"agent:{sub['name']}", sub
                break
    elif waits(call, now):
        waiting, tool = True, call["name"]
    working = bool(pids) and bool(call) and not waiting and call["name"] not in ("Agent", "Task") \
        and not call["input"].get("run_in_background") and now - call["since"] <= limit_sec(call)  # a long command runs
    out = {"alive": bool(pids), "pids": pids, "session": newest.stem if newest else None, "idle_min": idle,
           "busy": idle is not None and (bool(pids) or not seen) and (idle < BUSY_SEC / 60 or running > 0 or working),
           "agents_running": running,
           "waiting_permission": waiting, "pending_tool": tool, "pending_id": call["id"] if waiting else None}
    if sid is not None:
        out["session_alive"] = session_alive(sid, pids, [times[p] for p in mains if p.stem == sid]
                                             + [times[a] for a in agents if a.parent.parent.name == sid], now)
    return out


def session_alive(sid: str, pids: list[int], stamps: list[float], now: float) -> bool:
    """Session `sid` still works: its transcript or an agent's changed within SESSION_FRESH_MIN and a `claude` process
    of the folder is not the caller's own (`CLAUDE_PID`; unknown — at least two processes: one may be the caller)."""
    if not stamps or now - max(stamps) > SESSION_FRESH_MIN * 60:
        return False
    own = os.environ.get("CLAUDE_PID", "")
    others = [p for p in pids if not (own.isdigit() and p == int(own))]
    return len(others) >= (1 if own.isdigit() else 2)


def self_state() -> dict:
    """The calling session: Claude Code puts its session id and process id into every command's environment."""
    pid = os.environ.get("CLAUDE_PID", "")
    return {"session": os.environ.get("CLAUDE_CODE_SESSION_ID") or None, "runtime_pid": int(pid) if pid.isdigit() else None}


def main() -> int:
    if sys.argv[1:] == ["self"]:
        print(json.dumps(self_state()))
        return 0
    args = sys.argv[1:]
    sid = None
    if len(args) == 4 and args[2] == "--session" and args[3]:
        sid = args[3]
        args = args[:2]
    if len(args) != 2 or args[0] != "state":
        print(__doc__)
        return 2
    folder = Path(args[1]).expanduser().resolve()
    print(json.dumps(state(folder, sid)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
