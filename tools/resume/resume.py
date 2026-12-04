#!/usr/bin/env python3
"""Resume a framework command after a session restart — without typing "/jdi <key>" again.

The coordinator (/jdi, /jdi-fix, /jdi-mr, /jdi-parallel, /jdi-audit, /jdi-security audit) sets a mark once it has determined the task
and removes it when done. The mark is <project>/.jdi/resume.json (personal, not in git: install.sh puts it in .git/info/exclude).
The SessionStart hook (startup|clear) hands unfinished commands to the new session: the user writes "continue" — the
session calls the same skill with the same arguments and goes through its Phase 0 again.
The same hook, in a project where the tour has not been offered yet (no <project>/.jdi/intro-shown), asks to offer
/jdi-intro in the first line of the first reply and sets that mark — one hint per project. Also the project task journal
(`tools/journal/journal.py brief`, up to 8 lines): the first line of the first reply — where work stopped, what waits for a
decision, what was interrupted; no unfinished tasks — nothing. Each unfinished mark names its artifact folder
(`{TASKS}/<key>/`, a program — `workdir.parallel_dir`). Task or program folders left in the old layout
(`workdir.old_tasks_line`, one `exists` check when there are none) — one line with the move command. Up to 3 «broken» signals of `tools/health/health.py` (framework parts that stopped working)
— named. A project doc `AGENTS.md` exists and the runtime's bridge
file does not load it (slot `agents.bridge`: `CLAUDE.md` with `@AGENTS.md`) — one line naming it: read before work, update with the change
(`approaches/process/project-doc.md`). To the person, not the model (`systemMessage`) — a warning
in the project's language not to paste personal data, secrets and corporate information into the chat; `.jdi/settings.json`
`"chat_warning": false` — off.

  resume.py set <command> <task> [--flags "<flags>"]   — mark: /<command> [flags] <task>
                                                       (with the runtime session id — slot runtime.session-self)
  resume.py done <command> <task> [--note TEXT]        — remove the mark; the task is finished (`{TASKS}/<task>/result.md`
      exists) — also rewrites its «Now» line (`plan.md`, `state.md` or `bug.md`) to «Now: done — TEXT» (default — today's
      UTC date) via `journal.finish_now`; no `result.md` or no «Now» line — only the mark is removed
      Also removes the records of what the task made (`tools/machine/created.py end-task`: exact task key and project,
      other tasks' records stay; one line «created: removed N of task <key>»). `set` prints one more line — the machine
      registry (services, docker folder) when it has something
  resume.py list                                       — unfinished commands of the project; a mark running in another live
      session (slot `runtime.session-state`, `session_alive`) — with the tail «running in session <id> — do not continue»;
      the hook names such marks apart and does not offer them (unknown state — the mark stays continuable)
  resume.py ready <command> <task>                     — the session is ready to restart (role-chain.md, «Session restart»,
      steps 1–3 done): under a runtime that restarts itself (env JDI_RUN_SIGNAL — Claude Code under `run.py`) writes
      .jdi/state/restart-ready.json with the line to type after `/clear` (the mark's command) and prints «auto restart: on»
      — end the turn; otherwise «auto restart: off» — the user restarts by hand
  (set/done/list take --project <dir> when the current dir is not in the project, e.g. in the framework repo)
  resume.py hook                                       — for SessionStart: stdin — hook JSON, stdout — context
  resume.py install <project>                          — hook in <project>/.claude/settings.local.json
  resume.py uninstall <project>                        — remove the hook
  resume.py check <project>                            — read-only: the hook in place, its script exists (exit 1 — not)

Project — CLAUDE_PROJECT_DIR, else the nearest dir upwards from the current one with .jdi/framework (framework install),
else the git root, else the current dir (the hook — also cwd from the hook input). Marks older than 14 days are not
shown and are dropped on the next write.
"""
from __future__ import annotations
import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
from workdir import (LEGACY, PARALLEL_REL, TASKS_REL, check_key, old_tasks_line, state_path, state_paths,  # noqa: E402
                     task_dir, work_path)

MARK = Path(".jdi") / "resume.json"
READY = "restart-ready.json"  # in `.jdi/state/`; read by the runtime's end-of-turn hook (Claude Code — hooks.py stop)
ALIVE_TIMEOUT = 10  # seconds for the slot `runtime.session-state`: a slow slot must not slow the session start
INTRO_MARK = Path(".jdi") / "intro-shown"
MAX_AGE = timedelta(days=14)
# no <project>/.jdi/framework (framework removed) — the hook stays silent instead of failing on every start
HOOK_CMD = ('f="$CLAUDE_PROJECT_DIR/.jdi/framework/tools/resume/resume.py"; '
            '[ ! -f "$f" ] || python3 "$f" hook')
# hook of the previous install (/dev* commands): install.sh <project> moves the project to JDI — removed
OLD_HOOK_CMD = ('f="$HOME/.claude/dev-framework/tools/resume/resume.py"; '
                '[ ! -f "$f" ] || python3 "$f" hook')
COMMANDS = ("jdi", "jdi-fix", "jdi-mr", "jdi-parallel", "jdi-audit", "jdi-security")
# marks of a previous install and of removed commands
OLD_COMMANDS = {"dev": "jdi", "dev-fix": "jdi-fix", "dev-mr": "jdi-mr", "dev-rule": "jdi", "jdi-rule": "jdi"}


def now():
    return datetime.now(timezone.utc)


def project_dir(start=None):
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        return Path(os.environ["CLAUDE_PROJECT_DIR"])
    start = Path(start or Path.cwd()).resolve()
    for d in (start, *start.parents):
        if (d / ".jdi" / "framework").exists():
            return d
    try:
        top = subprocess.run(["git", "-C", str(start), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, check=True).stdout.strip()
        return Path(top) if top else start
    except (OSError, subprocess.CalledProcessError):
        return start


def target(args):
    return Path(args.project).resolve() if args.project else project_dir()


def same_task(project, task):
    """A path inside the project — relative to it: absolute and relative paths to the same log are one mark."""
    p = Path(task)
    if p.is_absolute():
        try:
            return str(p.resolve().relative_to(project.resolve()))
        except ValueError:
            return task
    return os.path.normpath(task)


def raw_marks(project) -> list[dict]:
    """Every entry of `.jdi/resume.json` as written (no age or command filter) — for readers of the marks' times."""
    try:
        data = json.loads(work_path(project, MARK.name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [e for e in data if isinstance(e, dict)] if isinstance(data, list) else []


def load(project):
    fresh = []
    for e in raw_marks(project):
        try:
            if isinstance(e, dict) and e.get("command") in OLD_COMMANDS:
                e["command"] = OLD_COMMANDS[e["command"]]
            ok = (e["command"] in COMMANDS and isinstance(e["task"], str) and e["task"]
                  and isinstance(e.get("flags", ""), str))
            if ok and timedelta(0) <= now() - datetime.fromisoformat(e["time"]) <= MAX_AGE:
                fresh.append(e)
        except (KeyError, TypeError, ValueError):
            continue
    return fresh


def save(project, entries):
    path = project / MARK
    (project / LEGACY["resume.json"]).unlink(missing_ok=True)  # previous location: load read the marks, they are written here
    if not entries:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def line(e):
    return " ".join(x for x in ("/" + e["command"], e.get("flags", ""), e["task"]) if x)


def age(e):
    minutes = int((now() - datetime.fromisoformat(e["time"])).total_seconds() // 60)
    if minutes < 60:
        return f"{minutes} min ago"
    if minutes < 48 * 60:
        return f"{minutes // 60} h ago"
    return f"{minutes // (24 * 60)} d ago"


def folder_of(e) -> str | None:
    """The mark's artifact folder from the repository root — the task folder, a `/jdi-parallel` program's folder;
    a task that is not a key (an MR link) — None."""
    try:
        key = check_key(e["task"])
    except ValueError:
        return None
    return f"{PARALLEL_REL if e['command'] == 'jdi-parallel' else TASKS_REL}/{key}/"


def context(entries, running=()):
    """The hook's text. `running` — (mark, session id) of marks that run in another live session: named apart, not
    offered for continuing; the choice «one/several» is by `entries` (the marks to continue)."""
    rows = "\n".join(f"- `{line(e)}` — marked {age(e)}" + (f", artifacts `{f}`" if (f := folder_of(e)) else "")
                     for e in entries)
    busy = "\n".join(f"- `{line(e)}` runs in session `{sid}` — do not continue it" for e, sid in running)
    pick = ("One command — continue it." if len(entries) == 1
            else "Several commands — ask in one line which one to continue.")
    if not entries:
        return ("JDI: unfinished work in this project (mark `.jdi/resume.json`) runs in another live session — "
                f"do not continue it:\n{busy}\nDo not offer to continue and do not remind.")
    return (
        "JDI: unfinished work in this project (mark `.jdi/resume.json`):\n"
        f"{rows}\n" + (f"Not to continue:\n{busy}\n" if busy else "") +
        "If the user's first message asks to continue (\"continue\", \"go on\", \"ok\", «дальше», «продолжай», «го» etc.) — "
        "it continues this command: call its skill (name without \"/\", arguments — the rest of the line) as if "
        f"the user had typed it; the skill's Phase 0 (Step 1) — again, then from the stopping point by the task artifacts, as the skill says. {pick} "
        "The user writes about something else — do not continue and do not remind. The user says the task is finished "
        "or abandoned — `python3 .jdi/framework/tools/resume/resume.py done <command> <task> "
        "--project <project root>`."
    )


def intro():
    return (
        "JDI: the framework tour has not been offered in this project yet. Once — as the first line of the very first "
        "text in this session, whatever the message is about — \"You can take a tour of JDI features: "
        "`/jdi-intro`.\" (in the user's language), then the reply as usual. The line is already in the conversation — do not "
        "repeat it: neither in the final text of the same reply after tools and agents, nor in later replies. Do not offer it "
        "in this project again."
    )


def journal(project):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
    try:
        import journal as j
        lines = j.brief_lines(project)
    except Exception:  # noqa: BLE001 — the journal must not break session start
        return ""
    if not lines:
        return ""
    return (f"JDI: project task journal (`{TASKS_REL}/`, by artifacts):\n" + "\n".join(f"- {x}" for x in lines)
            + "\nAs the first line of your first reply in this session (after the tour line, if any) — one line from the journal: "
            "where work stopped, what waits for a decision, what was interrupted; then the reply as usual. Do not repeat it "
            "in the same reply or later ones.")


def session_id(project: Path) -> str | None:
    """The calling runtime session (slot `runtime.session-self` of the project's runtime module: one JSON line
    `{"session", "runtime_pid"}`); no slot, unknown or an error — None. Never raises."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "usage"))
        import session as rt  # noqa: PLC0415
        for cmd in rt.runtime_cmds(project, "runtime.session-self"):
            r = subprocess.run(rt.fill(cmd, project), shell=True, capture_output=True, text=True, timeout=10)
            sid = json.loads((r.stdout.strip().splitlines() or ["{}"])[-1]).get("session")
            return sid if isinstance(sid, str) and sid else None
    except Exception:  # noqa: BLE001 — a mark without a session id is still a mark
        return None
    return None


def session_alive(project: Path, sid: str) -> bool | None:
    """Does session `sid` run now (slot `runtime.session-state`: the first command + ` --session <sid>`, field
    `session_alive`); no slot, an error, a timeout, no field — None (unknown: the mark stays continuable). Never raises.
    Proof input substitution (no change of behaviour): `DF_SESSION_ALIVE` — a JSON `{session: bool}` or a mode:
    `none` (no slot), `fail` (a failed slot), `slow` (a slot over the timeout); `DF_SESSION_ALIVE_LOG` — a file the
    asked ids are appended to."""
    try:
        log = os.environ.get("DF_SESSION_ALIVE_LOG")
        if log:
            with open(log, "a", encoding="utf-8") as f:
                f.write(sid + "\n")
        fake = os.environ.get("DF_SESSION_ALIVE")
        if fake is not None:
            if fake in ("none", "fail"):
                return None
            if fake == "slow":
                subprocess.run("sleep 30", shell=True, capture_output=True, timeout=ALIVE_TIMEOUT)
                return None
            alive = json.loads(fake).get(sid)
            return alive if isinstance(alive, bool) else None
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "usage"))
        import session as rt  # noqa: PLC0415
        for cmd in rt.runtime_cmds(project, "runtime.session-state")[:1]:
            r = subprocess.run(f"{rt.fill(cmd, project)} --session {shlex.quote(sid)}", shell=True, capture_output=True,
                               text=True, timeout=ALIVE_TIMEOUT)
            alive = json.loads((r.stdout.strip().splitlines() or ["{}"])[-1]).get("session_alive")
            return alive if isinstance(alive, bool) else None
    except Exception:  # noqa: BLE001 — a session check must not break the start: the mark stays continuable
        return None
    return None


def split_running(project: Path, entries: list, caller: str | None) -> tuple[list, list]:
    """(marks to continue, [(mark, session id)] running in another live session): running — the mark has a `session`
    other than `caller` and `session_alive` is True; a mark without a session, the caller's own, unknown — to continue."""
    go, busy = [], []
    asked: dict[str, bool] = {}  # one slot call per distinct session per call
    for e in entries:
        sid = e.get("session")
        if isinstance(sid, str) and sid and sid != caller:
            if sid not in asked:
                asked[sid] = session_alive(project, sid) is True
        if isinstance(sid, str) and sid and sid != caller and asked[sid]:
            busy.append((e, sid))
        else:
            go.append(e)
    return go, busy


def machine_note() -> str | None:
    """One line of the machine registry (services, docker folder) — one read of `machine.json`, no docker, no network;
    any failure — no line."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
        import jdi_machine
        return jdi_machine.summary()
    except Exception:  # noqa: BLE001 — a mark must not fail on the registry
        return None


def end_task_created(project: Path, task: str) -> None:
    """Remove the records the task made (`created.end_task`: exact task key and real project path); fail-open."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "machine"))
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
        import created
        for ln in created.end_task(project, task):
            print(ln)
    except Exception as e:  # noqa: BLE001 — the end of a task must not fail on cleanup
        print(f"created: not cleaned ({type(e).__name__})", file=sys.stderr)


def cmd_set(args):
    project = target(args)
    args.task = same_task(project, args.task)
    entries = [e for e in load(project) if (e["command"], e["task"]) != (args.command, args.task)]
    entry = {"command": args.command, "task": args.task, "time": now().isoformat(timespec="seconds")}
    sid = session_id(project)
    if sid:
        entry["session"] = sid  # the runtime session that set it — a monitor links the task to the session
    if args.flags:
        entry["flags"] = args.flags.strip()
    entries.append(entry)
    save(project, entries)
    print(f"mark: {line(entry)}")
    note = machine_note()
    if note:
        print(note)


def cmd_done(args):
    project = target(args)
    args.task = same_task(project, args.task)
    entries = load(project)
    left = [e for e in entries if (e["command"], e["task"]) != (args.command, args.task)]
    save(project, left)
    print("mark removed" if len(left) < len(entries) else "no mark")
    end_task_created(project, args.task)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
    import journal as j  # lazy: journal imports resume at the top
    try:
        folder = task_dir(project, j.mark_key(args.task))
    except ValueError:  # not a task key (a path, `..`): no folder of its own
        return
    if not folder.is_dir():
        return
    note = args.note or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    written = j.finish_now(folder, note)
    if written:
        line = next(x for x in written.read_text(encoding="utf-8", errors="replace").splitlines()
                    if j.NOW_LINE.match(x))
        print(f"{line.strip()} in {written.name}")


def write_ready(project: Path, next_line: str) -> bool:
    """The restart-ready mark for the runtime's end-of-turn hook; False — no self-restarting runtime (no JDI_RUN_SIGNAL)."""
    if not os.environ.get("JDI_RUN_SIGNAL"):
        return False
    path = state_path(project, READY, write=True)
    path.write_text(json.dumps({"time": now().isoformat(timespec="seconds"), "next": next_line,
                                "signal": os.environ["JDI_RUN_SIGNAL"]}, ensure_ascii=False) + "\n")
    return True


READY_MAX_SEC = 600  # a restart mark older than this — a session that did not end its turn then; not acted on


def signal_restart(project: Path, stop_hook_active=False) -> str | None:
    """The line the runtime types after a fresh start, the signal written and the marks removed; None — nothing to do."""
    sig = os.environ.get("JDI_RUN_SIGNAL")
    ready = state_path(project, READY)
    if not sig or stop_hook_active or not ready.is_file():
        return None
    try:
        mark = json.loads(ready.read_text(encoding="utf-8"))
        old = (datetime.now(timezone.utc) - datetime.fromisoformat(mark["time"])).total_seconds()
        nxt = mark["next"]
        if mark.get("signal") not in (None, sig):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(nxt, str) or not nxt.strip() or not 0 <= old <= READY_MAX_SEC:
        return None
    Path(sig).write_text(json.dumps({"next": nxt}, ensure_ascii=False), encoding="utf-8")
    for p in (*state_paths(project, READY), *state_paths(project, "restart-requested.json")):
        p.unlink(missing_ok=True)  # the ready mark and a stage's agent stop (the new session works), both locations
    return nxt


def cmd_ready(args):
    project = target(args)
    task = same_task(project, args.task)
    e = next((e for e in load(project) if (e["command"], e["task"]) == (args.command, task)), None)
    nxt = line(e) if e else line({"command": args.command, "task": task})
    if write_ready(project, nxt):
        print(f"auto restart: on — end the turn now; the session restarts itself and types «{nxt}»")
    else:
        print("auto restart: off (the session was not started through the runtime's wrapper) — start a fresh session and resume "
              f"with the saved command «{nxt}»")


def cmd_list(args):
    project = target(args)
    entries = load(project)
    busy = {id(e): sid for e, sid in split_running(
        project, entries, session_id(project) if any(e.get("session") for e in entries) else None)[1]}
    for e in entries:
        print(f"{line(e)}\t{age(e)}" + (f"\trunning in session {busy[id(e)]} — do not continue" if id(e) in busy else ""))
    if not entries:
        print("no unfinished commands")


# shown to the person at every session start and after /clear (not to the model): what not to paste into the chat
WARNING = {
    "ru": "⚠ JDI: не вставляйте в чат личные данные клиентов, пароли, ключи и токены, корпоративные и коммерческие сведения — "
          "всё из чата уходит во внешнюю модель. Документы с такими данными — обезличенными или файлом для обработки скриптом.",
    "kk": "⚠ JDI: чатқа клиенттердің жеке деректерін, құпиясөздерді, кілттер мен токендерді, корпоративтік және коммерциялық "
          "мәліметтерді қоймаңыз — чаттағының бәрі сыртқы модельге кетеді. Ондай құжаттар — иесіздендірілген түрде немесе "
          "скриптпен өңдеуге файл ретінде.",
    "en": "⚠ JDI: do not paste clients' personal data, passwords, keys and tokens, corporate or commercial information into "
          "the chat — everything in it goes to an external model. Documents with such data — anonymized, or as a file for a "
          "script to process.",
}


def warning(project: Path) -> str | None:
    """The chat warning in the project's language (`.jdi/settings.json` `language`; else English); `chat_warning: false` — off."""
    import settings  # noqa: PLC0415 — `.jdi/settings.json`'s owner (tools/modules is on the path)
    s = settings.read(project)
    if isinstance(s, dict) and s.get("chat_warning") is False:
        return None
    lang = str((s or {}).get("language") or "en").lower()[:2] if isinstance(s, dict) else "en"
    return WARNING.get({"kz": "kk"}.get(lang, lang), WARNING["en"])


PROJECT_DOC = "AGENTS.md"  # approaches/process/project-doc.md


HEALTH_SHOWN = 3  # broken-part signals named at a session start
START_NOTES = ("backlog-unrefined",)  # `note` signals also named at a start


def health_lines(project: Path) -> list[str]:
    """Up to HEALTH_SHOWN `broken` signals of `tools/health/health.py` (a framework part did not do its job); spend
    signals stay in the task result. Never raises."""
    if not (project / ".jdi").is_dir():
        return []
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "health"))
        from health import collect, recent  # noqa: PLC0415
        bad = [s for s in recent(project, collect(project)) if s.get("kind") == "broken" or (s.get("kind") == "note" and s.get("id") in START_NOTES)]
    except Exception:  # noqa: BLE001 — the hook must not fail
        return []
    return [f"- {s['id']}: " + (f"{s['task']}: " if s.get("task") else "") + s["text"] for s in bad[:HEALTH_SHOWN]] + \
        ([f"- … {len(bad) - HEALTH_SHOWN} more — health.py <project>"] if len(bad) > HEALTH_SHOWN else [])


def doc_bridge_missing(project: Path) -> bool:
    """The project's runtime needs a bridge to load `AGENTS.md` (slot `agents.bridge`, Claude Code — `CLAUDE.md` with
    `@AGENTS.md`) and it is missing; no bridge declared — the runtime reads the file natively."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "project"))
        from doc import bridge_missing
        return bridge_missing(project)
    except Exception:  # noqa: BLE001 — the hook must not fail: name the doc
        return True


SLOW_START = 5.0  # seconds: a longer start hook — a line to the user and a `slow-hook` row of the framework feedback


def cmd_hook(_):
    began = time.monotonic()
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    cwd = data.get("cwd")
    project = project_dir(cwd if isinstance(cwd, str) else None)
    from overview import startup_overview

    summary = startup_overview(project)
    parts = [summary] if summary else []
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "git"))
    from sync import start_context  # noqa: PLC0415 — the start check (`approaches/process/git.md#start-check`), never raises

    check = start_context(project)
    if check:
        parts.append(check)
    try:  # a fresh context (start or /clear): the restart counter of the previous session does not carry over
        work_path(project, "session.json").unlink(missing_ok=True)
    except OSError:
        pass
    mark = work_path(project, "intro-shown")
    # the tour skill is linked in the project: after a framework update without install.sh it is missing — keep the mark
    if (project / ".claude" / "skills" / "jdi-intro").exists() and not mark.exists():
        try:
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.touch()  # mark right away: the hint is not repeated in later sessions
            parts.append(intro())
        except OSError:
            pass
    entries = load(project)
    if entries:
        caller = data.get("session_id")
        if not (isinstance(caller, str) and caller):
            caller = session_id(project) if any(e.get("session") for e in entries) else None
        go, busy = split_running(project, entries, caller)
        parts.append(context(go, busy))
    brief = journal(project)
    if brief:
        parts.append(brief)
    try:  # an older framework copy wrote task or program folders in the old layout
        old = old_tasks_line(project)
    except OSError:  # an unreadable folder must not break session start
        old = None
    if old:
        parts.append(f"JDI: {old} (say it in the first reply).")
    sick = health_lines(project)
    if sick:
        parts.append("JDI health — framework parts that stopped working (tools/health/health.py; say it in the first reply):\n"
                     + "\n".join(sick))
    if (project / PROJECT_DOC).is_file() and doc_bridge_missing(project):
        parts.append(f"JDI: the project doc for AI — {PROJECT_DOC}: read it before working on this project (purpose, words, "
                     "run and check, where things are, traps); you change what it describes — update it in the same change "
                     "(.jdi/framework/approaches/process/project-doc.md).")
    out = {}
    if parts:
        out["hookSpecificOutput"] = {"hookEventName": "SessionStart", "additionalContext": "\n\n".join(parts)}
    warn = warning(project) if (project / ".jdi").is_dir() else None
    took = time.monotonic() - began
    if took > SLOW_START:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
        from jdi_logs import slow_hook  # noqa: PLC0415 — the framework feedback journal (`install.sh --logs report`)
        slow_hook(project, "session-start", took)
        slow = f"JDI: the session start took {took:.0f} s — recorded for the framework (install.sh --logs report)."
        warn = f"{warn}\n{slow}" if warn else slow
    if warn:
        out["systemMessage"] = warn
    if out:
        print(json.dumps(out, ensure_ascii=False))


def cmd_install(args):
    path = Path(args.project).resolve() / ".claude" / "settings.local.json"
    remove_hooks(path, {OLD_HOOK_CMD}, "resume hook of the previous install (/dev)")
    try:
        settings = json.loads(path.read_text()) if path.exists() else {}
    except ValueError:
        settings = None
    hooks = settings.setdefault("hooks", {}) if isinstance(settings, dict) else None
    groups = hooks.setdefault("SessionStart", []) if isinstance(hooks, dict) else None
    if not isinstance(groups, list) or not all(isinstance(g, dict) and isinstance(g.get("hooks", []), list) for g in groups):
        sys.exit(f"{path}: cannot parse (need an object with hooks.SessionStart as a list) — hook not added, fix the file")
    if any(isinstance(h, dict) and h.get("command") == HOOK_CMD for g in groups for h in g.get("hooks", [])):
        print(f"ok      resume hook — {path}")
        return
    groups.append({"matcher": "startup|clear", "hooks": [{"type": "command", "command": HOOK_CMD}]})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
    print(f"hook    resume a command after a session restart — {path}")


def cmd_check(args):
    """Read-only: the session start hook is in place (resume after a restart, the chat warning) and its script exists."""
    project = Path(args.project).resolve()
    path = project / ".claude" / "settings.local.json"
    try:
        groups = json.loads(path.read_text(encoding="utf-8"))["hooks"]["SessionStart"]
        assert isinstance(groups, list)
    except (OSError, ValueError, KeyError, TypeError, AssertionError):
        groups = []
    rows = []
    mine = [g for g in groups if isinstance(g, dict) and any(isinstance(h, dict) and h.get("command") == HOOK_CMD
                                                             for h in g.get("hooks", []) if isinstance(g.get("hooks"), list))]
    old = any(isinstance(h, dict) and h.get("command") == OLD_HOOK_CMD for g in groups if isinstance(g, dict)
              for h in (g.get("hooks") if isinstance(g.get("hooks"), list) else []))
    script = project / ".jdi" / "framework" / "tools" / "resume" / "resume.py"
    rows.append(("ok", "hook SessionStart (startup|clear): resume and the chat warning") if mine and script.is_file() else
                ("FAIL", "hook SessionStart (startup|clear) missing — install.sh --update" if not mine else
                 f"hook SessionStart: {script} missing — install.sh --update"))
    if old:
        rows.append(("FAIL", "previous install's resume hook left — install.sh --update"))
    warn = warning(project)
    rows.append(("ok", "chat warning at session start") if warn else ("note", "chat warning off (`chat_warning: false`)"))
    for state, text in rows:
        print(f"{state:<7} {text}")
    sys.exit(1 if any(s == "FAIL" for s, _ in rows) else 0)


def cmd_uninstall(args):
    path = Path(args.project).resolve() / ".claude" / "settings.local.json"
    remove_hooks(path, {HOOK_CMD, OLD_HOOK_CMD}, "resume hook")


def remove_hooks(path, cmds, what):
    try:
        settings = json.loads(path.read_text())
        groups = settings["hooks"]["SessionStart"]
        assert isinstance(groups, list) and all(isinstance(g, dict) and isinstance(g.get("hooks", []), list) for g in groups)
    except (OSError, ValueError, KeyError, TypeError, AssertionError):
        return
    if not any(isinstance(h, dict) and h.get("command") in cmds for g in groups for h in g.get("hooks", [])):
        return
    left = []
    for g in groups:
        g["hooks"] = [h for h in g.get("hooks", []) if not (isinstance(h, dict) and h.get("command") in cmds)]
        if g["hooks"]:
            left.append(g)
    if left:
        settings["hooks"]["SessionStart"] = left
    elif "SessionStart" in settings.get("hooks", {}):
        del settings["hooks"]["SessionStart"]
        if not settings["hooks"]:
            del settings["hooks"]
    if settings:
        path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
    else:
        path.unlink()  # install created the file — do not leave it empty
    print(f"removed {what} — {path}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set")
    s.add_argument("command", choices=COMMANDS)
    s.add_argument("task")
    s.add_argument("--flags", default="")
    s.set_defaults(func=cmd_set)
    d = sub.add_parser("done")
    d.add_argument("command", choices=COMMANDS)
    d.add_argument("task")
    d.add_argument("--note", default="")
    d.set_defaults(func=cmd_done)
    ls = sub.add_parser("list")
    ls.set_defaults(func=cmd_list)
    r = sub.add_parser("ready")
    r.add_argument("command", choices=COMMANDS)
    r.add_argument("task")
    r.set_defaults(func=cmd_ready)
    for sp in (s, d, ls, r):
        sp.add_argument("--project", default=None)
    sub.add_parser("hook").set_defaults(func=cmd_hook)
    i = sub.add_parser("install")
    i.add_argument("project")
    i.set_defaults(func=cmd_install)
    u = sub.add_parser("uninstall")
    u.add_argument("project")
    u.set_defaults(func=cmd_uninstall)
    c = sub.add_parser("check")
    c.add_argument("project")
    c.set_defaults(func=cmd_check)
    argv = sys.argv[1:]
    if "--flags" in argv[:-1]:  # the flags value itself starts with "--" — argparse rejects it as a separate word
        i = argv.index("--flags")
        argv[i:i + 2] = ["--flags=" + argv[i + 1]]
    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
