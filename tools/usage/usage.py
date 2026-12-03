#!/usr/bin/env python3
"""Agents and tokens of a /jdi task — from Claude Code transcripts.

Source — <config folder>/projects/<project path>/<session>.jsonl (`$CLAUDE_CONFIG_DIR`, `~/.claude`, `~/.claude-*`) (orchestrator) and
<session>/subagents/agent-*.jsonl + .meta.json (roles). An agent belongs to a task
if its assignment contains the task folder `{TASKS}/<key>` (the old layout too, `workdir.TASK_REF`) or `Task: <key>`
(Russian `Задача:` too). Only reads transcripts; writes only `{TASKS}/<key>/usage.md` with --write (`workdir.task_dir`;
a key other than letters, digits, `_`, `.`, `-` — refused before anything is read or written).

Accuracy: input, cache write and cache read are exact. Output is recorded at the start of
the reply and is understated, thinking text is not saved, so output is a lower bound,
and next to it — visible output (text + tool arguments) in characters.
<subagent_tokens> from the agent completion notice is the context size at the end, not spend.

  usage.py [--project PATH]                 — list of tasks with totals
  usage.py [--project PATH] --task KEY      — task log to stdout
  usage.py [--project PATH] --task KEY --write [--task-kind feature|fix|refactor|migrate|...] [--size S|M|L]
                                            — also rows in the project metrics journal (tools/metrics/metrics.py):
                                              the task and each of its agents (time, tokens, cache hit, outcome "cut";
                                              plan ids of the launch label — `rows`, an architect delta run — `mode: delta`);
                                              stdout ends with `cache hit: <N>%|n/a (agents + orchestrator)`
  usage.py --project PATH --task KEY --recover [--sessions-of FOLDER] [--task-kind K] [--size S]
                                            — a task whose spend never reached the metrics journal (`health.py`
                                              `spend-not-recorded`): only its rows, each `recovered: <date>`; a removed
                                              parallel stage copy — `--sessions-of <its folder>` (transcripts stay)
  usage.py [--project PATH] --session ID [--since ISO] [--match REGEX] [--task KEY] [--out FILE]
                                            — agents of one session without a task key (a full audit): by agent, by stage (description before ":"), total;
                                              --task — only the agents of that task (parallel tasks in one session)
  usage.py [--project PATH] --task KEY --total — one JSON line `{"tokens": N}`: the task's spend so far (agents + orchestrator),
                                              nothing written (`session.py context --task`, the overspend line)
  usage.py [--project PATH] --context [--session ID]
                                            — one JSON line: context of the session's last call (default — the newest
                                              session), `{"tokens", "window", "session", "calls", "compacted"}`; slot
                                              `runtime.context` of module claude-code (`tools/usage/session.py context`)
  usage.py --window HOURS                   — one JSON line: spend of all Claude Code sessions of this machine (every project,
                                              orchestrators and agents) in the last HOURS, `{"hours", "cost", "tokens",
                                              "sessions", "top"}` (cost — input-price units; top — 3 projects by cost); sessions
                                              of other devices and claude.ai are not seen; slot `runtime.spend-window`

Transcript folders — by the project root, not by the session folder: the folder of the root itself, of its subfolders
(session started inside the project) and of its parent folders (only sessions whose transcript has the root path); with
`--session ID` not found there — that session's transcript from any folder (a coordinator started elsewhere). No
transcripts there, or `--task KEY` has no agents there — sessions of any folder whose agents name the project root in
their assignment (and the key): the task's orchestrator ran from another folder; `--context` takes the newest of them.

"Cost" — in units of the model's input price: input 1, cache write 1.25 (TTL 5 min) / 2 (1 hour), cache read
0.05 (Opus 5.5) / 0.025 (Fable 5.1) / 0.1 (others), output 5; the cache write split by TTL — from `usage.cache_creation`.
A non-Claude model (local, via a gateway) — cost "n/a": Claude prices do not apply to it, tokens as in the transcript;
an agent with mixed models — cost of Claude calls only. The agent's model — column "Model" and the journal field `model`.
"Rewrite" — cache writes in calls after a pause longer than the TTL (the cache went cold, the context was written again);
agents' cache lives 5 minutes — so finishing a done agent after a pause costs a write of its whole context.
"Cache hit" — cache read / (cache read + cache write + uncached input), per agent, role and task; no cache read or write
reported (local server without cache fields) — "n/a", not 0; journal field `cache_pct` (number or "n/a").
"Exploration" — searching and reading the project (`recon_call`: Grep, Glob, Read, IDE search, a shell command that only
searches or reads) per role: share of the tool output weight (chars × calls after) and of tool calls; journal fields
`recon_pct`, `recon_calls_pct` of an agent row.
"Active" — the sum of gaps between neighbouring records; a pause longer than 5 minutes without records does not count
(for the task — over the records of all its agents and orchestrator sessions together: parallel agents count once,
nights and waiting for the user do not; journal field `active_minutes`, `minutes` — from the first to the last record),
including waiting for a long command: the tool result record has no run duration (Bash has only the timeout), and the
"call — result" gap cannot be told from waiting for the user's permission; a command longer than 5 minutes is not in "Active".
"""
from __future__ import annotations
import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
from terms import en, find, rx  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plan"))
from plan import row_refs  # noqa: E402 — the one parser of plan row ids in a text (T3, W1, D2)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
from workdir import TASK_REF, check_key, task_dir, task_prefixes  # noqa: E402 — the task folder path



def project_dirs() -> list[Path]:
    """Transcript folders of Claude Code on this machine: `$CLAUDE_CONFIG_DIR/projects` (a second account — another config
    folder), `~/.claude/projects` and `~/.claude-*/projects` (a session started with another config folder than this
    script's environment). Existing only, each once."""
    out = []
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    for d in ([Path(env).expanduser()] if env else []) + [Path.home() / ".claude"] + sorted(Path.home().glob(".claude-*")):
        p = (d / "projects").resolve()
        if p.is_dir() and p not in out:
            out.append(p)
    return out


PROJECTS = project_dirs()
TASK_RE = re.compile(rf"{TASK_REF}|{rx('prompt.task')}\s*([A-Za-z0-9._-]+)")
TASK_PREFIXES = task_prefixes()  # the task folders, new and old: a role's own artifacts, not the project's code
NA = en("metrics.none")  # no metric: "n/a", not 0
FIX_RE = re.compile(r"\bR\d+\b|\breview\b|\bL\d+\b|ревью|замечан", re.I)  # a launch to fix review findings or a log line
LAUNCH_KINDS = ("new", "repeat", "fix", "again", "stopped")
INTERRUPTED = "[Request interrupted"  # Claude Code's user record when a run is cut: the last one — the agent gave no result
FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
IDLE_SEC = 300  # a longer pause is not work: active time — the sum of gaps between records not longer than it
DELTA_RE = re.compile(r"\bdelta\b", re.I)  # an architect launch in mode delta (role-chain.md, «Launch label»: `Architect: delta …`)
AB_RE = re.compile(r"^\s*Context A/B: (pack|full) (\S+)", re.M)  # the brief line of `tools/context/ab.py arm`
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "edit", "write", "patch", "apply_patch", "multiedit"}  # the first
# edit of a project file ends the start: Claude Code and opencode names
PATCH_PATHS = re.compile(r"(?:\*\*\* (?:Add|Update|Delete) File: |\+\+\+ (?:b/)?)(\S+)")
# exploration: searching and reading the project — Claude Code and opencode names, IDE search tools, and a shell
# command whose every part of a chain (`|`, `&&`, `||`, `;`) only searches or reads; a redirect into a file, a heredoc,
# `find -delete/-exec`, `sed -i`, `xargs` of a non-reading command — not exploration
RECON_TOOLS = {"Grep", "Glob", "Read", "LS", "grep", "glob", "read", "list"}
RECON_IDE = re.compile(r"(?:^|__)(?:search_\w+|read_file|list_directory_tree|find_\w+|get_symbol_info)$")
READ_CMD = re.compile(r"^(?:cd|grep|egrep|rg|ag|ack|fd|find|ls|tree|cat|head|tail|wc|sort|uniq|cut|echo|sed\s+-n|"
                      r"git\s+(?:grep|ls-files|log|show|blame))(?:\s|$)")
WRITES = re.compile(r"(?<![0-9&])>|<<|\s-(?:delete|exec|execdir|ok|okdir|fprint\w*)\b|\bsed\s+(?:-\w*\s+)*-i")


def recon_call(name, inp) -> bool:
    """A tool call that explores the project (search, listing, reading), not one that changes or runs it."""
    name = str(name or "")
    if name in RECON_TOOLS or RECON_IDE.search(name):
        return True
    cmd = (inp or {}).get("command") if isinstance(inp, dict) else None
    if name not in ("Bash", "bash") or not isinstance(cmd, str) or not cmd.strip():
        return False
    cmd = re.sub(r"'[^']*'|\"(?:[^\"\\\\]|\\\\.)*\"", "''", cmd)  # quoted patterns: their `|`, `>` are not the shell's
    if WRITES.search(re.sub(r"\d?>\s*(?:&\d|/dev/null)", "", cmd)):  # 2>&1, 2>/dev/null — not a file write
        return False
    parts = [p.strip() for p in re.split(r"\|\||&&|[|;\n]", cmd) if p.strip()]
    parts = [re.sub(r"^xargs(?:\s+-\S+)*\s+", "", p) for p in parts]  # `xargs grep` — the command xargs runs
    return all(READ_CMD.match(p) for p in parts)


def code_edit(inp) -> bool:
    """An edit of the project's files, not of the role's own artifact (a task folder of either layout, `.jdi/`): a role
    writing only its report or design is not «starting the work» by it."""
    inp = inp if isinstance(inp, dict) else {}
    path = inp.get("file_path") or inp.get("filePath") or inp.get("path") or ""
    paths = [path] if path else PATCH_PATHS.findall(str(inp.get("patch") or inp.get("input") or ""))
    return any(p and not any(t in p for t in TASK_PREFIXES) and "/.jdi/" not in p and not p.startswith(".jdi/")
               for p in paths) or not paths
OUTPUT_RATIO = 5  # output price / input price — the one place of the ratio (`models.py` `delegate` imports it)
READ_PRICE = {"claude-opus-5-5": 0.05, "claude-sonnet-5-5": 0.05, "claude-fable-5-1": 0.025, "claude-mythos-5-1": 0.025}  # others — 0.1


def is_claude(model) -> bool:
    """A Claude model or not recorded (`<synthetic>`, empty) — Claude prices apply; otherwise cost "n/a"."""
    return not model or model.startswith("<") or model.startswith("claude")


def plus(acc, cost):
    """Sum of costs, None — "n/a" (non-Claude model): None + None = None."""
    return acc if cost is None else (acc or 0) + cost


def call_cost(u, model):
    """Call cost in units of the model input price; non-Claude model — None."""
    if not is_claude(model):
        return None
    cc = u.get("cache_creation") or {}
    w5, w1h = cc.get("ephemeral_5m_input_tokens"), cc.get("ephemeral_1h_input_tokens")
    if w5 is None and w1h is None:
        w5, w1h = u.get("cache_creation_input_tokens") or 0, 0
    return ((u.get("input_tokens") or 0) + 1.25 * (w5 or 0) + 2 * (w1h or 0)
            + READ_PRICE.get(model, 0.1) * (u.get("cache_read_input_tokens") or 0) + OUTPUT_RATIO * (u.get("output_tokens") or 0))


def encode(path: Path) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def first_cwd(pdir: Path):
    """`cwd` of the folder's newest session (the folder name encoding is lossy: `-` stands for any non-alphanumeric)."""
    for jsonl in sorted(pdir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)[:3]:
        with jsonl.open(encoding="utf-8", errors="replace") as f:
            for _, line in zip(range(50), f):
                m = re.search(r'"cwd":\s*"((?:[^"\\]|\\.)*)"', line)
                if m:
                    return Path(json.loads(f'"{m.group(1)}"'))
    return None


def inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def sessions(project: Path):
    """Main transcripts `<session>.jsonl` of the project: by its root, not by the session folder (cwd)."""
    root = project.resolve()
    enc, out = encode(root), []
    for d in (x for base in PROJECTS for x in base.iterdir()):
        if not d.is_dir():
            continue
        if d.name == enc:
            out += d.glob("*.jsonl")
        elif d.name.startswith(enc + "-"):  # session started in a subfolder of the project
            cwd = first_cwd(d)
            if cwd and inside(cwd, root):
                out += d.glob("*.jsonl")
        elif enc.startswith(d.name + "-"):  # started in a parent folder: only sessions that work in the project
            cwd = first_cwd(d)
            if cwd and inside(root, cwd):
                needle = json.dumps(str(root))[1:-1]
                out += [j for j in d.glob("*.jsonl") if needle in j.read_text(encoding="utf-8", errors="replace")]
    return out


def foreign_sessions(project: Path, key: str | None = None) -> list[Path]:
    """Main transcripts in other folders (an orchestrator started elsewhere: probes, a coordinator) whose agents work in
    this project — the root path in the agent's assignment (brief «Project root: …»), with `key` — also that task key.
    Reads only the head of each agent transcript."""
    needle = json.dumps(str(project.resolve()))[1:-1]
    out = []
    for meta in (m for base in PROJECTS for m in base.glob("*/*/subagents/agent-*.meta.json")):
        main = meta.parent.parent.with_suffix(".jsonl")
        if main in out or not main.is_file():
            continue
        try:
            with meta.with_name(meta.name.replace(".meta.json", ".jsonl")).open(encoding="utf-8", errors="replace") as f:
                head = f.read(8000)
        except OSError:
            continue
        if needle in head and (key is None or key in {a or b for a, b in TASK_RE.findall(head)}):
            out.append(main)
    return out


def ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def window_spend(hours: float) -> dict:
    """Spend of every transcript on this machine within the last `hours` (replies deduplicated by message id)."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    seen, cost, tokens, sessions, by_project = set(), 0.0, 0, set(), {}
    for base in PROJECTS:
        for f in base.rglob("*.jsonl"):
            try:
                if datetime.fromtimestamp(f.stat().st_mtime, timezone.utc) < since:
                    continue
                lines = f.open(encoding="utf-8", errors="replace")
            except OSError:
                continue
            with lines:
                for line in lines:
                    if '"usage"' not in line:
                        continue
                    try:
                        d = json.loads(line)
                        when = ts(d.get("timestamp"))
                    except (json.JSONDecodeError, ValueError):
                        continue
                    msg = d.get("message") or {}
                    u, mid = msg.get("usage"), msg.get("id") or d.get("uuid")
                    if not u or not when or when < since or mid in seen:
                        continue
                    seen.add(mid)
                    c = call_cost(u, msg.get("model")) or 0
                    cost += c
                    tokens += sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                         "cache_read_input_tokens", "output_tokens"))
                    proj = f.relative_to(base).parts[0]
                    sessions.add((proj, f.relative_to(base).parts[1].split(".")[0]))
                    by_project[proj] = by_project.get(proj, 0) + c
    top = sorted(by_project.items(), key=lambda x: -x[1])[:3]
    return {"hours": hours, "cost": round(cost), "tokens": tokens, "sessions": len(sessions),
            "top": [{"project": k.rsplit("-", 1)[-1] if k.count("-") > 3 else k, "cost": round(v)} for k, v in top]}


def read_transcript(path: Path):
    """Tokens per unique reply (one API record is written as several lines), model, time, first assignment."""
    usage_by_msg, models, times, prompt, out_chars = {}, set(), [], "", 0
    call_meta = {}  # reply id → (time of the first line, model)
    events, tool_paths, stop = [], {}, None  # (call number, kind, chars) — what entered the context; Read path by id
    compacted, interrupted = False, False
    recon_ids, recon_events, tool_calls = set(), [], 0  # exploration calls: ids, (call number, chars) of results
    first_edit = None  # the reply that first edits a file — the start ends there

    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("timestamp"):
                times.append(d["timestamp"])
            msg = d.get("message") or {}
            content = msg.get("content")
            if d.get("subtype") == "compact_boundary" or d.get("isCompactSummary"):
                compacted = True
            if d.get("type") == "user":
                for c in content if isinstance(content, list) else [{"type": "text", "text": content or ""}]:
                    if not isinstance(c, dict):
                        continue
                    if c.get("type") == "tool_result":
                        body = c.get("content")
                        size = len(body if isinstance(body, str) else json.dumps(body, ensure_ascii=False))
                        src = tool_paths.get(c.get("tool_use_id"), "")
                        kind = "task documents" if any(t in src for t in TASK_PREFIXES) else "tool output"
                        events.append((len(usage_by_msg), kind, size))
                        if c.get("tool_use_id") in recon_ids:
                            recon_events.append((len(usage_by_msg), size))
                    elif c.get("type") == "text":
                        events.append((len(usage_by_msg), "assignment and messages", len(c.get("text", ""))))
                        interrupted = interrupted or c.get("text", "").startswith(INTERRUPTED)
            if d.get("type") == "user" and not prompt:
                content = msg.get("content")
                if isinstance(content, str):
                    prompt = content
                elif isinstance(content, list):
                    prompt = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
            if d.get("type") == "assistant" and msg.get("usage"):
                interrupted = False  # it went on after the cut
                mid = msg.get("id") or d.get("uuid")
                usage_by_msg[mid] = msg["usage"]
                call_meta.setdefault(mid, (d.get("timestamp"), msg.get("model") or ""))
                if msg.get("stop_reason"):
                    stop = msg["stop_reason"]  # of the last reply: max_tokens — the agent was cut off by the limit
                for c in msg.get("content") or []:
                    if c.get("type") == "text":
                        out_chars += len(c.get("text", ""))
                        events.append((len(usage_by_msg), "model replies", len(c.get("text", ""))))
                    elif c.get("type") == "tool_use":
                        size = len(json.dumps(c.get("input"), ensure_ascii=False))
                        out_chars += size
                        events.append((len(usage_by_msg), "model replies", size))
                        tool_calls += 1
                        if recon_call(c.get("name"), c.get("input")):
                            recon_ids.add(c.get("id"))
                        if first_edit is None and c.get("name") in EDIT_TOOLS and code_edit(c.get("input")):
                            first_edit = mid
                        path = (c.get("input") or {}).get("file_path") if c.get("name") == "Read" else None
                        if isinstance(path, str):
                            tool_paths[c.get("id")] = path
                if msg.get("model") and not msg["model"].startswith("<"):
                    models.add(msg["model"])
    tokens = {k: sum(u.get(k) or 0 for u in usage_by_msg.values()) for k in FIELDS}
    cost, rewrite, prev, context = None, 0, None, 0
    start_tokens, start_context, started = 0, None, first_edit is None
    for mid, u in sorted(usage_by_msg.items(), key=lambda x: call_meta[x[0]][0] or ""):
        if not started:  # calls up to the first edit: what the agent read and thought before starting the work
            start_tokens += sum(u.get(k) or 0 for k in FIELDS)
            if mid == first_edit:
                started = True
                start_context = (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
        when, model = call_meta[mid]
        cost = plus(cost, call_cost(u, model))
        cc = u.get("cache_creation") or {}
        ttl = 3600 if (cc.get("ephemeral_1h_input_tokens") or 0) > (cc.get("ephemeral_5m_input_tokens") or 0) else 300
        written = u.get("cache_creation_input_tokens") or 0
        context = (u.get("input_tokens") or 0) + written + (u.get("cache_read_input_tokens") or 0)
        t_now = ts(when)
        if prev and t_now and (t_now - prev).total_seconds() > ttl and written * 2 > context:
            rewrite += written
        prev = t_now or prev
    # re-reading: what entered the context is read by every following call — weight = chars × calls after
    calls = len(usage_by_msg)
    reread = defaultdict(int)
    for n, kind, size in events:
        reread[kind] += size * max(calls - n, 0)
    recon = {"calls": len(recon_ids), "tools": tool_calls, "w": sum(size * max(calls - n, 0) for n, size in recon_events),
             "all": reread["tool output"] + reread["task documents"]}
    return {
        "recon": recon,
        "start_tokens": start_tokens if first_edit is not None else None,  # no project file edited (a reviewer, an analyst,
        # an architect writing only its artifacts) — no start
        "start_context": start_context,
        "reread": dict(reread),
        "stop": stop,
        "interrupted": interrupted,
        "compacted": compacted,
        "cost": cost if cost is not None or not usage_by_msg else None,
        "rewrite": rewrite,
        "context": context,
        "tokens": tokens,
        "calls": len(usage_by_msg),
        "out_chars": out_chars,
        "models": sorted(models),
        "active": active_sec(times),
        "times": times,
        "start": ts(min(times)) if times else None,
        "end": ts(max(times)) if times else None,
        "prompt": prompt,
    }


def active_sec(times) -> int:
    """Active time: the sum of gaps between neighbouring records, pauses longer than IDLE_SEC do not count."""
    moments = sorted(t for t in (ts(x) for x in times) if t)
    return int(sum(g for g in ((b - a).total_seconds() for a, b in zip(moments, moments[1:])) if g <= IDLE_SEC))


def task_keys(text: str):
    return {a or b for a, b in TASK_RE.findall(text[:3000])}


def collect(mains):
    """All agents of the project's sessions (`mains` — main transcripts)."""
    agents = []
    metas = [m for j in mains for m in j.with_suffix("").glob("subagents/agent-*.meta.json")]
    for meta_path in metas:
        jsonl = meta_path.with_name(meta_path.name.replace(".meta.json", ".jsonl"))
        if not jsonl.exists():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        info = read_transcript(jsonl)
        info.update(
            role=meta.get("agentType", "?"),
            description=meta.get("description", ""),
            session=meta_path.parent.parent.name,
            id=jsonl.stem,
            keys=task_keys(info["prompt"]) | task_keys(meta.get("description", "")),
        )
        agents.append(info)
    return agents


def total(t):
    return sum(t.values())


def fmt(n):
    return f"{n:,}".replace(",", " ")


def duration(a):
    if not a["start"] or not a["end"]:
        return "—"
    sec = int((a["end"] - a["start"]).total_seconds())
    return f"{sec // 60}m {sec % 60:02d}s"


def active(a):
    sec = a.get("active")
    return "—" if sec is None or not a["start"] else f"{sec // 60}m {sec % 60:02d}s"


def add(acc, t):
    for k in FIELDS:
        acc[k] += t[k]


def money(n):
    return NA if n is None else fmt(int(round(n)))


def share(part, whole):
    return NA if part is None or whole is None else f"{round(part * 100 / (whole or 1))}%"


def hit(t):
    """Cache hit share, %: read / (read + write + uncached input); no cache read or write reported — None ("n/a")."""
    read, write = t["cache_read_input_tokens"], t["cache_creation_input_tokens"]
    return None if not read and not write else round(read * 100 / (read + write + t["input_tokens"]))


def hit_txt(t):
    h = hit(t)
    return NA if h is None else f"{h}%"


def stage(description: str) -> str:
    """Stage — the part of the agent description before ":" (`Wave1: …`, `Step 3a: …`), else the first two words."""
    head = description.split(":", 1)[0] if ":" in description else " ".join(description.split()[:2])
    return head.strip() or "—"


SOURCE = "`tools/usage/usage.py` from Claude Code transcripts"


MODEL_MARK = re.compile(r"·\s*([\w.-]+)\s*$")  # launch label «Role: task · model» (role-chain.md, «Launch label»)


def launches(agents: list[dict]) -> list[str]:
    """Why each agent was launched, from the assignments in time order (no model fills it): `stopped` — cut before a result
    (`interrupted`), not counted as a launch of its role or assignment; `new` — the first launch of the role on its plan
    rows, without a plan row — of the role (a run with plan rows) or of the assignment (a run without them: parallel
    agents of one role on different parts); `repeat` — the role on a plan row it already had; `fix` — a later launch
    without a plan row naming review findings (`R3`, «review») or a log line (`L12`); `again` — the role (the assignment)
    once more without a plan row (rework, an answer, a move the user asked for, a next review round)."""
    planned = any(row_refs(a.get("description", "")) for a in agents)
    seen_ids, roles, tasks, out = defaultdict(set), set(), set(), []
    for a in agents:
        role, desc = a["role"], a.get("description", "")
        if a.get("interrupted"):
            out.append("stopped")
            continue
        ids = set(row_refs(desc))
        task = (role, " ".join(MODEL_MARK.sub("", desc).lower().split()))
        if ids:
            kind = "repeat" if ids & seen_ids[role] else "new"
            seen_ids[role] |= ids
        elif role in roles and FIX_RE.search(desc):
            kind = "fix"
        elif role not in roles or not planned and task not in tasks:
            kind = "new"
        else:
            kind = "again"
        roles.add(role)
        tasks.add(task)
        out.append(kind)
    return out


def launch_summary(agents: list[dict], kinds: list[str]) -> dict:
    """{role: {kind: [agents, total tokens]}}."""
    out = defaultdict(lambda: {k: [0, 0] for k in LAUNCH_KINDS})
    for a, k in zip(agents, kinds):
        out[a["role"]][k][0] += 1
        out[a["role"]][k][1] += total(a["tokens"])
    return out


def model_mismatch(a: dict) -> str | None:
    """The model of the launch label vs the model the agent ran on: `sonnet` matches `claude-sonnet-5-5`; no mark,
    «session model» or no recorded model — None (nothing to compare)."""
    m = MODEL_MARK.search(a.get("description", ""))
    if not m or not a.get("models") or m.group(1).lower() in ("model", "session"):
        return None
    want = m.group(1).lower()
    ran = [x for x in a["models"] if want not in x.lower()]
    return f"label · {m.group(1)}, ran {', '.join(a['models'])}" if ran else None


def recon_pct(r: dict | None):
    """(exploration share of the tool output weight %, of tool calls %): no tool calls — (None, None); the weight not
    measured (a reader without it) — None."""
    if not r or not r.get("tools"):
        return None, None
    w = round(r["w"] * 100 / r["all"]) if r.get("w") is not None and r.get("all") else None
    return w, round(r["calls"] * 100 / r["tools"])


def recon_fields(a: dict) -> dict:
    """Journal fields of an agent's exploration: `recon_pct` (share of the tool output weight, or "n/a"),
    `recon_calls_pct`; no tool calls — none."""
    w, c = recon_pct(a.get("recon"))
    return {} if c is None else {"recon_pct": NA if w is None else w, "recon_calls_pct": c}


def exploration(agents: list[dict]) -> list[str]:
    """Section «Exploration»: per role — the share of searching and reading the project (`recon_call`) in the
    tool output weight (chars × calls after: what re-reading it costs) and in tool calls; one line per role."""
    by = defaultdict(lambda: {"calls": 0, "tools": 0, "w": 0, "all": 0})
    for a in agents:
        r = a.get("recon") or {}
        d = by[a["role"]]
        d["calls"] += r.get("calls", 0)
        d["tools"] += r.get("tools", 0)
        d["w"] = None if d["w"] is None or r.get("w") is None else d["w"] + r["w"]
        d["all"] += r.get("all", 0)
    rows = [(role, d, *recon_pct(d)) for role, d in by.items() if d["tools"]]
    if not rows:
        return []
    out = ["", "## Exploration", "", "Searching and reading the project (Grep, Glob, Read, a search or read shell command) — "
           "share of the tool output weight (chars × calls after, an estimate of tokens) and of tool calls.", "",
           "| Role | Exploration, tokens ≈ | Exploration, calls |", "|---|---|---|"]
    for role, d, w, c in sorted(rows, key=lambda x: -(x[2] or 0)):
        out.append(f"| {role} | {NA if w is None else f'{w}%'} | {c}% ({d['calls']}/{d['tools']}) |")
    return out


def render(key, agents, orchestrators, source=SOURCE):
    """`agents`, `orchestrators` — `read_transcript` dicts; another runtime's reader gives the same fields (`source`)."""
    agents = sorted(agents, key=lambda a: a["start"] or datetime.min)
    lines = [f"# Agents and tokens — {key}", ""]
    lines.append(f"Collected by {source}. \"Dur.\" — from the first to the last record, \"Active\" — the sum of gaps between records without pauses longer than 5 minutes (including waiting for a command longer than 5 minutes). Tokens: input / cache write / cache read / output; \"total\" — their sum. Input and cache are exact; output is a lower bound (the transcript records it at the start of the reply, thinking is not saved), visible output — in characters.")
    lines.append("")
    lines.append("## Agents")
    lines.append("")
    lines.append("| # | Role | Assignment | Plan task | Model | Start | Dur. | Active | Calls | Input | Cache write | Cache read | Cache hit | Output ≥ | Output, chars | Total | Rewrite | Cost |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    by_role = defaultdict(lambda: {"n": 0, "t": dict.fromkeys(FIELDS, 0), "cost": None, "rewrite": 0})
    grand = dict.fromkeys(FIELDS, 0)
    grand_cost, grand_rewrite = None, 0
    for i, a in enumerate(agents, 1):
        t = a["tokens"]
        plan_ids = ", ".join(row_refs(a["description"])) or "—"
        start = a["start"].astimezone().strftime("%m-%d %H:%M") if a["start"] else "—"
        lines.append(
            f"| {i} | {a['role']}{' (cut: max_tokens)' if a.get('stop') == 'max_tokens' else ''}{' (stopped)' if a.get('interrupted') else ''} | {a['description']} | {plan_ids} | {', '.join(a['models']) or '—'} | {start} | {duration(a)} | {active(a)} "
            f"| {a['calls']} | {fmt(t['input_tokens'])} | {fmt(t['cache_creation_input_tokens'])} "
            f"| {fmt(t['cache_read_input_tokens'])} | {hit_txt(t)} | {fmt(t['output_tokens'])} | {fmt(a['out_chars'])} | **{fmt(total(t))}** "
            f"| {fmt(a['rewrite'])} | {money(a['cost'])} |"
        )
        r = by_role[a["role"]]
        r["n"] += 1
        r["cost"] = plus(r["cost"], a["cost"])
        r["rewrite"] += a["rewrite"]
        add(r["t"], t)
        add(grand, t)
        grand_cost = plus(grand_cost, a["cost"])
        grand_rewrite += a["rewrite"]

    kinds = launches(agents)
    summ = launch_summary(agents, kinds)
    lines += ["", "## Launches", "",
              "Why each agent ran — from the assignments, not filled by a model: new — the first launch of the role on its "
              "plan rows (without plan rows — of the assignment); repeat — a plan row it already had; fix — review findings "
              "or a log line; again — once more without a plan row (rework, an answer, a move asked for); stopped — cut "
              "before a result, not in the agent count.", "",
              "| Role | New | Repeat | Fix | Again | Stopped | Tokens of repeat + fix + again + stopped |",
              "|---|---|---|---|---|---|---|"]
    for role, d in sorted(summ.items(), key=lambda x: -sum(v[0] for v in x[1].values())):
        redo = sum(d[k][1] for k in ("repeat", "fix", "again", "stopped"))
        alltok = sum(v[1] for v in d.values()) or 1
        lines.append(f"| {role} | {d['new'][0]} | {d['repeat'][0]} | {d['fix'][0]} | {d['again'][0]} | {d['stopped'][0]} | "
                     f"{fmt(redo)} ({redo * 100 // alltok}%) |")
    wrong = [(i, a, w) for i, a in enumerate(agents, 1) if (w := model_mismatch(a))]
    if wrong:
        lines += ["", f"**Model differs from the launch label** ({len(wrong)}): the orchestrator launched the role not on the "
                  "model it named (`approaches/process/role-chain.md`, «Launch label»; `models.py pick`/`next`)", ""]
        lines += [f"- #{i} {a['description']} — {w}" for i, a, w in wrong]
    stopped = [a for a, k in zip(agents, kinds) if k == "stopped"]
    for a in stopped:
        by_role[a["role"]]["n"] -= 1
    lines += ["", "## By role", ""] + (["Agents — with a result; stopped ones — only in the tokens.", ""] if stopped else []) + [
              "| Role | Agents | Output ≥ | Total | Share | Cache hit | Rewrite | Cost | Cost share |", "|---|---|---|---|---|---|---|---|---|"]
    gt = total(grand) or 1
    for role, r in sorted(by_role.items(), key=lambda x: -(x[1]["cost"] or 0)):
        lines.append(f"| {role} | {r['n']} | {fmt(r['t']['output_tokens'])} | {fmt(total(r['t']))} | {total(r['t']) * 100 // gt}% | {hit_txt(r['t'])} "
                     f"| {fmt(r['rewrite'])} | {money(r['cost'])} | {share(r['cost'], grand_cost)} |")
    lines.append(f"| **all agents** | {len(agents) - len(stopped)}{f' (+{len(stopped)} stopped)' if stopped else ''} | {fmt(grand['output_tokens'])} | **{fmt(total(grand))}** | 100% | {hit_txt(grand)} "
                 f"| {fmt(grand_rewrite)} | **{money(grand_cost)}** | {share(grand_cost, grand_cost)} |")

    lines += exploration(agents)

    by_stage = defaultdict(lambda: {"n": 0, "t": dict.fromkeys(FIELDS, 0), "calls": 0})
    for a in agents:
        st = by_stage[stage(a["description"])]
        st["n"] += 1
        st["calls"] += a["calls"]
        add(st["t"], a["tokens"])
    if len(by_stage) > 1:
        lines += ["", "## By stage", "", "Stage — the part of the agent description before \":\". For optimization: where it costs most and what one agent of the stage costs.", ""]
        lines += ["| Stage | Agents | Calls | Total | Per agent | Share |", "|---|---|---|---|---|---|"]
        for name, st in sorted(by_stage.items(), key=lambda x: -total(x[1]["t"])):
            tt = total(st["t"])
            lines.append(f"| {name} | {st['n']} | {st['calls']} | {fmt(tt)} | {fmt(tt // st['n'])} | {tt * 100 // gt}% |")

    reread = defaultdict(int)
    for a in agents + [o for _, o in orchestrators]:
        for k, v in a.get("reread", {}).items():
            reread[k] += v
    if reread:
        rt = sum(reread.values()) or 1
        lines += ["", "## Spend shares", "", "What is re-read: every piece of context (tool output, reply, task document) "
                  "is read by all following calls; weight — chars × calls after. An estimate from transcripts, not tokens.", ""]
        lines += ["| Kind | Share |", "|---|---|"]
        lines += [f"| {k} | {v * 100 // rt}% |" for k, v in sorted(reread.items(), key=lambda x: -x[1])]
        cut = [a for a in agents if a.get("stop") == "max_tokens"]
        if cut:
            lines += ["", f"Cut off by the limit (max_tokens): {len(cut)} — not a result (`approaches/process/role-chain.md`, «Accepting a role result»)."]

    if orchestrators:
        lines += ["", "## Orchestrator", "", "The whole main `/jdi` session, including work in it not on this task.", ""]
        lines.append("| Session | Model | Start | Dur. | Active | Calls | Output ≥ | Total | Context at end | Rewrite | Cost |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
        orch_total = dict.fromkeys(FIELDS, 0)
        orch_cost = None
        for sid, o in orchestrators:
            t = o["tokens"]
            add(orch_total, t)
            orch_cost = plus(orch_cost, o["cost"])
            start = o["start"].astimezone().strftime("%m-%d %H:%M") if o["start"] else "—"
            lines.append(f"| {sid[:8]} | {', '.join(o['models']) or '—'} | {start} | {duration(o)} | {active(o)} | {o['calls']} | {fmt(t['output_tokens'])} "
                         f"| {fmt(total(t))} | {fmt(o['context'])} | {fmt(o['rewrite'])} | {money(o['cost'])} |")
        add(orch_total, grand)
        all_cost = plus(orch_cost, grand_cost)
        lines += ["", f"**Task total (agents + orchestrator): {fmt(total(orch_total))}**, of it output — at least {fmt(orch_total['output_tokens'])}; "
                  f"cost — {money(all_cost)} input price units, orchestrator — {share(orch_cost, all_cost)}; cache hit — {hit_txt(orch_total)}."]
    return "\n".join(lines) + "\n"


def minutes(a):
    return round((a["end"] - a["start"]).total_seconds() / 60, 1) if a["start"] and a["end"] else NA


def first_pass(review: Path):
    """Passed the first time: review without a second round (`review.md`, section «Round 2»); no review — "n/a"."""
    if not review.is_file():
        return NA
    return find(review.read_text(encoding="utf-8", errors="replace"), "review.round2") < 0


def sum_cost(items):
    out = None
    for a in items:
        out = plus(out, a["cost"])
    return out


def code_by(project: Path, key: str) -> str | None:
    """Who wrote the task's code in the code A/B (`tools/context/ab.py`) — its one reader of `ab.json`."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "context"))
    try:
        from ab import code_arm_of  # noqa: PLC0415
    except Exception:  # noqa: BLE001 — the A/B module unreadable: not in it
        return None
    d = task_dir(project, key)
    return None if (d / "plan.md").is_file() else code_arm_of(d)  # moved to the full path — out of the code A/B


def journal_task(project: Path, args, agents, orchestrators, extra: dict | None = None):
    """Rows of the task and its agents — into the project metrics journal (tools/metrics/metrics.py); `extra` — fields
    of every row (`recovered`: the rows rebuilt later from the transcripts, `--recover`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "metrics"))
    import metrics  # noqa: E402
    path = metrics.project_journal(project)
    extra = extra or {}
    ids = {a.get("id") for a in agents} | {sid for sid, _ in orchestrators}

    def superseded(r: dict) -> bool:
        """An older row of the key this measure replaces: the task row, a row of an agent measured now, a row without an
        agent id (written before ids, from the same transcripts). Kept — rows of agents not in this measure (a removed
        stage copy's, recovered ones, transcripts the runtime has deleted): the task row adds them."""
        return r.get("key") == args.task and (r.get("kind") == "task" or r.get("kind") == "agent"
                                               and (not r.get("agent") or r.get("agent") in ids))
    if path.is_file() and any(superseded(r) for r in metrics.load(path)):
        metrics.rewrite_lines(path, lambda r: not superseded(r))
    kept = [r for r in metrics.load(path) if r.get("key") == args.task and r.get("kind") == "agent"]
    agents = sorted(agents, key=lambda a: a["start"] or datetime.min)
    kinds = launches(agents)
    for a, kind in zip(agents, kinds):
        metrics.append(path, {**extra, "kind": "agent", "agent": a.get("id"), "group": a["role"], "key": args.task, "role": a["role"], "launch": kind,
                              **({"context": m.group(1), "row": m.group(2)} if (m := AB_RE.search(a.get("prompt") or "")) else {}),
                              **({"rows": refs} if (refs := row_refs(a["description"])) else {}),
                              **({"mode": "delta"} if str(a["role"]).endswith("architect") and DELTA_RE.search(a["description"]) else {}),
                              "stage": stage(a["description"]),
                              "model": ", ".join(a["models"]) or NA, "tokens": total(a["tokens"]),
                              "cost": NA if a["cost"] is None else round(a["cost"]), "minutes": minutes(a),
                              "active_minutes": round(a.get("active", 0) / 60, 1),
                              "calls": a["calls"], **recon_fields(a),
                              "cache_pct": NA if (h := hit(a["tokens"])) is None else h, "outcome": en("metrics.cut")
                              if a.get("stop") == "max_tokens" or kind == "stopped" else en("metrics.result"),
                              **({"start_tokens": a["start_tokens"], "start_context": a["start_context"]}
                                 if a.get("start_tokens") is not None else {})})
    for sid, o in orchestrators:  # the coordinator's sessions — a row each: its model and cost belong to the task's spend
        metrics.append(path, {**extra, "kind": "agent", "agent": sid, "group": "orchestrator", "key": args.task, "role": "orchestrator",
                              "stage": "orchestrator", "model": ", ".join(o["models"]) or NA, "tokens": total(o["tokens"]),
                              "cost": NA if o["cost"] is None else round(o["cost"]), "minutes": minutes(o),
                              "active_minutes": round(o.get("active", 0) / 60, 1), "calls": o["calls"],
                              "cache_pct": NA if (h := hit(o["tokens"])) is None else h, "outcome": en("metrics.result")})
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
    from journal import check_rows  # noqa: PLC0415 — the project's and nested repositories' journals
    check_sec = metrics.check_seconds(check_rows(task_dir(project, args.task)))
    every = agents + [o for _, o in orchestrators]
    every_t = dict.fromkeys(FIELDS, 0)
    for a in every:
        add(every_t, a["tokens"])
    starts = [a["start"] for a in every if a["start"]]
    ends = [a["end"] for a in every if a["end"]]
    metrics.append(path, {**extra, "kind": "task", "group": f"{args.task_kind or NA} {args.size or NA}", "key": args.task, "task_kind": args.task_kind or NA, "size": args.size or NA,
                          "agents": len(agents) - kinds.count("stopped") + sum(r.get("role") != "orchestrator" for r in kept),
                          "tokens": sum(total(a["tokens"]) for a in every) + sum(r["tokens"] for r in kept if isinstance(r.get("tokens"), int)),
                          **({"kept_rows": len(kept)} if kept else {}),
                          "cache_pct": NA if (h := hit(every_t)) is None else h,
                          "cost": NA if (c := sum_cost(every)) is None else round(c) + sum(r["cost"] for r in kept if isinstance(r.get("cost"), int)),
                          "minutes": round((max(ends) - min(starts)).total_seconds() / 60, 1) if starts and ends else NA,
                          "active_minutes": round(active_sec([t for a in every for t in a.get("times", [])]) / 60, 1)
                          if starts else NA,
                          "check_minutes": round(check_sec / 60, 1),
                          "cut": sum(a.get("stop") == "max_tokens" for a in agents),
                          "launches": {k: kinds.count(k) for k in LAUNCH_KINDS},
                          "first_pass": first_pass(task_dir(project, args.task) / "review.md"),
                          **({"code_by": c} if (c := code_by(project, args.task)) else {})})
    print(f"metrics journal: {path}")
    print(f"cache hit: {hit_txt(every_t)} (agents + orchestrator)")


def main():
    p = argparse.ArgumentParser(description="Agents and tokens of a /jdi task")
    p.add_argument("--project", default=".", help="project root (default: current directory)")
    p.add_argument("--task", help="task key (the task folder {TASKS}/<key>)")
    p.add_argument("--write", action="store_true", help="write {TASKS}/<key>/usage.md")
    p.add_argument("--session", help="session ID (.jsonl name in <config folder>/projects/<project>/): all its agents, no task key")
    p.add_argument("--since", help="only agents started not earlier (ISO, e.g. 2026-10-20T13:00)")
    p.add_argument("--match", help="only agents whose description matches the regex")
    p.add_argument("--out", help="write the report to a file (for --session)")
    p.add_argument("--task-kind", help="task kind for the metrics journal (--write)")
    p.add_argument("--size", help="task size for the metrics journal (--write)")
    p.add_argument("--context", action="store_true", help="context of the session's last call (--session, else the running "
                   "session — CLAUDE_CODE_SESSION_ID, wherever it started, when its transcript is found — else the newest one of the project)")
    p.add_argument("--window", type=float, help="spend of all sessions on this machine in the last HOURS (one JSON line)")
    p.add_argument("--sessions-of", metavar="FOLDER", help="read the transcripts of this folder instead of the project's "
                   "(a removed parallel stage copy: its sessions stay under its path)")
    p.add_argument("--recover", action="store_true", help="with --task: only the metrics rows (no usage.md), each with "
                   "`recovered` — the date; refused when the journal has a task row of that key")
    p.add_argument("--total", action="store_true", help="with --task: one JSON line {\"tokens\": N} — the task's spend so far, nothing written")
    args = p.parse_args()

    if args.task:
        try:
            check_key(args.task)
        except ValueError as e:  # a key that would lead the write out of the task folders
            sys.exit(str(e))
    if args.recover and not args.task:
        sys.exit("--recover needs --task")
    if args.window:
        print(json.dumps(window_spend(args.window), ensure_ascii=False))
        return
    project = Path(args.project).expanduser()
    mains = sessions(Path(args.sessions_of).expanduser() if args.sessions_of else project)
    running = os.environ.get("CLAUDE_CODE_SESSION_ID") if args.context and not args.session else None
    if running and (any(j.stem == running for j in mains)  # the running session — also when it started in another folder
                    or any(next(base.glob(f"*/{glob.escape(running)}.jsonl"), None) for base in PROJECTS)):  # no transcript — as before
        args.session = running
    if args.session and not any(j.stem.startswith(args.session) for j in mains) :
        mains += sorted(j for base in PROJECTS for j in base.glob(f"*/{glob.escape(args.session)}*.jsonl"))  # a coordinator started in another folder
    if not mains and not args.sessions_of:  # an orchestrator started in another folder: sessions whose agents work in this project
        mains = foreign_sessions(project, args.task)
    if not mains:
        sys.exit(f"no transcripts for {Path(args.sessions_of or project).expanduser().resolve()} ({', '.join(str(b / encode(Path(args.sessions_of or project).expanduser().resolve())) for b in PROJECTS) or '~/.claude/projects: none'}, its subfolders and parents, "
                 f"sessions elsewhere with agents in it)")

    if args.context:
        mine = sorted((j for j in mains if j.stem.startswith(args.session or "")), key=lambda p: p.stat().st_mtime)
        if not mine:
            sys.exit("no sessions found")
        o = read_transcript(mine[-1])
        print(json.dumps({"tokens": o["context"], "window": None, "session": mine[-1].stem, "calls": o["calls"],
                          "compacted": o["compacted"]}))
        return

    agents = collect(mains)
    main_of = {j.stem: j for j in mains}

    if args.session:
        mine = [a for a in agents if a["session"].startswith(args.session)]
        if args.since:
            since = ts(args.since).astimezone() if "+" in args.since or args.since.endswith("Z") else datetime.fromisoformat(args.since).astimezone()
            mine = [a for a in mine if a["start"] and a["start"] >= since]
        if args.match:
            mine = [a for a in mine if re.search(args.match, a["description"])]
        if args.task:
            mine = [a for a in mine if args.task in a["keys"]]
        if not mine:
            sys.exit(f"no agents of session {args.session} found")
        sid = mine[0]["session"]
        main_jsonl = main_of.get(sid)
        orchestrators = [(sid, read_transcript(main_jsonl))] if main_jsonl and not (args.since or args.match or args.task) else []
        out = render(args.task or f"session {sid[:8]}", mine, orchestrators)
        if args.out:
            Path(args.out).write_text(out, encoding="utf-8")
            print(f"written: {args.out}")
        else:
            print(out)
        return

    if not args.task:
        tasks = defaultdict(lambda: [0, 0])
        for a in agents:
            for k in a["keys"]:
                tasks[k][0] += 1
                tasks[k][1] += total(a["tokens"])
        if not tasks:
            print("no tasks with JDI agents found")
        for k, (n, t) in sorted(tasks.items()):
            print(f"{k}\tagents: {n}\ttokens: {fmt(t)}")
        return

    mine = [a for a in agents if args.task in a["keys"]]
    if not mine:  # the project's own folders have none: the task's orchestrator ran from another folder
        extra = [j for j in foreign_sessions(project, args.task) if j not in main_of]
        main_of.update({j.stem: j for j in extra})
        root = str(project.resolve())
        mine = [a for a in collect(extra) if args.task in a["keys"] and root in a["prompt"]]
    if not mine:
        sys.exit(f"no agents of task {args.task} found")
    orchestrators = []
    for sid in sorted({a["session"] for a in mine}):
        if sid in main_of:
            orchestrators.append((sid, read_transcript(main_of[sid])))
    if args.total:
        print(json.dumps({"tokens": sum(total(a["tokens"]) for a in mine + [o for _, o in orchestrators])}))
        return
    out = render(args.task, mine, orchestrators)

    if args.recover:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "metrics"))
        import metrics  # noqa: PLC0415
        if any(r.get("key") == args.task and r.get("kind") in ("agent", "task") for r in metrics.project_rows(project)):
            sys.exit(f"{args.task}: the metrics journal already has its rows — nothing recovered")
        ends = [a["end"] for a in mine + [o for _, o in orchestrators] if a.get("end")]
        when = max(ends).astimezone(timezone.utc).isoformat(timespec="seconds") if ends else None
        journal_task(project, args, mine, orchestrators,
                     {**({"time": when} if when else {}), "recovered": datetime.now().date().isoformat()})
        return
    if args.write:
        dst = task_dir(project, args.task, make=True) / "usage.md"
        dst.write_text(out, encoding="utf-8")
        print(f"written: {dst}")
        journal_task(project, args, mine, orchestrators)
    else:
        print(out)


if __name__ == "__main__":
    main()
