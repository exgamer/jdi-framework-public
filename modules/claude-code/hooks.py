#!/usr/bin/env python3
"""Claude Code hooks for stops before an action and the restart reminder (core/modules.md, «Stops file»).

  hooks.py pretool             — for PreToolUse: stdin — hook JSON; a stop matched — ask/deny decision with a reason, else silent
                                 (autonomy permissions «full», `guard.py autonomy` — «allow»: Claude Code's own prompt skipped);
                                 a `Read` of the main session repeating an earlier read of the same file and range after the
                                 last compaction, the file unchanged since — deny «already in your context» (`JDI_NO_REREAD_STOP=1`);
                                 a role launch (Agent/Task) by the orchestrator of a running framework command (resume
                                 mark) over the restart threshold (session.py: min(250K, 70% of the window)) or after
                                 compaction — deny: restart first (role-chain.md, «Session restart»); any other action of
                                 the main session compacted while a framework command ran (none started since; no mark
                                 needed) — deny, except Read, editing the task records and one call of the framework's
                                 restart scripts (session.py compact_stop); a role launch (Agent/Task) also —
                                 `machine.before_heavy(kind="agent", wait=False)`: the disk under `machine.disk_stop_gb` —
                                 deny with the line; load or memory over the threshold — a pass, the line «machine busy: …
                                 do not start more agents in parallel» as additionalContext (nothing printed when all is well)
  hooks.py posttool            — for PostToolUse (Bash): secrets masked (`tools/guard/leaks.py` `redact`); long output →
                                 summary plus the full log (`tools/guard/squeeze.py`;
                                 card gate there) as `updatedToolOutput`, other fields unchanged; else silent; a stream
                                 at Claude Code's output limit (`BASH_MAX_OUTPUT_LENGTH`, 30000) is already cut — the
                                 summary and the log say «cut by the runtime», counts are of the head only
  hooks.py compact             — for SessionStart (compact): reminder to restart the session after context compaction
  hooks.py subagentstop        — for SubagentStop (jdi-*): an empty or near-empty last answer, or one without the closing
                                 «Not checked:» line — the agent does not finish (`tools/guard/result.py`, once); gated roles (developer, `program` chain step performers —
                                 selfcheck.py gated_roles) — check gate: the role does not finish while the selfcheck.py run on
                                 its files is red or older than its last edits, or the developer edited outside its plan.md row
  hooks.py stop                — for Stop (the main session ended its turn): a fresh restart mark of the project
                                 (`.jdi/state/restart-ready.json`, under 10 min: `resume.py ready`, `parallel.py restart-request`)
                                 and the session runs under `run.py` (env JDI_RUN_SIGNAL) — the signal with the line to type,
                                 the marks removed (also the stage's agent stop): `run.py` types `/clear` and the line; else silent
  hooks.py statusline          — for statusLine: the red one-line chat warning in the project's language (installed unless
                                 `.jdi/settings.json` `"warn_line": false`, only when no status line of one's own is set)
  hooks.py request <project>   — slot runtime.request: the fixed part of a Claude Code request in the project (estimate)
  hooks.py test <JSON file>    — run a hook input from a file and print the decision (for proofs and debugging)
  hooks.py install <project>   — hooks in <project>/.claude/settings.local.json; first install — also the permissions hint
  hooks.py uninstall <project> — remove them
  hooks.py check <project>     — read-only: the installed hooks, permissions.deny and the warn line are in place and current,
                                 and the project's installed copy answers test inputs (commit, push → ask; cat .env → ask
                                 or deny; edit of a copied .jdi/framework → deny; ls → silent; a long test log → summary,
                                 logs into a temp folder; after compaction → reminder; warn line prints); exit 0 / 1 — a
                                 FAIL line / 2 — no framework copy in the project

Stop parsing is shared, core `tools/guard/guard.py`; here — translating the Claude Code hook input into stop subjects.
Stops — core/guard.json and the guard slot of all project modules and their chains (tools/modules/manifest.py: the
.jdi/modules.json list, no list — by detect). An own check, not from data: an edit inside <project>/.jdi/framework when it
is a copy, not a symlink (maintain/rules-editing.md, «Where the framework is edited») — deny. A stop's `agent` field is
matched against the subagent name (`agent_type` of the hook input; an empty string in the main session); a write by a command (`>`, `>>`) is also checked
against `Edit` stops by the target path outside quotes and heredoc bodies (also tee, touch, mkdir, mv, the cp and ln target;
not inside sh -c); an argument that is a symlink — the path it points to is appended to the command for the rules.
install also adds `permissions.deny` (READ_DENY): reading secret files with the built-in Read tool only.
The hook does not get in the way on its own error: input, manifest or regex not parsed — silent (code 0).
The task key in the assignment — the task folder `{TASKS}/<key>` (the old layout too, `workdir.TASK_REF`) or `Task: <key>`
(Russian `Задача:` too, `tools/lang/terms.py`); a key that fails `workdir.check_key` (`..`) — no key.
"""

from __future__ import annotations
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "lang"))
from terms import rx  # noqa: E402
sys.path.insert(0, str(DF / "tools" / "modules"))
from workdir import TASK_REF, check_key  # noqa: E402 — the task folder path, both layouts

# no <project>/.jdi/framework (framework removed) — the hook stays silent instead of failing on every call
SCRIPT = '"$CLAUDE_PROJECT_DIR/.jdi/framework/modules/claude-code/hooks.py"'
PRETOOL_CMD = f'f={SCRIPT}; [ ! -f "$f" ] || python3 "$f" pretool'
COMPACT_CMD = f'f={SCRIPT}; [ ! -f "$f" ] || python3 "$f" compact'
STOP_CMD = f'f={SCRIPT}; [ ! -f "$f" ] || python3 "$f" subagentstop'
# every Bash result: logs over the threshold → summary, content never (`tools/guard/squeeze.py`, card gate)
POSTTOOL_CMD = f'f={SCRIPT}; [ ! -f "$f" ] || python3 "$f" posttool'
SELF_RESTART_CMD = f'f={SCRIPT}; [ ! -f "$f" ] || python3 "$f" stop'  # end of turn: restart under run.py
STATUS_CMD = f'f={SCRIPT}; [ ! -f "$f" ] || python3 "$f" statusline'  # the red chat warning line (`.jdi/settings.json` warn_line)
LINE = {"ru": "⚠ без личных данных, паролей и корпоративных сведений в чате",
        "kk": "⚠ чатта жеке деректер, құпиясөздер мен корпоративтік мәліметтер жоқ",
        "en": "⚠ no personal data, passwords or corporate information in the chat"}
# the previous install ran it only with a model config — replaced on install, removed on uninstall
OLD_POSTTOOL = f'f={SCRIPT}; [ ! -f "$f" ] || [ ! -f "$CLAUDE_PROJECT_DIR/.jdi/models.json" ] || python3 "$f" posttool'
# hooks of the previous install (/dev* commands, df-* agents): install.sh <project> moves the project to JDI — removed
OLD_SCRIPT = '"$HOME/.claude/dev-framework/modules/claude-code/hooks.py"'
OLD_CMDS = tuple(f'f={OLD_SCRIPT}; [ ! -f "$f" ] || python3 "$f" {c}' for c in ("pretool", "compact", "subagentstop"))
GATE_MATCHER = "jdi-.*"  # SubagentStop matcher — agent type: every role (empty answer), the gate — selfcheck gated_roles
OLD_GATE_MATCHERS = ("jdi-code",)  # matchers of a previous install — replaced
TASK_RE = re.compile(rf"{TASK_REF}|{rx('prompt.task')}\s*([A-Za-z0-9._-]+)")
EDIT_TOOLS = re.compile(r"^(Edit|Write|MultiEdit|NotebookEdit|mcp__idea__(create_new_file|rename_refactoring|reformat_file|apply_quick_fix))$")
BASH_TOOLS = ("Bash", "mcp__idea__execute_terminal_command")  # field command
SQL_TOOLS = ("mcp__idea__execute_sql_query",)  # field queryText
PATCH_TOOLS = ("mcp__idea__apply_patch",)  # field input or patch: paths from the patch lines
PRETOOL_MATCHER = "Bash|Edit|Write|MultiEdit|NotebookEdit|mcp__.*|Agent|Task|Read|WebFetch|WebSearch|Skill"
OLD_PRETOOL_MATCHERS = ("Bash|Edit|Write|MultiEdit|NotebookEdit|mcp__idea__.*",  # previous installs — widened
                        "Bash|Edit|Write|MultiEdit|NotebookEdit|mcp__idea__.*|Agent|Task",
                        "Bash|Edit|Write|MultiEdit|NotebookEdit|mcp__idea__.*|Agent|Task|Read")
OLD_READ_DENY = ("Read(.env.*)", "Read(!.env.example)", "Read(!.env.dist)", "Read(!.env.sample)")  # previous installs
AGENT_TOOLS = ("Agent", "Task")  # launching a role: the orchestrator restart check
TAIL = 4 << 20  # bytes from the transcript end searched for the last reply
PATH_KEYS = ("file_path", "notebook_path", "filePath", "pathInProject", "path", "files")  # files — a list
TEXT_KEYS = ("new_string", "content", "newText", "text")  # the text an edit tool writes; MultiEdit — edits[].new_string
# secret files for the Read tool only (core/principles.md, «Secrets stay out of context»); a deny rule has no exceptions
# («Read(!x)» does not lift «Read(.env.*)»), so the variants are named and the templates (.env.example, .env.dist,
# .env.sample) stay readable
READ_DENY = ["Read(.env)", "Read(.env.local)", "Read(.env.*.local)", "Read(.env.prod*)", "Read(.env.stag*)",
             "Read(.env.dev*)", "Read(.env.test*)", "Read(.env.live)", "Read(.env.secret*)", "Read(*.env)",
             "Read(*.pem)", "Read(*.key)", "Read(*.p12)", "Read(*.pfx)", "Read(id_rsa*)", "Read(id_ed25519*)",
             "Read(.netrc)", "Read(.pgpass)", "Read(.git-credentials)", "Read(auth.json)", "Read(credentials*.json)",
             "Read(**/.git/config)"]  # a remote URL may carry a token (stop remote-url-print)

# shared stop parsing — core (tools/guard/guard.py): the runtime only translates the hook input into stop subjects


def claude_home() -> Path:
    """The Claude Code config folder of this session: `$CLAUDE_CONFIG_DIR` (a second account) or `~/.claude`."""
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(env).expanduser() if env else Path.home() / ".claude"


def claude_json() -> Path:
    """The user config file: `$CLAUDE_CONFIG_DIR/.claude.json` with a config folder, else `~/.claude.json`."""
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(env).expanduser() / ".claude.json" if env else Path.home() / ".claude.json"


sys.path.insert(0, str(DF / "tools" / "guard"))
from guard import (autonomy, bash_subjects, cwd_subject, decide_items, edit_subjects, fail_open, patch_paths,  # noqa: E402
                   patch_texts, record, text_subjects)


def edit_paths(tool, tool_input):
    """Raw edit paths: the tool's path field or the patch lines."""
    if tool in PATCH_TOOLS:
        text = tool_input.get("input") or tool_input.get("patch") or ""
        return patch_paths(text)
    raw = []
    for v in (tool_input.get(k) for k in PATH_KEYS):
        raw += [v] if isinstance(v, str) and v else [x for x in v if isinstance(x, str) and x] if isinstance(v, list) else []
    return raw


def edit_texts(tool, tool_input, paths) -> dict:
    """{path: the text the edit writes} — for a stop `check` (`guard.text_subjects`): the patch's «+» lines, else
    TEXT_KEYS and `edits[].new_string` given to each of the tool's paths."""
    if tool in PATCH_TOOLS:
        return patch_texts(tool_input.get("input") or tool_input.get("patch") or "")
    parts = [v for v in (tool_input.get(k) for k in TEXT_KEYS) if isinstance(v, str) and v]
    edits = tool_input.get("edits")
    parts += [e["new_string"] for e in edits if isinstance(e, dict) and isinstance(e.get("new_string"), str)] \
        if isinstance(edits, list) else []
    return {p: "\n".join(parts) for p in paths} if parts else {}


def subjects(tool, tool_input, project):
    """[(stop kind, rule field, string)] for the tool; empty — the tool is not checked by stops."""
    if tool in BASH_TOOLS:
        cmd = tool_input.get("command")
        return bash_subjects(cmd, project) if isinstance(cmd, str) else []
    if tool in SQL_TOOLS:
        return [("Sql", "query", tool_input.get("queryText"))]
    if tool in PATCH_TOOLS or (isinstance(tool, str) and EDIT_TOOLS.match(tool)):
        paths = edit_paths(tool, tool_input)
        return edit_subjects(paths, project) + text_subjects(edit_texts(tool, tool_input, paths), project)
    return []


def last_context(transcript: Path):
    """Context of the session's last reply (input + cache write + cache read), from the transcript end; none — None."""
    with transcript.open("rb") as f:
        f.seek(max(0, transcript.stat().st_size - TAIL))
        lines = f.read().split(b"\n")
    for raw in reversed(lines):
        if b'"usage"' not in raw:
            continue
        try:
            d = json.loads(raw)
        except ValueError:
            continue
        u = (d.get("message") or {}).get("usage") if d.get("type") == "assistant" and not d.get("isSidechain") else None
        if isinstance(u, dict):
            return sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return None


def transcript_start(transcript: Path) -> float | None:
    """The session's start: the first timestamp of its transcript (a /clear starts a new transcript)."""
    from datetime import datetime  # noqa: PLC0415
    try:
        with transcript.open("rb") as f:
            for _, raw in zip(range(50), f):
                ts = json.loads(raw).get("timestamp") if b'"timestamp"' in raw else None
                if ts:
                    return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except (OSError, ValueError, AttributeError):
        return None
    return None


def records(transcript: Path) -> list[dict]:
    """The transcript records on the active branch (walking `parentUuid` back from the last record: a `/rewind` leaves
    abandoned branches in the file), oldest first; a record without uuids — kept."""
    rows = []
    for raw in transcript.read_bytes().split(b"\n"):
        if raw.strip():
            try:
                rows.append(json.loads(raw))
            except ValueError:
                continue
    by = {r.get("uuid"): r for r in rows if r.get("uuid")}
    last = next((r for r in reversed(rows) if r.get("uuid")), None)
    if not last:
        return rows
    chain, cur, seen = set(), last, set()
    while cur and cur.get("uuid") not in seen:
        seen.add(cur.get("uuid"))
        chain.add(cur.get("uuid"))
        cur = by.get(cur.get("parentUuid"))
    return [r for r in rows if not r.get("uuid") or r.get("uuid") in chain or r.get("subtype") == "compact_boundary"]


def is_compact(r: dict) -> bool:
    return r.get("type") == "system" and r.get("subtype") == "compact_boundary"


def compacted(transcript: Path) -> bool:
    """A real compaction record — not a mention of the word in a tool output."""
    for raw in transcript.read_bytes().split(b"\n"):
        if b"compact_boundary" in raw:
            try:
                if is_compact(json.loads(raw)):
                    return True
            except ValueError:
                continue
    return False


def runs_command(transcript: Path, commands: set[str]) -> bool:
    """This session started one of the framework commands (a `/<command>` slash command or the Skill tool)."""
    for raw in transcript.read_bytes().split(b"\n"):
        if b"command-name>/" not in raw and b'"Skill"' not in raw:
            continue
        text = raw.decode("utf-8", "ignore")
        if any(f"command-name>/{c}<" in text or f'"skill": "{c}"' in text or f'"skill":"{c}"' in text for c in commands):
            return True
    return False


def reread_stop(data):
    """Runtime part of the core repeated-read stop (`tools/guard/reread.py`): a `Read` of the main session — the earlier
    successful reads on the active branch of this transcript after its last compaction; the decision — the core.
    Subagents — not checked (their context is not this transcript)."""
    if data.get("tool_name") != "Read" or data.get("agent_type"):
        return None
    ti = data.get("tool_input") or {}
    transcript = Path(str(data.get("transcript_path") or ""))
    if not isinstance(ti.get("file_path"), str) or not transcript.is_file():
        return None
    from datetime import datetime
    uses, earlier = {}, []
    for d in records(transcript):
        if is_compact(d):
            uses.clear()
            earlier.clear()  # compacted: what was read before is no longer in the context
            continue
        content = (d.get("message") or {}).get("content")
        for c in content if isinstance(content, list) else []:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use" and c.get("name") == "Read":
                i = c.get("input") or {}
                uses[c.get("id")] = (i.get("file_path"), i.get("offset"), i.get("limit"), i.get("pages"), d.get("timestamp"))
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in uses and not c.get("is_error"):
                f, o, n, pg, ts = uses.pop(c["tool_use_id"])
                try:
                    earlier.append((f, o, n, pg, datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()))
                except ValueError:
                    continue
    sys.path.insert(0, str(DF / "tools" / "guard"))
    from reread import decide
    why = decide(ti["file_path"], ti.get("offset"), ti.get("limit"), earlier, ti.get("pages"))
    return ("deny", why, {"id": "reread"}) if why else None


def command_events(raw_all: bytes, commands):
    """Ordered events of the transcript: ("compact", None) or ("start", command). A start is a slash command typed by the user
    (a user record, not meta or a compaction summary, whose text starts with the command tags and names `/<c>`) or a Skill tool call of the main session with a successful
    result — not a file or tool output quoting those words, not a Skill call the hook denied."""
    skills, events = {}, []
    for raw in raw_all.split(b"\n"):
        if b"compact_boundary" not in raw and b"command-name>/" not in raw and b'"Skill"' not in raw and b"tool_result" not in raw:
            continue
        try:
            r = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(r, dict) or r.get("isSidechain") or r.get("isMeta") or r.get("isCompactSummary"):
            continue
        if is_compact(r):
            events.append(("compact", None))
            continue
        content = (r.get("message") or {}).get("content")
        if r.get("type") == "user":
            texts = [content] if isinstance(content, str) else [c.get("text") for c in content if isinstance(c, dict)
                                                                and c.get("type") == "text"] if isinstance(content, list) else []
            for c in commands:
                if any(isinstance(x, str) and x.lstrip().startswith(("<command-message>", "<command-name>"))
                       and f"<command-name>/{c}</command-name>" in x for x in texts):
                    events.append(("start", c))
            for c in content if isinstance(content, list) else []:
                if isinstance(c, dict) and c.get("type") == "tool_result" and c.get("tool_use_id") in skills \
                        and not c.get("is_error"):
                    events.append(("start", skills.pop(c["tool_use_id"])))
        elif r.get("type") == "assistant":
            for c in content if isinstance(content, list) else []:
                if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Skill" \
                        and (c.get("input") or {}).get("skill") in commands:
                    skills[c.get("id")] = c["input"]["skill"]
    return events


def retold_commands(transcript: Path, commands) -> list[str]:
    """Framework commands this session started before its last compaction, none started after it (then the rules were
    read again in full); no compaction — []. Raw transcript order: a compaction record sits on no `parentUuid` chain."""
    raw_all = transcript.read_bytes()
    if b"compact_boundary" not in raw_all:
        return []
    started, retold = [], []
    for kind, c in command_events(raw_all, set(commands)):
        if kind == "compact":
            retold = list(started)
        else:
            started = [x for x in started if x != c] + [c]
            retold = []  # a command started after the compaction: its rules are loaded in full
    return retold


def restart_stop(data, project: Path):
    """Runtime part of the core restart stops (`tools/usage/session.py`) for the main session: a role launch (Agent/Task)
    — `restart_stop` by its context from the transcript and compaction; any action after a compaction that caught a
    framework command — `compact_stop` (Read — allowed; Edit/MultiEdit/Write — by path, Bash — by command). Decision and text —
    the core; (decision, reason, journal fields: `id` and numbers) or None."""
    if data.get("agent_type"):
        return None
    transcript = Path(str(data.get("transcript_path") or ""))
    if not transcript.is_file():
        return None
    sys.path.insert(0, str(DF / "tools" / "usage"))
    from session import compact_stop, framework_commands, restart_stop as core_stop
    tool, ti = data.get("tool_name"), data.get("tool_input") or {}
    if tool in AGENT_TOOLS:
        info = {}
        why = core_stop(project, lambda: last_context(transcript), lambda: compacted(transcript),
                        lambda cmds: runs_command(transcript, set(cmds)), started=lambda: transcript_start(transcript),
                        info=info)
        if why:
            return ("deny", why, info)
    kind, target = ("read", None) if tool == "Read" else ("edit", ti.get("file_path")) if tool in ("Edit", "MultiEdit", "Write") \
        else ("command", ti.get("command")) if tool in BASH_TOOLS else ("other", tool)
    if kind == "read":
        return None
    why = compact_stop(retold_commands(transcript, framework_commands()), kind, target)
    return ("deny", why, {"id": "compact-retold", "kind": kind}) if why else None


CHECK_SESSION = "jdi-check"  # the session id of `check`'s test calls: their stops are not recorded


def decide(data, log=False):
    """(decision, reason) or None; `log` — a real call: a fired stop goes to `.jdi/stops.jsonl` (`guard.record`);
    a `check` call (`CHECK_SESSION`) — not recorded."""
    tool, tool_input = data.get("tool_name"), data.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    agent = data.get("agent_type") if isinstance(data.get("agent_type"), str) else None
    log = log and data.get("session_id") != CHECK_SESSION
    stop = restart_stop(data, project) or reread_stop(data)
    if stop:  # the runtime's own stop: recorded too — a broken phase is analysed by its rows
        fields = dict(stop[2])
        if log:
            record(project, agent, tool, stop[:2], ids=[fields.pop("id", "own")], extra=fields)
        return stop[:2]
    here = cwd_subject(data.get("cwd")) if tool == "Bash" else []  # `git add` paths — from the session's shell folder
    items = [x for x in subjects(tool, tool_input, project) + here + [("Tool", "name", tool)] if isinstance(x[2], str)]
    result = decide_items(project, agent, items) if items else None
    if log:
        record(project, agent, tool, result)
    if result is None and autonomy(project)["permissions"] == "full":  # no stop asks: skip Claude Code's own prompt too
        return ("allow", "JDI autonomy: permissions full (.jdi/settings.json)")
    return result



def output(result, note=None):
    """The hook answer: the decision, and `note` (a line for the model: machine busy) as `additionalContext`."""
    if not result and not note:
        return
    out = {"hookEventName": "PreToolUse"}
    if result:
        out.update(permissionDecision=result[0], permissionDecisionReason=result[1])
    if note:
        out["additionalContext"] = note
    print(json.dumps({"hookSpecificOutput": out}, ensure_ascii=False))


def agent_room(data, project: Path):
    """The machine check before a role launch (Agent/Task): `machine.before_heavy(kind="agent", wait=False)` — no trim,
    no caches, no waiting. (decision or None, note or None): the disk under the threshold — `deny` with the line;
    load or memory over the threshold — a pass with the line «do not start more agents in parallel»."""
    if data.get("tool_name") not in AGENT_TOOLS:
        return None, None
    sys.path.insert(0, str(DF / "tools" / "machine"))
    import machine  # noqa: PLC0415 — only a role launch pays for it
    deny, note = machine.agent_room(project)
    return (("deny", deny) if deny else None), note


def cmd_pretool(_):
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    try:
        data = json.loads(sys.stdin.read(), strict=False)
    except ValueError as e:
        fail_open(project, f"hook input not parsed: {e}")
        return
    if isinstance(data, dict):
        try:
            result = decide(data, log=True)
            note = None
            if not result or result[0] == "allow":  # a stop already denied or asked — no second reason
                root = Path(project or data.get("cwd") or os.getcwd())
                try:
                    room, note = agent_room(data, root)
                except Exception as e:  # noqa: BLE001 — a failed machine check must not stop the launch
                    fail_open(root, f"machine check: {type(e).__name__}: {e}")
                    room = None
                if room:
                    if data.get("session_id") != CHECK_SESSION:
                        record(root, data.get("agent_type") if isinstance(data.get("agent_type"), str) else None,
                               data.get("tool_name"), room, ids=["machine-disk"])
                    result = room
            output(result, note)
        except Exception as e:  # noqa: BLE001 — a hook failure must not stop the work
            fail_open(project or data.get("cwd"), f"{type(e).__name__}: {e}")


def posttool(data):
    """PostToolUse output for a Bash result, or None: secrets in each stream (stdout, stderr) masked (`leaks.py`
    `redact`), each long stream → summary; the Bash result shape
    kept (`stdout`, `stderr`, `interrupted`, `isImage` — Claude Code ignores a value off the tool's output schema)."""
    resp = data.get("tool_response")
    if data.get("tool_name") != "Bash" or not isinstance(resp, dict) or not isinstance(data.get("tool_input"), dict):
        return None
    sys.path.insert(0, str(DF / "tools" / "guard"))
    from squeeze import squeeze  # noqa: E402
    from leaks import redact  # noqa: E402
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    agent = data.get("agent_type") if isinstance(data.get("agent_type"), str) else None
    command = str(data["tool_input"].get("command") or "")
    new = dict(resp)
    try:  # Claude Code cuts each stream at this many characters before PostToolUse, with no mark in the text
        limit = int(os.environ.get("BASH_MAX_OUTPUT_LENGTH") or 30000)
    except ValueError:
        limit = 30000
    for k in ("stdout", "stderr"):
        text = resp.get(k)
        size = len(text) if isinstance(text, str) else 0  # the runtime's cut — by the text as it came
        if isinstance(text, str):  # a secret in the output (a token in a remote URL, a key in a log) — masked
            text, n = redact(text)  # before it reaches the context (core/principles.md, «Secrets stay out of context»)
            if n:
                new[k] = text
        short = squeeze(project, agent, command, text, cut_at=len(text) if size >= limit else None) \
            if isinstance(text, str) else None
        if short is not None:
            new[k] = short
    if new == resp:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "updatedToolOutput": new}}


def cmd_posttool(_):
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    try:
        data = json.loads(sys.stdin.read(), strict=False)
        out = posttool(data) if isinstance(data, dict) else None
    except Exception as e:  # noqa: BLE001 — a hook failure must not stop the work: the output stays as it is
        fail_open(project, f"posttool: {type(e).__name__}: {e}")
        return
    if out:
        print(json.dumps(out, ensure_ascii=False))


def cmd_test(args):
    data = json.loads(Path(args.file).read_text(encoding="utf-8"))
    os.environ.pop("CLAUDE_PROJECT_DIR", None)  # project — cwd from the input, not the session running the check
    result = decide(data)
    print(f"{result[0]}\t{result[1]}" if result else "allow")


def cmd_compact(_):
    sys.path.insert(0, str(DF / "tools" / "usage"))
    from session import framework_commands
    cmds = ", ".join(f"/{c}" for c in framework_commands())
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": (
        f"JDI: the context of this session has just been compacted. If a framework command is running in it ({cmds}) — "
        "you now have the framework rules only as a retelling: compact mode "
        "(`.jdi/pack-orchestrator.md` exists) — first re-read `.jdi/pack-orchestrator.md` in full, then the restart steps; do not start "
        "new agents, wait for the running ones, record their results and offer a restart by `.jdi/framework/approaches/process/role-chain.md` "
        "in the project, «Session restart» (re-read the whole section); until the restart the hook allows only reading, the task "
        "records («Now», answers, role results) and the restart scripts. No framework command — do nothing and do not mention this.")}},
        ensure_ascii=False))


def edited_files(transcript: Path) -> tuple[str | None, list[str], str | None]:
    """Task key, edited files and check chain from the agent transcript."""
    key, files, module = None, [], None
    for line in transcript.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        content = (d.get("message") or {}).get("content")
        if d.get("type") == "user" and key is None:
            text = content if isinstance(content, str) else " ".join(
                c.get("text", "") for c in content or [] if isinstance(c, dict))
            m = TASK_RE.search(text[:3000])
            key = (m.group(1) or m.group(2)) if m else ""
            try:
                check_key(key)
            except ValueError:  # `..` or `.`: the key must not lead the gate's writes out of the task folders
                key = ""
            selected = re.search(r"(?m)^Check module:[ \t]+([a-zA-Z0-9_-]+)[ \t]*$", text)
            module = selected.group(1) if selected else None
        if d.get("type") == "assistant" and isinstance(content, list):
            for c in content:
                if isinstance(c, dict) and c.get("type") == "tool_use" and EDIT_TOOLS.match(c.get("name", "")):
                    path = (c.get("input") or {}).get("file_path") or (c.get("input") or {}).get("notebook_path")
                    if isinstance(path, str):
                        files.append(path)
    return key or None, sorted(set(files)), module


def last_answer(data, transcript: Path) -> str | None:
    """The agent's last answer text: `last_assistant_message` of the hook input, else the last assistant text in the
    transcript; unknown — None (no transcript, nothing to judge)."""
    if isinstance(data.get("last_assistant_message"), str):
        return data["last_assistant_message"]
    if not transcript.is_file():
        return None
    last = None
    for line in transcript.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        content = (d.get("message") or {}).get("content")
        if d.get("type") == "assistant":
            text = content if isinstance(content, str) else "".join(
                c.get("text", "") for c in content or [] if isinstance(c, dict) and c.get("type") == "text")
            if text.strip() or last is None:
                last = text
    return last


def gate_root(project: Path, files: list[str]) -> Path:
    """The root the gate reads: the project, or — when the project folder is not a git repository and the edited files
    are in one nested repository (a service folder of a multi-repo project) — that repository's root, as the role ran
    selfcheck there."""
    if (project / ".git").exists() or not files:
        return project
    roots = set()
    for f in files:
        d = Path(f) if Path(f).is_absolute() else project / f
        d = d if d.is_dir() else d.parent
        while d != project and project in d.parents and not d.exists():
            d = d.parent
        r = subprocess.run(["git", "-C", str(d), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        roots.add(Path(r.stdout.strip()).resolve() if r.returncode == 0 else project)
    one = roots.pop() if len(roots) == 1 else project
    return one if project in one.parents else project


def stop_decision(data):
    """Reason not to let the agent finish, or None."""
    agent = str(data.get("agent_type") or "")
    if data.get("stop_hook_active") or not agent.startswith("jdi-"):
        return None  # already continued by the hook — not held twice: the orchestrator catches it when accepting the result
    transcript = Path(str(data.get("agent_transcript_path") or ""))
    sys.path.insert(0, str(DF / "tools" / "guard"))
    from result import answer_problem, cut_problem  # noqa: E402
    answer = last_answer(data, transcript)
    why = answer_problem(answer)
    if why:
        return (f"Empty result: {why}. Finish the role and give the summary by its template "
                f"(approaches/process/subagent.md, «Summary to the orchestrator»); cannot — say why in the result.")
    why = cut_problem(answer)
    cut = (f"Result incomplete: {why}. Finish the summary by its template, the last line — «Not checked: <what and "
           f"the risk>» (approaches/process/subagent.md, «Summary to the orchestrator»).") if why else None
    try:
        gate_why = gate_reason(data, agent, transcript)
    except Exception as e:  # noqa: BLE001 — a gate failure does not drop the «Result incomplete» check
        fail_open(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd"), f"subagentstop gate: {type(e).__name__}: {e}")
        gate_why = None
    return " ".join(x for x in (gate_why, cut) if x) or None


def gate_reason(data, agent, transcript):
    """The check gate reason of a gated role (developer, `program` step performers), or None."""
    if not transcript.is_file():
        return None
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    sys.path.insert(0, str(DF / "tools" / "selfcheck"))
    from selfcheck import MODULE_LIST, ModuleListError, gate, gated_roles  # noqa: E402
    try:
        if agent not in gated_roles(project.resolve()):
            return None
    except ModuleListError:  # which roles are gated is unknown: `gate` refuses with the reason, not a silent pass
        pass
    key, files, module = edited_files(transcript)
    if not key or not files:
        return None
    project = gate_root(project.resolve(), files)
    ok, why = gate(project, key, files, agent, module=module)
    if ok:
        return None
    if why.startswith(MODULE_LIST):
        return f"Check gate not passed: {why}; cannot fix it in your role — say so in the result (approaches/process/self-check.md)."
    module_flag = f" --module {module}" if module else ""
    return (f"Check gate not passed: {why}. Run your role's self-check `python3 {DF}/tools/selfcheck/selfcheck.py {project} "
            f"--task {key} --base <base>{module_flag}` (developer — `--files <your files>`, PHP — also `--container`, monorepo — `--sub`; "
            f"a direction performer — `--full`), fix the new failures and hand in again; "
            f"cannot fix — say so in the result (approaches/process/self-check.md).")


def cmd_subagentstop(_):
    try:
        data = json.loads(sys.stdin.read(), strict=False)
        reason = stop_decision(data) if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001 — a hook failure must not stop the work
        return
    if reason:
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))


def self_restart(data, project: Path) -> str | None:
    sys.path.insert(0, str(DF / "tools" / "resume"))
    from resume import signal_restart
    return signal_restart(project, data.get("stop_hook_active"))


def cmd_stop(_):
    try:
        data = json.loads(sys.stdin.read(), strict=False)
        project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
        nxt = self_restart(data, project) if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001 — a hook failure must not stop the work
        return
    if nxt:
        print(json.dumps({"systemMessage": f"JDI: restarting the session in a clean context — /clear, then «{nxt}»"},
                         ensure_ascii=False))


# what install adds: event, matcher, command (`check` expects exactly these)
INSTALLED = (("PreToolUse", PRETOOL_MATCHER, PRETOOL_CMD), ("SessionStart", "compact", COMPACT_CMD),
             ("SubagentStop", GATE_MATCHER, STOP_CMD), ("PostToolUse", "Bash", POSTTOOL_CMD), ("Stop", "", SELF_RESTART_CMD))


def settings_path(project):
    return Path(project).resolve() / ".claude" / "settings.local.json"


def cmd_install(args):
    path = settings_path(args.project)
    try:
        settings = json.loads(path.read_text()) if path.exists() else {}
    except ValueError:
        settings = None
    hooks = settings.setdefault("hooks", {}) if isinstance(settings, dict) else None
    if not isinstance(hooks, dict):
        sys.exit(f"{path}: cannot parse (need an object with hooks) — stops not added, fix the file")
    added = ["previous hooks removed"] if strip(hooks, OLD_CMDS + (OLD_POSTTOOL,)) else []
    for event, matcher, cmd in INSTALLED:
        groups = hooks.setdefault(event, [])
        if not isinstance(groups, list) or not all(isinstance(g, dict) and isinstance(g.get("hooks", []), list) for g in groups):
            sys.exit(f"{path}: hooks.{event} is not a list of groups — stops not added, fix the file")
        mine = [g for g in groups if any(isinstance(h, dict) and h.get("command") == cmd for h in g.get("hooks", []))]
        if mine:
            for g in mine:
                if g.get("matcher") in OLD_GATE_MATCHERS and event == "SubagentStop":
                    g["matcher"] = matcher
                    added.append("SubagentStop matcher")
                if g.get("matcher") in OLD_PRETOOL_MATCHERS and event == "PreToolUse":
                    g["matcher"] = matcher
                    added.append("PreToolUse matcher")
            continue
        groups.append({"matcher": matcher, "hooks": [{"type": "command", "command": cmd}]})
        added.append(event)
    permissions = settings.setdefault("permissions", {})
    deny = permissions.setdefault("deny", []) if isinstance(permissions, dict) else None
    if not isinstance(deny, list):
        sys.exit(f"{path}: permissions.deny is not a list — secret read deny not added, fix the file")
    missing = [r for r in READ_DENY if r not in deny]
    old = [r for r in deny if r in OLD_READ_DENY]
    if missing or old:
        deny[:] = [r for r in deny if r not in OLD_READ_DENY] + missing
        added.append("permissions.deny")
    note = status_line(settings, Path(args.project).resolve(), added)
    if note:
        print(note)
    if not added:
        print(f"ok      stops before action, check gate and post-compaction reminder — {path}")
        return
    first = not path.exists() or "PreToolUse" in added
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
    if first:
        print(permissions_hint(Path(args.project).resolve()))
    print(f"hook    stops before action (commit, push, DB, dependencies, hosting, secrets), secret read deny "
          f"(permissions.deny), developer check gate (SubagentStop), post-compaction reminder, self-restart under run.py (Stop) and long Bash output "
          f"squeezed — logs of tests, linters and builds into a summary, content untouched (PostToolUse) — {path}")


# commands every project runs: git reading and the framework's own tools; stack and direction commands — from the project's
# module chains (`permission_commands`)
CORE_ALLOW = ["git status*", "git diff*", "git log*", "git show*",
              "python3 *.jdi/framework/tools/lint/lint.py *", "python3 *.jdi/framework/tools/usage/*.py *",
              "python3 *.jdi/framework/tools/resume/resume.py *", "python3 *.jdi/framework/tools/journal/journal.py *",
              "python3 *.jdi/framework/tools/map/map.py *"]
ALLOW_SLOTS = ("verify.commands", "verify.test", "lint")  # checks roles run on their own: build, tests, analyzers


def allow_pattern(command: str) -> str:
    """A check command → a permission prefix: up to the first flag, placeholder or path argument; `{DF}` — the copy in the
    project. `go test ./...` → `go test *`, `vendor/bin/phpunit` → `vendor/bin/phpunit*`."""
    words = command.split("#")[0].replace("{DF}", "*.jdi/framework").split()
    keep = []
    for w in words:
        if keep and (w.startswith(("-", ".", "<", "'", '"')) or "<" in w):
            break
        keep.append(w)
    return " ".join(keep) + (" *" if len(keep) < len(words) else "*")


def permission_commands(project: Path) -> list[str]:
    """Core commands plus the check commands of all project modules and their chains (`ALLOW_SLOTS`); modules not
    parsed — core only."""
    out = list(CORE_ALLOW)
    try:
        sys.path.insert(0, str(DF / "tools" / "modules"))
        from manifest import chain, manifests, project_modules
        allm = manifests()
        names, _ = project_modules(project, allm)
        seen = []
        for n in names:
            seen += [c for c in (chain(n, allm) if n in allm else []) if c not in seen]
        for n in seen:
            for slot in ALLOW_SLOTS:
                out += [allow_pattern(c) for c in allm[n].get("slots", {}).get(slot, []) if isinstance(c, str)]
    except Exception:  # noqa: BLE001 — a hint, not a gate
        pass
    out = list(dict.fromkeys(out))
    return [c for c in out if not any(o != c and o.endswith("*") and c.startswith(o[:-1]) for o in out)]  # covered — dropped


def permissions_hint(project: Path) -> str:
    rows, line = [], ""
    for item in (f'"Bash({c})"' for c in permission_commands(project)):
        if line and len(line) + len(item) + 2 > 110:
            rows.append(line + ",")
            line = ""
        line = f"{line}, {item}" if line else item
    body = "\n".join(f"      {r}" for r in rows + [line])
    return f"""
Permissions for <project>/.claude/settings.json (optional, by hand) — agents do not wait for approval to read and run
tests: while an agent waits, its cache (5 minutes) goes cold, and the next step writes the whole context again.
/fewer-permission-prompts picks the list for the project; example from the project's modules:
  "permissions": {{
    "allow": [
{body}
    ]
  }}
"""
# Claude Code request estimate (slot runtime.request), tokens: system prompt and built-in tool schemas — measured order of
# magnitude, not exact; matters only for a small server model behind a gateway
BASE_TOKENS, TOOLS_TOKENS = 4000, 14000
CHARS_PER_TOKEN = 3.5


def skill_chars(*dirs: Path) -> int:
    """Characters of skill descriptions the runtime lists in every request (frontmatter `description`)."""
    n = 0
    for d in dirs:
        for f in sorted(d.glob("*/SKILL.md")) if d.is_dir() else []:
            m = re.search(r"^description:\s*(.*)$", f.read_text(encoding="utf-8", errors="ignore")[:4000], re.M)
            n += len(m.group(1)) + len(f.parent.name) + 10 if m else 0
    return n


def mcp_servers(project: Path) -> dict[str, dict]:
    """MCP servers of the project with their config: `.mcp.json` and `~/.claude.json` (user scope and this project's entry)."""
    out = {}
    for path, keys in ((project / ".mcp.json", [["mcpServers"]]),
                       (claude_json(), [["mcpServers"], ["projects", str(project), "mcpServers"]])):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for ks in keys:
            node = data
            for k in ks:
                node = node.get(k) if isinstance(node, dict) else None
            for n, cfg in (node.items() if isinstance(node, dict) else []):
                out.setdefault(n, cfg if isinstance(cfg, dict) else {})
    return out


# MCP tool search (code.claude.com/docs/en/mcp, «Scale with MCP tool search», «Configure tool search»): by default tool
# schemas are deferred — only tool names and server instructions load at session start
TOOL_NAME_CHARS = 20  # mean MCP tool name without the `mcp__<server>__` prefix (idea: 18.9)
CONTEXT_TOKENS = 200000  # window for `ENABLE_TOOL_SEARCH=auto` without `[1m]` in the model name (not documented — assumed)


def cc_settings(project: Path) -> list[dict]:
    """Claude Code settings, lowest precedence first: user, project, project local."""
    out = []
    for f in (claude_home() / "settings.json", project / ".claude" / "settings.json", project / ".claude" / "settings.local.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out += [d] if isinstance(d, dict) else []
    return out


def model_generation(model: str) -> float | None:
    """Claude generation from a model name or id (`claude-opus-4-5`, `claude-3-7-sonnet`, `us.anthropic.claude-sonnet-4…`);
    an alias (`opus`, `sonnet`, `haiku`, `default`…) — the current one; not a Claude name — None."""
    m = model.lower().split("[")[0]
    if re.fullmatch(r"(opus|sonnet|haiku|fable|default|best|opusplan)", m):
        return 99.0
    g = re.search(r"claude-(?:(?:opus|sonnet|haiku|fable)-(\d+)(?:[-.](\d)(?!\d))?|(\d+)(?:[-.](\d)(?!\d))?-(?:opus|sonnet|haiku))", m)
    if not g:
        return None
    major, minor = (g.group(1), g.group(2)) if g.group(1) else (g.group(3), g.group(4))
    return int(major) + int(minor or 0) / 10


def tool_search(project: Path, upfront_tokens: int) -> str | None:
    """None — MCP tool schemas deferred; otherwise why they load upfront. Documented conditions only; what cannot be
    told from the environment and settings (HIPAA configuration, Foundry hosted on Azure, a gateway rejecting the beta
    fields) — the default."""
    sets = cc_settings(project)
    env = dict(os.environ)
    for d in sets:
        env.update({k: str(v) for k, v in (d.get("env") or {}).items()} if isinstance(d.get("env"), dict) else {})
    if env.get("CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS", "").strip().lower() not in ("", "0", "false"):
        return "CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS"
    if any("ToolSearch" in ((d.get("permissions") or {}).get("deny") or []) for d in sets if isinstance(d.get("permissions"), dict)):
        return "ToolSearch denied"
    mode = env.get("ENABLE_TOOL_SEARCH", "").strip().lower()
    if mode == "false":
        return "ENABLE_TOOL_SEARCH=false"
    model = env.get("ANTHROPIC_MODEL") or next((d["model"] for d in reversed(sets) if isinstance(d.get("model"), str)), "")
    gen = model_generation(model) if model else 99.0
    if gen is None:
        return f"model {model}: tool search not documented"
    if gen < (4.5 if env.get("CLAUDE_CODE_USE_VERTEX") else 4):
        return f"model {model}: earlier than tool search"
    if mode.startswith("auto"):
        pct = int(mode[5:]) if re.fullmatch(r"auto:\d{1,3}", mode) and int(mode[5:]) <= 100 else 10
        window = 1000000 if "[1m]" in model.lower() else CONTEXT_TOKENS
        if upfront_tokens < window * pct / 100:
            return f"ENABLE_TOOL_SEARCH={mode}: under {pct}% of the window"
    return None


def mcp_request(project: Path) -> dict:
    """The MCP part of `runtime.request`: `mcp` — tokens as loaded (deferred: tool names and server instructions; a server
    with `alwaysLoad: true` — its schemas), `mcp_load`, `mcp_upfront` — full schemas (a server model through a gateway:
    tool search is documented for Claude models only)."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from runtime import mcp_data  # noqa: PLC0415 — `mcp.servers` data of all modules
    servers = mcp_servers(project)
    data = mcp_data(list(servers))
    upfront = round(sum(d["schema_chars"] for d in data.values()) / CHARS_PER_TOKEN)
    why = tool_search(project, upfront)
    if why:
        return {"mcp": upfront, "mcp_load": f"upfront ({why})"}
    chars = sum(d["schema_chars"] if servers[n].get("alwaysLoad") is True else
                d["tools"] * (len(f"mcp__{n}__") + TOOL_NAME_CHARS + 1) + d["instructions_chars"] for n, d in data.items())
    return {"mcp": round(chars / CHARS_PER_TOKEN), "mcp_load": "deferred", "mcp_upfront": upfront}


def cmd_request(args):
    project = Path(args.project).resolve()
    other = sum(len(p.read_text(encoding="utf-8", errors="ignore")) for p in
                (project / "CLAUDE.md", claude_home() / "CLAUDE.md") if p.is_file())
    bridge = project / "CLAUDE.md"  # `@AGENTS.md` in it loads the project doc into every session (slot `agents.bridge`)
    if bridge.is_file() and "@AGENTS.md" in bridge.read_text(encoding="utf-8", errors="ignore") and (project / "AGENTS.md").is_file():
        other += len((project / "AGENTS.md").read_text(encoding="utf-8", errors="ignore"))
    mcp = mcp_request(project)
    out = {"base": BASE_TOKENS, "tools": TOOLS_TOKENS, "mcp": mcp.pop("mcp"),
           "skills": round(skill_chars(project / ".claude" / "skills", claude_home() / "skills") / CHARS_PER_TOKEN),
           "other": round(other / CHARS_PER_TOKEN),
           "server_models": "native" if os.environ.get("ANTHROPIC_BASE_URL") else "gateway", **mcp}
    if out["mcp_load"].startswith("upfront (") and any(w in out["mcp_load"] for w in ("ENABLE_TOOL_SEARCH", "ToolSearch")):
        out["shrink"] = ("MCP tool schemas load upfront — leave ENABLE_TOOL_SEARCH unset and ToolSearch allowed (tool search, Claude "
                        "models), fewer MCP servers and skill lists")
    print(json.dumps(out))


def resume_mark_name() -> str:
    sys.path.insert(0, str(DF / "tools" / "resume"))
    from resume import MARK  # noqa: PLC0415 — the resume mark's owner
    return MARK.name


def project_settings(project: Path) -> dict:
    sys.path.insert(0, str(DF / "tools" / "modules"))
    import settings  # noqa: PLC0415 — `.jdi/settings.json`'s owner
    return settings.read(project)


def status_line(settings: dict, project: Path, added: list) -> str | None:
    """The red chat warning as the status line, unless `.jdi/settings.json` has `"warn_line": false`, when the person has no
    status line of their own (project or `~/.claude/settings.json` — a project one would replace it); off — ours removed.
    A note for the installer output, or None."""
    want = project_settings(project).get("warn_line") is not False  # absent — on; only `false` turns it off
    cur = settings.get("statusLine")
    ours = isinstance(cur, dict) and cur.get("command") == STATUS_CMD
    if not want:
        if ours:
            del settings["statusLine"]
            added.append("statusLine removed")
        return None
    if ours:
        return None
    own = None
    for f in (claude_home() / "settings.json", project / ".claude" / "settings.json"):  # personal, team's shared
        try:
            own = own or json.loads(f.read_text(encoding="utf-8")).get("statusLine")
        except (OSError, ValueError, AttributeError):
            continue
    if cur or own:
        return ("note    warn line: a status line of your own is set — kept; to add the warning, print "
                f"«python3 {DF}/modules/claude-code/hooks.py statusline» output in it")
    settings["statusLine"] = {"type": "command", "command": STATUS_CMD}
    added.append("statusLine")
    return None


def cmd_statusline(_):
    """The red one-line chat warning (Claude Code status line; stdin — session JSON, not needed)."""
    try:
        data = json.loads(sys.stdin.read(), strict=False)
    except ValueError:
        data = {}
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or (data.get("cwd") if isinstance(data, dict) else None) or os.getcwd())
    lang = str(project_settings(project).get("language") or "en").lower()[:2]
    print(f"\033[31m{LINE.get({'kz': 'kk'}.get(lang, lang), LINE['en'])}\033[0m")


def own_status_line(project: Path):
    """A status line of the person's own: any known config folder (`~/.claude`, `$CLAUDE_CONFIG_DIR` — install may have
    run under another account) or the project's shared `.claude/settings.json`."""
    for f in (claude_home() / "settings.json", Path.home() / ".claude" / "settings.json", project / ".claude" / "settings.json"):
        try:
            own = json.loads(f.read_text(encoding="utf-8")).get("statusLine")
        except (OSError, ValueError, AttributeError):
            continue
        if own:
            return own
    return None


def smoke(script: Path, sub: str, data: dict, env_project: Path) -> str:
    """Output of the project's installed hook for one input (read-only inputs: the transcript does not exist)."""
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(env_project))
    env.pop("JDI_NO_REREAD_STOP", None)
    try:
        r = subprocess.run([sys.executable, str(script), sub], input=json.dumps(data), capture_output=True, text=True,
                           env=env, cwd=str(env_project), timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"did not run: {e}"
    return r.stdout.strip()


def decision(out: str) -> str:
    """allow (silent) / ask / deny / the raw output when it is not a hook answer."""
    if not out:
        return "allow"
    try:
        return json.loads(out).get("hookSpecificOutput", {}).get("permissionDecision") or out[:80]
    except (ValueError, AttributeError):
        return out[:80]


def cmd_check(args):
    """The project's installed hooks: settings in place and current, and each hook actually answers. Read-only."""
    project = Path(args.project).resolve()
    script = project / ".jdi" / "framework" / "modules" / "claude-code" / "hooks.py"
    if not script.is_file():
        print(f"not run: no framework copy in {project} (install.sh <project>)")
        sys.exit(2)
    rows = []  # (state, text): ok / FAIL / note
    path = settings_path(project)
    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(settings, dict)
    except (OSError, ValueError, AssertionError):
        settings = None
        rows.append(("FAIL", f"{path}: missing or not parsed — install.sh --update"))
    hooks = settings.get("hooks") if isinstance(settings, dict) and isinstance(settings.get("hooks"), dict) else {}
    groups = {e: [g for g in hooks.get(e, []) if isinstance(g, dict)] if isinstance(hooks.get(e), list) else [] for e in
              ("PreToolUse", "SessionStart", "SubagentStop", "PostToolUse", "Stop")}
    cmds = lambda g: [h.get("command") for h in g.get("hooks", []) if isinstance(h, dict)]  # noqa: E731
    if settings is not None:
        for event, matcher, cmd in INSTALLED:
            mine = [g for g in groups[event] if cmd in cmds(g)]
            if not mine:
                rows.append(("FAIL", f"hook {event} ({matcher}) missing — install.sh --update"))
            elif not any(g.get("matcher") == matcher for g in mine):
                rows.append(("FAIL", f"hook {event}: matcher {mine[0].get('matcher')!r}, current {matcher!r} — install.sh --update"))
            else:
                rows.append(("ok", f"hook {event} ({matcher})"))
        stale = [c for gs in groups.values() for g in gs for c in cmds(g) if c in OLD_CMDS + (OLD_POSTTOOL,)]
        if stale:
            rows.append(("FAIL", f"previous install's hooks left: {len(stale)} — install.sh --update"))
        perms = settings.get("permissions") if isinstance(settings.get("permissions"), dict) else {}
        deny = perms.get("deny") if isinstance(perms.get("deny"), list) else []
        missing = [r for r in READ_DENY if r not in deny] + [f"no {r}" for r in deny if r in OLD_READ_DENY]
        rows.append(("FAIL", f"permissions.deny without {', '.join(missing[:4])}{' …' if len(missing) > 4 else ''} — "
                     "install.sh --update") if missing else ("ok", "permissions.deny: secret files"))
        want = project_settings(project).get("warn_line") is not False
        cur = settings.get("statusLine")
        ours = isinstance(cur, dict) and cur.get("command") == STATUS_CMD
        own = cur if cur and not ours else own_status_line(project)
        if want and not ours and own:
            rows.append(("note", "warn line: a status line of your own — kept (add `hooks.py statusline` output to it)"))
        elif want and not ours:  # not a FAIL: the install's own-line lookup may have seen another config folder
            rows.append(("note", "warn line (statusLine) not installed — install.sh --update"))
        elif not want and ours:
            rows.append(("FAIL", "warn line installed though `warn_line: false` — install.sh --update"))
        elif ours:
            rows.append(("ok", "warn line (statusLine)"))
    base = {"session_id": CHECK_SESSION, "transcript_path": str(project / ".jdi" / "tmp" / "jdi-check-none.jsonl"),
            "cwd": str(project), "hook_event_name": "PreToolUse"}
    bash = lambda c: {**base, "tool_name": "Bash", "tool_input": {"command": c}}  # noqa: E731
    auto = autonomy(project)  # permissions full: a stop not in its «ask» list passes («allow»)
    asked = lambda sid: ("ask", "deny") if auto["permissions"] != "full" or sid in auto["ask"] else ("allow", "deny")  # noqa: E731
    for name, data, want in (("git commit", bash("git commit -m check"), asked("git-commit")),  # deny — an org stop or a staged secret
                             ("git push", bash("git push origin main"), asked("git-push")),
                             ("cat .env", bash("cat .env"), ("allow",)),  # no stop: the principle and READ_DENY
                             ("ls", bash("ls"), ("allow",))):
        got = decision(smoke(script, "pretool", data, project))
        rows.append(("ok" if got in want else "FAIL", f"stop: {name} — {got}" + ("" if got in want else f", expected {'/'.join(want)}")))
    fw = project / ".jdi" / "framework"
    target = fw / "core" / "contract.md"
    got = decision(smoke(script, "pretool", {**base, "tool_name": "Edit", "tool_input": {
        "file_path": str(target), "old_string": "a", "new_string": "b"}}, project))
    want = "allow" if fw.is_symlink() else "deny"
    rows.append(("ok" if got == want else "FAIL", f"stop: edit inside .jdi/framework ({'a link to the framework' if fw.is_symlink() else 'a copy'}) — {got}"
                 + ("" if got == want else f", expected {want}")))
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory(prefix="jdi-check-") as tmp:  # logs of the squeeze go here, not into the project
        tp = Path(tmp)
        (tp / ".jdi").mkdir()
        for f in (project / ".jdi").glob("*.json"):
            if f.name != resume_mark_name():  # an unfinished task mark would send the log into the task folder
                shutil.copy2(f, tp / ".jdi" / f.name)
        if (project / ".jdi" / "models").is_dir():
            shutil.copytree(project / ".jdi" / "models", tp / ".jdi" / "models")
        log = "\n".join(f"=== RUN   TestCheck{i}\n--- PASS: TestCheck{i} (0.00s)" for i in range(3000))
        out = smoke(script, "posttool", {**base, "cwd": tmp, "hook_event_name": "PostToolUse", "tool_name": "Bash",
                                         "tool_input": {"command": "go test ./..."},
                                         "tool_response": {"stdout": log, "stderr": "", "interrupted": False}}, tp)
        sys.path.insert(0, str(DF / "tools" / "guard"))
        try:
            from squeeze import card_limit  # noqa: E402
            off = card_limit(tp, None) is None
        except Exception:  # noqa: BLE001
            off = False
    if off:
        rows.append(("note", "long output: squeeze off by the session model card"))
    else:
        rows.append(("ok", "long output → summary") if "updatedToolOutput" in out else ("FAIL", f"long output not squeezed — {out[:80] or 'silent'}"))
    out = smoke(script, "compact", {**base, "hook_event_name": "SessionStart", "source": "compact"}, project)
    rows.append(("ok", "after compaction — restart reminder") if "additionalContext" in out else ("FAIL", f"after compaction — {out[:80] or 'silent'}"))
    if settings is not None and isinstance(settings.get("statusLine"), dict) and settings["statusLine"].get("command") == STATUS_CMD:
        out = smoke(script, "statusline", {"session_id": CHECK_SESSION, "cwd": str(project)}, project)
        rows.append(("ok", "warn line prints") if "⚠" in out else ("FAIL", f"warn line prints nothing — {out[:80]}"))
    for state, text in rows:
        print(f"{state:<7} {text}")
    bad = sum(s == "FAIL" for s, _ in rows)
    print(f"hooks check: {'ok' if not bad else f'{bad} failed'} — {project}")
    sys.exit(1 if bad else 0)


def cmd_uninstall(args):
    path = settings_path(args.project)
    try:
        settings = json.loads(path.read_text())
        hooks = settings["hooks"]
        assert isinstance(hooks, dict)
    except (OSError, ValueError, KeyError, TypeError, AssertionError):
        return
    removed = strip(hooks, tuple(c for _, _, c in INSTALLED) + (OLD_POSTTOOL,) + OLD_CMDS)
    if isinstance(settings.get("statusLine"), dict) and settings["statusLine"].get("command") == STATUS_CMD:
        del settings["statusLine"]
        removed = True
    deny = settings.get("permissions", {}).get("deny") if isinstance(settings.get("permissions"), dict) else None
    if isinstance(deny, list) and any(r in deny for r in (*READ_DENY, *OLD_READ_DENY)):
        settings["permissions"]["deny"] = [r for r in deny if r not in READ_DENY and r not in OLD_READ_DENY]
        if not settings["permissions"]["deny"]:
            del settings["permissions"]["deny"]
        if not settings["permissions"]:
            del settings["permissions"]
        removed = True
    if not removed:
        return
    if not hooks:
        del settings["hooks"]
    if settings:
        path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
    else:
        path.unlink()  # install created the file — do not leave it empty
    print(f"removed stops before action — {path}")


def strip(hooks, ours):
    """Remove commands `ours` from hooks, and empty groups and events too. True — something was removed."""
    removed = False
    for event in ("PreToolUse", "SessionStart", "SubagentStop", "PostToolUse", "Stop"):
        groups = hooks.get(event)
        if not isinstance(groups, list):
            continue
        left = []
        for g in groups:
            if not isinstance(g, dict) or not isinstance(g.get("hooks", []), list):
                left.append(g)
                continue
            keep = [h for h in g.get("hooks", []) if not (isinstance(h, dict) and h.get("command") in ours)]
            removed |= len(keep) < len(g.get("hooks", []))
            if keep:
                g["hooks"] = keep
                left.append(g)
        if left:
            hooks[event] = left
        else:
            del hooks[event]
    return removed


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pretool").set_defaults(func=cmd_pretool)
    sub.add_parser("compact").set_defaults(func=cmd_compact)
    sub.add_parser("posttool").set_defaults(func=cmd_posttool)
    sub.add_parser("subagentstop").set_defaults(func=cmd_subagentstop)
    sub.add_parser("stop").set_defaults(func=cmd_stop)
    sub.add_parser("statusline").set_defaults(func=cmd_statusline)
    t = sub.add_parser("test")
    t.add_argument("file")
    t.set_defaults(func=cmd_test)
    for name, func in (("install", cmd_install), ("uninstall", cmd_uninstall), ("check", cmd_check), ("request", cmd_request)):
        s = sub.add_parser(name)
        s.add_argument("project")
        s.set_defaults(func=func)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
