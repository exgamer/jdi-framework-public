#!/usr/bin/env python3
"""Context and spend from opencode sessions — slots `runtime.context` and `runtime.usage` of the opencode module
(core/modules.md, «Slots»; called by `tools/usage/session.py`). Only reads: sessions — `opencode db path` (SQLite,
read-only: list and parent of sessions), contents — `opencode export <session>` (JSON: `info`, `messages[].info.tokens`).

  spend.py context <project root> [--session ID] [--export FILE]
      — one JSON line `{"tokens", "window", "session", "calls", "compacted", "truncated", "empty"}`: context of the last call of
        the newest main session of the project (not a subagent); window — `limit.context` of the session model in
        `<project>/.opencode/opencode.json`, else null; truncated — the model server cut the prompt (the reported input
        is after the cut, so it cannot be trusted): input ≥ window − output, or the last TRUNC_CALLS inputs equal within
        TRUNC_SPREAD and about half the window (Ollama keeps ~num_ctx/2 of an overflowing prompt) — then tokens = window;
        empty — the last call ended with reasoning only (no text, no tool call; not on the length limit)
  spend.py request <project root>
      — slot `runtime.request`: the fixed part of an opencode request in the project (estimate, tokens): base prompt,
        built-in tool schemas, MCP servers enabled in `.opencode/opencode.json` and not turned off for all agents by its
        top-level `tools` (`schema_chars` of slot `mcp.servers`; agent files do not count: the default agent with `-m`
        skips them), skill lists (`skill_dirs`: `.opencode`, `.agents`, `.claude` — project and home, nested; built-in
        `customize-opencode`; a skill `permission.skill` denies — not listed) and `~/.claude/CLAUDE.md` (unless `OPENCODE_DISABLE_*`); `load` — role
        text loaded once per `/jdi` besides the rules: the command body `.opencode/commands/jdi.md` and, while the `skill`
        tool offers a `jdi` skill, its SKILL.md (a second copy: the model reads the file and calls the skill);
        `server_models: native`, `address: env`; `shrink` — the variables that cut skill lists and the prompt, when not set
  spend.py usage <project root> [--task KEY] [--write | --total] [--task-kind K] [--size S] [--export FILE ...]
      — the same report and metrics journal rows as `tools/usage/usage.py` (render, journal_task): agents — subagent
        sessions (parent — a main session of the project) whose brief has the key; orchestrators — their main sessions;
        role — session agent, description — session title without « (@… subagent)»; cost — in input price units for
        Claude models, others (local, server) — "n/a"; cache hit — from `tokens.cache` read/write, none reported (a local
        server) — "n/a"; without --task — task list
--export — session export files instead of opencode (proofs; a session with `info.parentID` — a subagent).
Project sessions — `directory` inside the project root (a session started in a subfolder counts).
Exit code: 0; 1 — opencode or its DB not found, no sessions.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "usage"))
import usage as U  # noqa: E402 — report format and journal rows of the core
sys.path.insert(0, str(DF / "tools" / "modules"))
from workdir import check_key, task_dir  # noqa: E402 — the task folder path

SOURCE = "`modules/opencode/spend.py` from opencode sessions (`opencode export`)"
SUBAGENT = re.compile(r"\s*\(@[\w.-]+ subagent\)\s*$")
TRUNC_CALLS, TRUNC_SPREAD = 3, 0.02
# opencode 1.19.5 request, characters (measured): base system prompt, built-in tool schemas (bash, edit, glob, grep, read,
# skill, task, todowrite, webfetch, write)
BASE_CHARS, TOOLS_CHARS = 8700, 22800
CHARS_PER_TOKEN = 3.5
SKILL_TAGS = 95  # characters of one skill entry in the system prompt besides name, description and location (measured)
# built-in skills opencode 1.19.5 lists unless `permission.skill` denies them: name → entry characters (measured)
BUILTIN_SKILLS = {"customize-opencode": 540}
SHRINK_ENV = ("OPENCODE_DISABLE_CLAUDE_CODE", "OPENCODE_DISABLE_EXTERNAL_SKILLS")  # opencode reads them only from the shell


def binary() -> str:
    return os.environ.get("OPENCODE_BIN") or shutil.which("opencode") or str(Path.home() / ".opencode" / "bin" / "opencode")


def inside(path: str, root: Path) -> bool:
    try:
        p = Path(path).resolve()
    except (OSError, ValueError):
        return False
    return p == root or root in p.parents


def db_sessions(root: Path, key: str | None = None):
    """[(id, parent_id, time_updated)] of the project from the opencode DB (read-only); `key` — only subagents whose
    messages mention it (not exporting every subagent of the project)."""
    r = subprocess.run([binary(), "db", "path"], capture_output=True, text=True)
    path = r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else ""
    if not path or not Path(path).is_file():
        sys.exit(f"opencode DB not found (`{binary()} db path`)")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = con.execute("select id, parent_id, directory, time_updated from session").fetchall()
        hits = {r[0] for r in con.execute("select distinct session_id from part where instr(data, ?) > 0", (key,))} \
            if key else None
    finally:
        con.close()
    mains = {sid for sid, parent, d, _ in rows if not parent and inside(d, root)}
    return [(sid, parent, t) for sid, parent, d, t in rows
            if sid in mains or (parent in mains and (hits is None or sid in hits))]


def export(sid: str) -> dict:
    r = subprocess.run([binary(), "export", sid], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"opencode export {sid}: {(r.stderr.strip() or 'failed').splitlines()[-1]}")
    return json.loads(r.stdout[r.stdout.index("{"):])


def iso(ms) -> str | None:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat() if isinstance(ms, (int, float)) else None


def read_session(data: dict) -> dict:
    """An exported session → the fields of `usage.read_transcript` (the report and journal take them as is)."""
    tokens, cost, times, prompt, out_chars = dict.fromkeys(U.FIELDS, 0), None, [], "", 0
    calls, models, stop, context, compacted, last_model, inputs, empty = 0, set(), None, 0, False, None, [], False
    recon = {"calls": 0, "tools": 0, "w": None, "all": 0}  # exploration: calls only, the export has no weight
    for m in data.get("messages", []):
        info, parts = m.get("info") or {}, m.get("parts") or []
        t = info.get("time") or {}
        times += [x for x in (iso(t.get("created")), iso(t.get("completed"))) if x]
        if info.get("summary") is True or any(p.get("type") == "compaction" for p in parts):
            compacted = True
        if info.get("role") == "user":
            if not prompt:
                prompt = " ".join(p.get("text", "") for p in parts if p.get("type") == "text")
            continue
        tk = info.get("tokens") or {}
        cache = tk.get("cache") or {}
        u = {"input_tokens": tk.get("input") or 0, "cache_creation_input_tokens": cache.get("write") or 0,
             "cache_read_input_tokens": cache.get("read") or 0, "output_tokens": (tk.get("output") or 0) + (tk.get("reasoning") or 0)}
        if not any(u.values()):
            continue
        calls += 1
        model = info.get("modelID") or ""
        last_model = (info.get("providerID"), model)
        models.add(model) if model else None
        for k in U.FIELDS:
            tokens[k] += u[k]
        cost = U.plus(cost, U.call_cost(u, model or "unknown"))
        context = u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"]
        inputs.append(context)
        if info.get("finish") == "length":
            stop = "max_tokens"
        elif info.get("finish"):
            stop = None
        for p in parts:
            if p.get("type") == "text":
                out_chars += len(p.get("text", ""))
            elif p.get("type") == "tool":
                out_chars += len(json.dumps((p.get("state") or {}).get("input"), ensure_ascii=False))
                recon["tools"] += 1
                recon["calls"] += U.recon_call(p.get("tool"), (p.get("state") or {}).get("input"))
        # an empty turn: the call ended (not on the length limit) with reasoning only — no text, no tool call
        empty = info.get("finish") != "length" and not info.get("summary") and not any(
            p.get("type") in ("tool", "compaction") or (p.get("type") == "text" and p.get("text", "").strip()) for p in parts)
    stamps = sorted(times)
    return {"recon": recon, "reread": {}, "stop": stop, "compacted": compacted, "cost": cost, "rewrite": 0, "context": context,
            "tokens": tokens, "calls": calls, "out_chars": out_chars, "models": sorted(models), "last_model": last_model,
            "active": U.active_sec(stamps), "start": U.ts(stamps[0]) if stamps else None,
            "end": U.ts(stamps[-1]) if stamps else None, "prompt": prompt, "inputs": inputs, "empty": empty}


def truncated(inputs: list[int], win, out) -> bool:
    """The server cut the prompt: the last input reaches the window minus output, or the last TRUNC_CALLS inputs are the
    same (within TRUNC_SPREAD) and about half the window — a growing conversation does not stay constant."""
    if not win or not inputs:
        return False
    if inputs[-1] >= win - (out or 0):
        return True
    last = inputs[-TRUNC_CALLS:]
    return len(last) == TRUNC_CALLS and max(last) - min(last) <= TRUNC_SPREAD * max(last) \
        and 0.4 * win <= max(last) <= 0.6 * win


def limit(project: Path, last_model, what="context"):
    """`limit.<what>` of the session model from the project opencode config; unknown — None."""
    try:
        cfg = json.loads((project / ".opencode" / "opencode.json").read_text(encoding="utf-8"))
        pid, mid = last_model
        return cfg["provider"][pid]["models"][mid]["limit"][what]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def window(project: Path, last_model):
    return limit(project, last_model)


def skill_dirs(project: Path) -> list[Path]:
    """Skill folders opencode lists in every request (1.19.5): own; `.agents` — unless OPENCODE_DISABLE_EXTERNAL_SKILLS;
    `.claude` — also unless OPENCODE_DISABLE_CLAUDE_CODE(_SKILLS)."""
    home, env = Path.home(), os.environ.get
    dirs = [project / ".opencode" / "skills", project / ".opencode" / "skill", home / ".config" / "opencode" / "skills",
            home / ".config" / "opencode" / "skill"]
    if not env("OPENCODE_DISABLE_EXTERNAL_SKILLS"):
        dirs += [project / ".agents" / "skills", home / ".agents" / "skills"]
        if not (env("OPENCODE_DISABLE_CLAUDE_CODE") or env("OPENCODE_DISABLE_CLAUDE_CODE_SKILLS")):
            dirs += [project / ".claude" / "skills", home / ".claude" / "skills"]
    return dirs


def denied(cfg: dict, name: str) -> bool:
    """`permission.skill` denies the skill: the last matching pattern wins (`*` — any characters), as opencode 1.19.5 —
    a denied skill is neither listed nor loaded by the `skill` tool."""
    rules = (cfg.get("permission") or {}).get("skill") if isinstance(cfg.get("permission"), dict) else None
    rules = {"*": rules} if isinstance(rules, str) else rules if isinstance(rules, dict) else {}
    act = None
    for pat, a in rules.items():
        if re.fullmatch(".*".join(map(re.escape, pat.split("*"))), name):
            act = a
    return act == "deny"


def skills(project: Path, cfg: dict) -> dict:
    """{name: SKILL.md} the `skill` tool offers (nested folders too; a repeated name — once, as opencode)."""
    seen = {}
    for d in skill_dirs(project):
        for f in sorted(d.rglob("SKILL.md")) if d.is_dir() else []:
            head = f.read_text(encoding="utf-8", errors="ignore")[:4000]
            name = re.search(r"^name:\s*(.*)$", head, re.M)
            name = name.group(1).strip() if name else f.parent.name
            if not denied(cfg, name):
                seen.setdefault(name, f)
    return seen


def skill_chars(project: Path, cfg: dict | None = None) -> int:
    """The skill list in the system prompt: name, description, location and SKILL_TAGS per offered skill; built-ins
    (BUILTIN_SKILLS) unless denied."""
    total = sum(n for name, n in BUILTIN_SKILLS.items() if not denied(cfg or {}, name))
    for name, f in skills(project, cfg or {}).items():
        desc = re.search(r"^description:\s*(.*)$", f.read_text(encoding="utf-8", errors="ignore")[:4000], re.M)
        total += len(name) + (len(desc.group(1)) if desc else 0) + len(str(f)) + SKILL_TAGS
    return total


def load_chars(project: Path, cfg: dict) -> int:
    """Role text one `/jdi` loads besides the rules: the command body and a `jdi` skill the `skill` tool still offers."""
    cmd = project / ".opencode" / "commands" / "jdi.md"
    n = len(cmd.read_text(encoding="utf-8", errors="ignore")) if cmd.is_file() else 0
    dup = skills(project, cfg).get("jdi")
    return n + (len(dup.read_text(encoding="utf-8", errors="ignore")) + SKILL_TAGS if dup else 0)


def mcp_on(cfg: dict) -> list[str]:
    """Enabled MCP servers whose tools the config does not turn off for every agent (top-level `tools`:
    `"<server>_*": false`) — the default agent with `-m` sees the rest whatever agent files say."""
    mcp = cfg.get("mcp") if isinstance(cfg.get("mcp"), dict) else {}
    tools = cfg.get("tools") if isinstance(cfg.get("tools"), dict) else {}
    return [n for n, s in mcp.items() if isinstance(s, dict) and s.get("enabled", True) and tools.get(f"{n}_*") is not False]


def request(project: Path) -> dict:
    """Slot `runtime.request`: the fixed part of an opencode request in the project, tokens (estimate)."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from runtime import mcp_chars  # noqa: E402
    try:
        cfg = json.loads((project / ".opencode" / "opencode.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    cfg = cfg if isinstance(cfg, dict) else {}
    env = os.environ.get
    prompt = Path.home() / ".claude" / "CLAUDE.md"
    other = len(prompt.read_text(encoding="utf-8", errors="ignore")) \
        if prompt.is_file() and not (env("OPENCODE_DISABLE_CLAUDE_CODE") or env("OPENCODE_DISABLE_CLAUDE_CODE_PROMPT")) else 0
    other += sum(len(p.read_text(encoding="utf-8", errors="ignore")) for p in (project / "AGENTS.md", project / "CLAUDE.md")
                 if p.is_file())
    tok = lambda n: round(n / CHARS_PER_TOKEN)  # noqa: E731
    out = {"base": tok(BASE_CHARS), "tools": tok(TOOLS_CHARS), "mcp": tok(sum(mcp_chars(mcp_on(cfg)).values())),
           "skills": tok(skill_chars(project, cfg)), "other": tok(other), "load": tok(load_chars(project, cfg)), "server_models": "native", "address": "env"}
    unset = [v for v in SHRINK_ENV if not env(v)]
    if unset and (out["skills"] or other):
        out["shrink"] = (f"start opencode with {' '.join(v + '=1' for v in unset)} — skill lists and ~/.claude/CLAUDE.md "
                         f"leave every request (modules/opencode/SETUP.md, «Small window»)")
    return out


def load(project: Path, files, key=None):
    """[(session id, parent id, export)]: from --export files or from opencode."""
    if files:
        out = []
        for f in files:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
            info = d.get("info") or {}
            out.append((info.get("id", Path(f).stem), info.get("parentID"), d))
        return out
    return [(sid, parent, None) for sid, parent, _ in sorted(db_sessions(project.resolve(), key), key=lambda x: x[2])]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("context", "usage", "request"))
    ap.add_argument("project")
    ap.add_argument("--session")
    ap.add_argument("--export", action="append", default=[])
    ap.add_argument("--task")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--total", action="store_true")
    ap.add_argument("--task-kind")
    ap.add_argument("--size")
    a = ap.parse_args()
    if a.task:
        try:
            check_key(a.task)
        except ValueError as e:  # a key that would lead the write out of the task folders
            ap.error(str(e))
    project = Path(a.project).expanduser().resolve()
    if a.what == "request":
        print(json.dumps(request(project)))
        return 0
    sessions = load(project, a.export, a.task if a.what == "usage" else None)

    if a.what == "context":
        mains = [s for s in sessions if not s[1] and s[0].startswith(a.session or "")]
        if not mains:
            sys.exit("no opencode sessions of the project")
        sid, _, data = mains[-1]
        o = read_session(data or export(sid))
        win = window(project, o["last_model"])
        cut = truncated(o["inputs"], win, limit(project, o["last_model"], "output"))
        print(json.dumps({"tokens": win if cut else o["context"], "window": win, "session": sid,
                          "calls": o["calls"], "compacted": o["compacted"], "truncated": cut, "empty": o["empty"]}))
        return 0

    agents, keys_of = [], {}
    for sid, parent, data in sessions:
        if not parent:
            continue
        data = data or export(sid)
        o = read_session(data)
        info = data.get("info") or {}
        title = SUBAGENT.sub("", info.get("title", ""))
        o.update(role=info.get("agent") or "?", description=title, session=parent,
                 keys=U.task_keys(o["prompt"]) | U.task_keys(title))
        agents.append(o)
    if not a.task:
        tasks = {}
        for o in agents:
            for k in o["keys"]:
                n, t = tasks.get(k, (0, 0))
                tasks[k] = (n + 1, t + U.total(o["tokens"]))
        print("\n".join(f"{k}\tagents: {n}\ttokens: {U.fmt(t)}" for k, (n, t) in sorted(tasks.items()))
              or "no tasks with JDI agents found")
        return 0
    mine = [o for o in agents if a.task in o["keys"]]
    if not mine:
        sys.exit(f"no agents of task {a.task} found")
    by_id = {sid: data for sid, _, data in sessions}
    orchestrators = [(sid, read_session(by_id.get(sid) or export(sid))) for sid in sorted({o["session"] for o in mine})]
    if a.total:  # the task's spend so far — session.py context --task (overspend line)
        print(json.dumps({"tokens": sum(U.total(o["tokens"]) for o in mine + [x for _, x in orchestrators])}))
        return 0
    out = U.render(a.task, mine, orchestrators, SOURCE)
    if not a.write:
        print(out)
        return 0
    dst = task_dir(project, a.task, make=True) / "usage.md"
    dst.write_text(out, encoding="utf-8")
    print(f"written: {dst}")
    U.journal_task(project, a, mine, orchestrators)
    return 0


if __name__ == "__main__":
    sys.exit(main())
