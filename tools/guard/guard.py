#!/usr/bin/env python3
"""Stops before action — shared evaluation for runtime modules (core/contract.md, «Stops before action»; file format —
core/modules.md, «Stops file»). A runtime turns a call of its tool into stop subjects (shell command, edit path, patch
text, SQL) and gets a decision; runtime hooks and plugins are thin wrappers over this.

  guard.py decide   — stdin: {"project": <root>, "agent": <subagent name or null>, "bash": <command>,
                      "edit": [<path>, …], "text": {<path>: <text the edit writes>}, "patch": <patch text>,
                      "sql": <query>} (any of the fields; with "bash" — "cwd": the folder it runs in, `git add` paths
                      are resolved from it; none — the root); "text" and the «+» lines of "patch" — subjects
                      ("Edit", "text", "<path from the root>\n<text>") for a stop `check` only (no regular expression over
                      them; never logged or put into a reason);
                      stdout: {"decision": "ask"|"deny", "reason": "… [stop <id>, <where>]"} or {} — no stop
  guard.py autonomy [<project>] — `.jdi/settings.json` «autonomy»: «permissions: full|ask» (full — `ask` stops pass except
                      the «ask» list, default network-upload, db-volume; a runtime also skips its own prompt) and
                      «questions: recommended|ask» (role-chain.md, «Autonomy»)

Stops — core/guard.json and the guard slot of all project modules and their chains (tools/modules/manifest.py: list
.jdi/modules.json, no list — by detect). Own check, not from data: an edit inside <project>/.jdi/framework when it is
a copy, not a symlink (maintain/rules-editing.md, «Where the framework is edited»), — deny; a commit into the framework
repository from another project (either install kind, `framework_repo`) — ask. Conditions of a stop (`applies`, after its
regular expression matched): `agent` — matched against the subagent name, an empty string in the main session; `shell`;
`setting` — fields of `.jdi/settings.json` (`settings.CHOICES`); `check` — a function of the module (`load_check`). A
`line` rule — over the whole command line (`line_text`: heredoc bodies and
quoted arguments with a separator blanked); a write by a command (`>`, `>>`) is also checked by `Edit` stops on
the target path outside quotes and heredoc bodies (also tee, touch, mkdir, mv, the target of cp and ln; not inside
sh -c); an argument that is a symlink: the path it points to is appended to the command for the rules. A rule with
`file_heredoc_text` — the body of `cat > file <<EOF` is not in its `command` (text written, not read).
Own errors do not block work: input, manifest, stops file or regular expression not parsed — {} (exit 0) and one
warning line on stderr and in `<project>/.jdi/guard.log` (`fail_open`): the stops did not check this call. Except where a
silent pass would drop a protection: a failed `check`, a failed leak check before a commit, a commit while a module's
stops file or the module list is not parsed — an `ask` marked «NOT CHECKED» without a stop id (autonomy does not drop it).
A stop that fired on a real call (`decide`, the Claude Code hook) — one line in `<project>/.jdi/stops.jsonl` (`record`: ids,
decision, agent, tool; no command text), read by `tools/status/status.py`; the runtime's own stops (restart, after
compaction, re-read) too, with their numbers.
"""

from __future__ import annotations
import json
import os
import re
import shlex
import sys
import time
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
PATCH_PATHS = re.compile(r"^(?:\*\*\* (?:Add|Update|Delete) File: |\*\*\* Move to: |(?:\+\+\+|---) (?:[ab]/)?)(.+?)(?:\t.*)?\s*$", re.M)
SHELLS = {"sh", "bash", "zsh", "dash"}
CONTAINER_EXEC = {("docker", "exec"), ("docker", "run"), ("podman", "exec"), ("kubectl", "exec")}
VALUE_OPTS = {"-u", "--user", "-w", "--workdir", "-e", "--env", "--env-file", "-n", "--namespace", "-c", "--container",
              "--name", "-v", "--volume", "-p", "--publish", "--network", "--entrypoint", "-f", "--file", "-p",
              "--project-name", "--context", "--profile"}
COPY = Path(".jdi") / "framework"
sys.path.insert(0, str(DF / "tools" / "lang"))
try:
    from terms import en
except ImportError:  # no tools/lang — the reason tag stays English
    def en(_key):
        return "[stop"

def fail_open(project, what):
    """A stop evaluation failed and lets the call through: one line on stderr and in `.jdi/guard.log`; never raises."""
    line = f"JDI guard: stops not checked (fail-open) — {what}"
    try:
        print(line, file=sys.stderr)
        log = log_path(project)
        if log.parent.is_dir():
            from datetime import datetime, timezone
            with log.open("a", encoding="utf-8") as f:
                f.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {line}\n")
            sys.path.insert(0, str(DF / "tools" / "data"))
            from jdi_logs import hook_failure
            hook_failure(log.parent.parent)
    except Exception:  # noqa: BLE001 — the warning must not break the hook
        pass


STOPS_LOG = Path(".jdi") / "stops.jsonl"
GUARD_LOG = Path(".jdi") / "guard.log"
STOPS_KEEP = 200  # lines kept; the file is trimmed to them once it holds twice as many


def stops_rows(project) -> list[dict]:
    """Rows of `.jdi/stops.jsonl` (the stops that fired), oldest first."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
    import journal  # noqa: PLC0415
    return journal.jsonl(Path(project) / STOPS_LOG)


def log_path(project) -> Path:
    """`.jdi/guard.log` — «stops not checked» lines (`fail_open`)."""
    return Path(project or os.getcwd()) / GUARD_LOG


def record(project, agent, tool, result, ids=None, extra=None):
    """A stop that fired on a real call — one line in `<project>/.jdi/stops.jsonl`: time, decision, stop ids («own» — a
    check without an id), agent, tool; no command text or paths (they may hold secrets). Read by `tools/status/status.py`;
    personal (`install.py` LOCAL). A runtime's own stop (session restart, after compaction, re-read) — its `ids` and
    `extra` numbers (context, threshold) given by the runtime. No `.jdi/` — nothing; never raises."""
    if not result or result[0] not in ("ask", "deny"):
        return
    try:
        path = Path(project) / STOPS_LOG
        if not path.parent.is_dir():
            return
        from datetime import datetime, timezone
        ids = ids or re.findall(re.escape(en("guard.stop")) + r" ([\w.-]+),", result[1]) or ["own"]
        row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "decision": result[0], "stops": ids,
               "agent": agent, "tool": tool, **(extra or {})}
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        if len(lines) > 2 * STOPS_KEEP:
            path.write_text("\n".join(lines[-STOPS_KEEP:]) + "\n", encoding="utf-8")
    except Exception:  # noqa: BLE001 — the record must not stop the call
        pass


def split_commands(line):
    """Shell line → (simple commands, bodies of $(…) and `…` substitutions). Splits on ; & | ( ) and newline outside
    quotes; «\\» + newline — a space, «\\» + char — the char; a heredoc body stays in its command."""
    out, subs, cur, quote, i, n = [], [], [], None, 0, len(line)
    heredocs = []  # heredoc terminators of this line: the body starts at the next newline
    while i < n:
        c = line[i]
        if quote == "'":
            cur.append(c)
            quote = None if c == "'" else quote
        elif c == "\\" and i + 1 < n:
            if line[i + 1] != "\n":
                cur.append(line[i:i + 2])
            else:
                cur.append(" ")
            i += 1
        elif quote == '"' and c == '"':
            cur.append(c)
            quote = None
        elif c == "$" and line[i + 1:i + 2] == "(" or c == "`":
            end = closing(line, i)
            subs.append(line[i + (1 if c == "`" else 2):end])
            cur.append(line[i:end + 1])
            i = end
        elif quote == '"':
            cur.append(c)
        elif c in "'\"":
            quote = c
            cur.append(c)
        elif c == "<" and line[i:i + 2] == "<<" and line[i + 2:i + 3] != "<":
            m = re.match(r"<<-?\s*(['\"]?)([\w.-]+)\1", line[i:])
            if m:
                heredocs.append((m.group(2), line[i + 2:i + 3] == "-"))
                cur.append(m.group(0))
                i += len(m.group(0))
                continue
            cur.append(c)
        elif c == "\n" and heredocs:
            for word, strip in heredocs:  # the body up to the terminator line is part of the command
                while i < n:
                    j = line.find("\n", i + 1)
                    j = n if j < 0 else j
                    body = line[i + 1:j]
                    cur.append("\n" + body)
                    i = j
                    if (body.lstrip("\t") if strip else body) == word:
                        break
            heredocs = []
            continue
        elif c in ";&|()\n":
            out.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    out.append("".join(cur))
    return [x.strip() for x in out if x.strip()], subs


def closing(line, i):
    """Index of the closing paren of $(…) or backquote of `…` from position i (none — end of line)."""
    if line[i] == "`":
        j = line.find("`", i + 1)
        return j if j > 0 else len(line)
    depth, j, quote = 0, i + 1, None
    while j < len(line):
        c = line[j]
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return len(line)


# wrappers: options with a value — the value is not the command name; for timeout the first word after options is the duration
WRAPPER_VALUES = {"sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U", "--user", "--group"},
                  "env": {"-u", "-C", "-S", "--unset", "--chdir"}, "nice": {"-n", "--adjustment"},
                  "xargs": {"-n", "-I", "-L", "-P", "-d", "-s", "-E", "-a", "--max-args", "--max-procs"},
                  "timeout": {"-s", "-k", "--signal", "--kill-after"}, "watch": {"-n", "-d", "--interval"},
                  "time": set(), "command": set(), "nohup": set(), "exec": {"-a"}}
KEYWORDS = ("{", "}", "!", "then", "do", "else", "if", "elif", "while", "until", "done", "fi")  # skipped before a command


def simple(tokens, depth=0):
    """Words of a simple command → [normalized line, …]: without wrappers, name without path; sh -c '…', eval and a
    command in a container (docker exec, docker compose exec|run, kubectl exec) — also as separate commands."""
    while tokens:
        t = tokens[0]
        if t in KEYWORDS or re.match(r"^\w+=", t):
            tokens = tokens[1:]
            continue
        name = os.path.basename(t)
        if name in WRAPPER_VALUES:
            tokens = tokens[1:]
            while tokens and (tokens[0].startswith("-") or name == "env" and re.match(r"^\w+=", tokens[0])):
                tokens = tokens[2:] if tokens[0] in WRAPPER_VALUES[name] else tokens[1:]
            if name == "timeout" and tokens:
                tokens = tokens[1:]  # duration
            continue
        break
    if not tokens:
        return []
    tokens = [os.path.basename(tokens[0]) or tokens[0]] + tokens[1:]
    out = [shlex.join(tokens)]
    if depth > 3:
        return out
    if tokens[0] == "eval":
        out += commands(" ".join(tokens[1:]), depth + 1)
    flag = next((k for k, t in enumerate(tokens[1:-1], 1) if re.match(r"^-\w*c\w*$", t)), None)
    if tokens[0] in SHELLS and flag:
        out += commands(tokens[flag + 1], depth + 1)
    rest = tokens[1:]
    while rest and rest[0].startswith("-"):  # global docker/kubectl options
        rest = rest[2:] if rest[0] in VALUE_OPTS else rest[1:]
    if rest and (tokens[0], rest[0]) in CONTAINER_EXEC or tokens[0] in ("docker", "docker-compose", "podman") and rest[:2] in (
            ["compose", "exec"], ["compose", "run"], ["exec"]) or tokens[0] == "docker-compose" and rest[:1] in (["exec"], ["run"]):
        rest = rest[2:] if rest[0] == "compose" else rest[1:]
        while rest and rest[0].startswith("-") and rest[0] != "--":
            rest = rest[2:] if rest[0] in VALUE_OPTS else rest[1:]
        rest = rest[1:]  # container or service name
        if rest[:1] == ["--"]:
            rest = rest[1:]
        out += simple(rest, depth + 1)
    return out


def commands(line, depth=0):
    """All simple commands of the line, normalized for `command` rules (`^` — start of a simple command); bodies of
    $(…) and `…` — as commands too."""
    parts, subs = split_commands(line)
    out = []
    for part in parts:
        try:
            tokens = shlex.split(part)
        except ValueError:
            tokens = part.split()
        out += simple(tokens, depth)
    if depth <= 3:
        for body in subs:
            out += commands(body, depth + 1)
    return out


def load_rules(project):
    """([(rule, source, module folder)], [what was not parsed]): stops of the core and the project modules; a module
    stops file or the module list not parsed — named in the second list (`decide_items` asks on a commit). The folder of
    the core stops — the framework root (a core `check` path starts there, core/modules.md, «Stops file»)."""
    files, failed = [(DF / "core" / "guard.json", "core", DF)], []
    try:
        sys.path.insert(0, str(DF / "tools" / "modules"))
        from manifest import project_slot_entries
        files += project_slot_entries(project, "guard", strict=True)
    except Exception as e:  # noqa: BLE001 — modules unparsable: core stops remain, the hook does not fail
        fail_open(project, f"project modules not parsed ({type(e).__name__}: {e}) — only core stops")
        failed.append("the project module list (.jdi/modules.json)")
    out = []
    for path, where, mdir in files:
        try:
            out += [(r, where, mdir) for r in json.loads(path.read_text(encoding="utf-8"))["rules"]]
        except (OSError, ValueError, KeyError, TypeError) as e:
            fail_open(project, f"stops file {path} ({where}) not parsed: {type(e).__name__}")
            if where != "core":
                failed.append(f"{path} ({where})")
            continue
    return out, failed


def rules(project):
    """Stops of the core and the project modules: [(rule, source, module folder)] — the folder `check` paths start from."""
    return load_rules(project)[0]


class NotChecked(str):
    """A condition that could not be evaluated: the stop acts as an `ask` marked «NOT CHECKED», without its id."""


CHECKS: dict = {}  # resolved file → its module, once per process


def load_check(spec: str, module_dir) -> object:
    """`<file>.py:<function>` from the module folder → the function. The file resolved (symlinks too) must stay inside
    the resolved folder; imported under a name made of its full path (two modules' `guard_checks.py` do not replace each
    other, a core module of the same name is not shadowed); `sys.path` is not changed. ValueError — a bad form or a path
    outside the folder."""
    import importlib.util  # noqa: PLC0415 — only for a stop with `check`
    rel, sep, name = spec.rpartition(":") if isinstance(spec, str) else ("", "", "")
    if not sep or not rel.endswith(".py") or not name.isidentifier() or os.path.isabs(rel):
        raise ValueError(f"check {spec!r}: expected <file>.py:<function> from the module folder")
    root = Path(module_dir).resolve()
    path = (root / rel).resolve()
    if root not in path.parents:
        raise ValueError(f"check {spec!r}: the file is outside the module folder")
    if path not in CHECKS:
        import hashlib  # noqa: PLC0415
        mod_name = "jdi_guard_check_" + hashlib.sha1(str(path).encode()).hexdigest()[:16]
        spec_obj = importlib.util.spec_from_file_location(mod_name, path)
        if spec_obj is None or spec_obj.loader is None:
            raise ValueError(f"check {spec!r}: not a Python file")
        mod = importlib.util.module_from_spec(spec_obj)
        spec_obj.loader.exec_module(mod)
        CHECKS[path] = mod
    fn = getattr(CHECKS[path], name, None)
    if not callable(fn):
        raise ValueError(f"check {spec!r}: no function {name}")
    return fn


def setting_holds(r, project) -> bool:
    """The stop's `setting`: every field has the given value (`settings.choice`); not an object, a key not in
    `CHOICES`, a value not in its list, a failed read — the stop acts (`fail_open` line)."""
    try:
        sys.path.insert(0, str(DF / "tools" / "modules"))
        import settings  # noqa: PLC0415 — `.jdi/settings.json`'s owner
        cond = r["setting"]
        if not isinstance(cond, dict) or not cond:
            raise ValueError("setting — expected an object")
        for k, v in cond.items():
            if k not in settings.CHOICES or v not in settings.CHOICES[k]:
                raise ValueError(f"setting {k}={v!r} — not in settings.CHOICES")
        return all(settings.choice(project, k) == v for k, v in cond.items())
    except Exception as e:  # noqa: BLE001 — an unparsed condition must not lift the stop
        fail_open(project, f"stop {r.get('id')}: setting not checked ({type(e).__name__}: {e}) — the stop acts")
        return True


def applies(r, agent, project, items, module_dir=None):
    """Conditions of a stop whose regular expression matched: False — it does not act; True — it acts; a string — it
    acts, the text added to the reason (`NotChecked` — the `check` failed: an `ask` without the stop id). `agent` —
    against the subagent name, an empty string in the main session; `shell` — the user's $SHELL; `setting`; `check`."""
    if "agent" in r and not re.search(r["agent"], agent or ""):
        return False
    if isinstance(r.get("shell"), str) and not re.search(r["shell"], Path(os.environ.get("SHELL", "")).name):
        return False  # the stop is for one shell only (the runtime runs commands in the user's $SHELL)
    if "setting" in r and not setting_holds(r, project):
        return False
    if "check" not in r:
        return True
    try:
        got = load_check(r["check"], module_dir or DF)(Path(project), items)
    except Exception as e:  # noqa: BLE001 — a broken check asks, it neither passes silently nor locks the work
        fail_open(project, f"stop {r.get('id')}: check {r.get('check')} failed — {type(e).__name__}: {e}")
        return NotChecked(f"{type(e).__name__}")
    if got is None:
        return False
    if isinstance(got, str) and got.strip():
        return got
    fail_open(project, f"stop {r.get('id')}: check {r.get('check')} returned {got!r}, not None or a text")
    return NotChecked(f"returned {type(got).__name__}")


def framework_copy(path, project):
    """Path inside the framework copy in the project (not a symlink) — True."""
    copy = project / COPY
    try:
        path.relative_to(copy)
    except ValueError:
        return None
    return not copy.is_symlink() and copy.is_dir()


def framework_clone(project):
    """The framework repository the copy came from (`clone` of `.jdi/framework/VERSION`), when the project is not that
    repository and its copy is not a symlink (a maintainer edits the repository from its own project); else None."""
    copy = project / COPY
    if copy.is_symlink():
        return None
    try:
        clone = Path(json.loads((copy / "VERSION").read_text(encoding="utf-8"))["clone"]).resolve()
    except (OSError, ValueError, KeyError, TypeError):
        return None
    root = project.resolve()
    return None if root == clone or clone in root.parents or root in clone.parents else clone


def framework_repo(project):
    """The framework repository of the project's install, either kind: `.jdi/framework` a symlink (`--link`) — the
    folder it resolves to (the hook's `DF` when that is it); a copy — `framework_clone`. None when the project is that
    repository, inside it or holds it (its own session)."""
    copy = Path(project) / COPY
    if not copy.is_symlink():
        return framework_clone(Path(project))
    try:
        target = copy.resolve()
    except OSError:
        return None
    repo = DF if target == DF else target
    root = Path(project).resolve()
    return None if root == repo or repo in root.parents or root in repo.parents else repo


CLONE_WRITE = re.compile(r"(?<![\w-])(?:rm|mv|cp|tee|touch|mkdir|ln|patch|truncate)\b|\b(?:sed|perl)\s+-i|sdk-ref/|"
                         r"\bgit\s+(?:add|commit|checkout|reset|stash|restore|apply|rm|mv|merge|rebase|cherry-pick)\b|[^<>&0-9]>{1,2}\s*[^&\s]")


CLONE_WRITE_REASON = ("A write into the framework repository from another project: the framework is changed only in its own "
                      "repository session; for this project — «Project rules» of `AGENTS.md`, `.jdi/sdk-ref/`, rules-log. "
                      "Confirm only if the user asked for exactly this framework change.")
CLONE_COMMIT_REASON = ("A commit into the framework repository from another project: the diff review is not checked from "
                       "here — commit in the framework's own session.")


def clone_edit(project, items) -> str | None:
    """The reason to ask, or None. A write into the framework repository from another project (a copy install, the
    `clone` of `VERSION`): an edit target inside it, or a command that changes to it (`cd <repository>`) and writes there
    (generators, `sed -i`, `>`, git writes; `install.sh` and reads — not). A commit into it (`commit_targets`) — either
    install kind (`framework_repo`); `cd <repository> && git commit` under `--link` is not seen (`commit_targets`)."""
    clone = framework_clone(project)
    if clone is not None:
        forms = {str(clone), str(clone).replace(str(Path.home()), "~", 1), str(clone).replace(str(Path.home()), "$HOME", 1)}
        for kind, field, subject in items:
            if kind == "Edit" and field == "path":
                path = Path(os.path.normpath(project / os.path.expanduser(subject)))
                if path == clone or clone in path.parents:
                    return CLONE_WRITE_REASON
            elif field == "line":
                for f in forms:
                    for m in re.finditer(r"(?:^|[;&|(]\s*)cd\s+[\"']?" + re.escape(f) + r"(?=[\"'/\s;&|)]|$)", subject):
                        if CLONE_WRITE.search(subject[m.end():]):
                            return CLONE_WRITE_REASON
    lines = [s for k, fld, s in items if k == "Bash" and fld == "line"]
    if not lines or not any(re.search(r"\bcommit\b", s) for s in lines):
        return None  # no commit word — no repository lookup (the hook's hot path)
    repo = framework_repo(project)
    if repo is None:
        return None
    for target in commit_targets(project, lines):
        try:
            if target.resolve() == repo:
                return CLONE_COMMIT_REASON
        except OSError:
            continue
    return None


def redirects(line):
    """Targets of > and >> redirections outside quotes and heredoc bodies; `&1`, `/dev/…`, `$…` (unexpandable) — not targets."""
    line = re.sub(r"\(\([\s\S]*?\)\)", "", line)  # arithmetic (( a > b ))
    line = re.sub(r"(<<-?\s*(['\"]?)([\w.-]+)\2[^\n]*)\n[\s\S]*?^\t*\3$", r"\1", line, flags=re.M)  # heredoc bodies
    out, quote, i = [], None, 0
    while i < len(line):
        c = line[i]
        if quote:
            quote = None if c == quote else quote
        elif c == "\\":
            i += 1
        elif c in "'\"":
            quote = c
        elif c == ">":
            m = re.match(r">>?\|?\s*([^\s;&|<>()]+)", line[i:])
            if m:
                target = m.group(1).strip("'\"")
                if target and not target.startswith(("&", "/dev/", "$")):
                    out.append(target)
                i += len(m.group(0))
                continue
        i += 1
    return out


def written(tokens):
    """Paths a simple command writes via arguments: tee, touch, mkdir, mv, the target of cp and ln (not rm: deletion,
    not an edit; Bash stops catch it); a heredoc body is not arguments."""
    cut = next((k for k, t in enumerate(tokens) if t.startswith("<<")), len(tokens))
    args, skip = [], False
    for t in tokens[1:cut]:
        if skip:
            skip = False
        elif re.match(r"^(?:\d|&)?(?:<|>>?)(.*)$", t):  # redirection: it and its target are not arguments
            skip = t.lstrip("0123456789&<>") == ""
        elif not t.startswith(("-", "$")):
            args.append(t)
    if tokens and tokens[0] in ("tee", "touch", "mkdir", "mv"):
        return args
    if tokens and tokens[0] in ("cp", "ln") and len(args) > 1:
        return args[-1:]
    return []


def link_target(project, word):
    """Where a symlink argument points; not a link or the path cannot be checked (long word, NUL) — None."""
    try:
        path = project / word
        return os.path.realpath(path) if os.path.islink(path) else None
    except (OSError, ValueError):
        return None


SHELL_SCRIPT = re.compile(r"(?:^|[\s;&|(])(?:\S*/)?(?:sh|bash|zsh|dash)(?:\s+-\w+)*\s+-\w*c\w*\s+$|(?:^|[\s;&|(])eval\s+$")
HEREDOC_SHELL = re.compile(r"(?:^|[\s;&|(])(?:\S*/)?(?:sh|bash|zsh|dash)\b[^|;&\n]*$")
SEPARATOR = re.compile(r"[;&|()\n]")


def line_text(line, depth=0):
    """The line for `line` rules: a here-document body and a quoted argument with a separator (`;&|()`, newline) are
    blanked — a check named in a grep pattern or a heredoc is not a command. Kept: a heredoc fed to a shell, the script
    of `sh -c` / `eval`, `$(…)` (also inside double quotes)."""
    if depth > 3:
        return line
    line = re.sub(r"^([^\n]*?)(<<-?\s*(['\"]?)([\w.-]+)\3[^\n]*)\n[\s\S]*?^\t*\4$",
                  lambda m: m.group(0) if HEREDOC_SHELL.search(m.group(1)) else m.group(1) + m.group(2), line, flags=re.M)
    out, i, n = [], 0, len(line)
    while i < n:
        c = line[i]
        if c == "\\":
            out.append(line[i:i + 2])
            i += 2
        elif c == "$" and line[i + 1:i + 2] == "(":
            end = closing(line, i)
            out.append("$(" + line_text(line[i + 2:end], depth + 1) + ")")
            i = end + 1
        elif c in "'\"":
            j, subs = i + 1, []
            while j < n and line[j] != c:
                if c == '"' and line[j] == "\\":
                    j += 1
                elif c == '"' and line[j] == "$" and line[j + 1:j + 2] == "(":
                    end = closing(line, j)
                    subs.append("$(" + line_text(line[j + 2:end], depth + 1) + ")")
                    j = end
                j += 1
            inner = line[i + 1:j]
            if SEPARATOR.search(inner) and not SHELL_SCRIPT.search("".join(out[-20:])):
                inner = "".join(subs)
            out.append(c + inner + c)
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def bash_subjects(cmd, project):
    """Shell command → stop subjects: the line for `line` rules (`line_text`), each simple command (Bash) and each write
    target (Edit)."""
    out, targets = [("Bash", "line", line_text(cmd))], redirects(cmd)
    for c in commands(cmd):
        try:
            tokens = shlex.split(c)
        except ValueError:
            tokens = c.split()
        links = [x for x in (link_target(project, t) for t in tokens[1:]) if x]
        out.append(("Bash", "command", " ".join([c] + links)))
        targets += written(tokens)
    for target in targets:  # `write` rules: what the shell command writes (redirect outside quotes, tee, cp, mv …)
        rel = os.path.normpath(target).removeprefix("./")
        try:
            rel = Path(os.path.normpath(project / target)).relative_to(project).as_posix()
        except ValueError:
            pass
        out.append(("Bash", "write", rel))
    for target in targets:
        path = Path(os.path.normpath(project / target))
        try:
            out.append(("Edit", "path", path.relative_to(project).as_posix()))
        except ValueError:
            out.append(("Edit", "path", path.as_posix()))
    return out


def patch_paths(text):
    """Paths from patch text (unified diff or the «*** Update File:» format)."""
    return PATCH_PATHS.findall(text) if isinstance(text, str) else []


def edit_subjects(raw, project):
    """Edit paths → [("Edit", "path", path from the project root or absolute outside it)]; no «..», not via resolve
    (a symlinked copy stays visible)."""
    out = []
    for v in raw:
        if not isinstance(v, str) or not v or v == "/dev/null":
            continue
        path = Path(os.path.normpath(Path(v) if os.path.isabs(v) else project / v))
        try:
            out.append(("Edit", "path", path.relative_to(project).as_posix()))
        except ValueError:
            out.append(("Edit", "path", path.as_posix()))
    return out


def patch_texts(patch) -> dict:
    """Patch text → {path: its added lines («+» without the mark), one per line}: unified diff (`+++ b/<path>` right
    after `--- `) and the «*** Add/Update File:» format; a deleted file and removed lines — nothing."""
    out: dict = {}
    if not isinstance(patch, str):
        return out
    current, prev = None, ""
    for line in patch.splitlines():
        m = PATCH_PATHS.match(line)
        if m and line.startswith("--- "):
            m = None  # the old side of a unified diff: the path comes with the `+++` line after it
        elif m and line.startswith("+++ ") and not prev.startswith("--- "):
            m = None  # an added line «++ …» inside a hunk, not a file header
        if m:
            deleted = m.group(1) == "/dev/null" or line.startswith("*** Delete File: ")
            current = None if deleted else m.group(1)
        elif current is not None and line.startswith("+"):
            out.setdefault(current, []).append(line[1:])
        prev = line
    return {p: "\n".join(lines) for p, lines in out.items()}


def text_subjects(texts, project) -> list:
    """{path: text an edit writes} → [("Edit", "text", "<path from the project root or absolute>\n<text>")] — for a stop
    `check` only (no stop has a regular expression over them); a non-text value — skipped."""
    out = []
    for path, text in (texts.items() if isinstance(texts, dict) else ()):
        if isinstance(text, str) and text:
            out += [("Edit", "text", f"{p}\n{text}") for _, _, p in edit_subjects([path], project)]
    return out


def file_heredoc_head(cmd):
    """`cat > file <<EOF … EOF` (also `>>`, the redirect after the marker) — without the body: it is text written to a
    file, not a read; a heredoc fed to anything else (an interpreter, a pipe) stays whole. `cmd` — a simple command as
    the stops get it (tokens, the body after the marker)."""
    try:
        t = shlex.split(cmd)
    except ValueError:
        return cmd
    at = next((k for k, x in enumerate(t) if x.startswith("<<")), None)
    if not t or t[0] != "cat" or at is None:
        return cmd
    head = t[:at + 1]
    if t[at + 1:at + 2] in ([">"], [">>"]):
        head += t[at + 1:at + 3]
    if not any(x in (">", ">>") or re.match(r">>?[^&>]", x) for x in head[1:]):
        return cmd
    return shlex.join(head)


def rule_hit(r, kind, field, subject):
    """A stop's regular expression on one subject (`re.error` — to the caller); `file_heredoc_text` — without the body."""
    if r.get("file_heredoc_text") is True and kind == "Bash" and field == "command":
        subject = file_heredoc_head(subject)
    return re.search(r[field], subject, re.I)


AUTONOMY_ASK = ["network-upload", "db-volume"]  # irreversible or data leaving — asked even with permissions full


def autonomy(project) -> dict:
    """`.jdi/settings.json` «autonomy»: permissions «full» — an `ask` stop passes unless its id is in «ask» (default
    AUTONOMY_ASK); questions «recommended» — project questions decided by their recommendation (role-chain.md,
    «Autonomy»). Missing or broken — both «ask»."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
    import settings  # noqa: PLC0415 — `.jdi/settings.json`'s owner
    v = settings.get(project, "autonomy")
    v = {"permissions": "full"} if v == "full" else v if isinstance(v, dict) else {}
    ask = v.get("ask") if isinstance(v.get("ask"), list) else AUTONOMY_ASK
    return {"permissions": "full" if v.get("permissions") == "full" else "ask",
            "ask": [x for x in ask if isinstance(x, str)],
            "questions": "recommended" if v.get("questions") == "recommended" else "ask"}


GIT_ENV = re.compile(r"^(GIT_DIR|GIT_WORK_TREE)=(.*)$", re.S)


def git_env(tokens, depth=0):
    """`GIT_DIR` / `GIT_WORK_TREE` of a command's prefix → {name: value}: assignment words before the program word (also
    after `env` and its options; other wrappers skipped), arguments of `export`; a shell `-c` script and `eval` — the
    prefixes of their parts, recursively. Words after the program word (a commit message) never count."""
    env, i = {}, 0
    while i < len(tokens):
        m = GIT_ENV.match(tokens[i])
        if m:
            env[m[1]] = m[2]
        if m or tokens[i] in KEYWORDS or re.match(r"^\w+=", tokens[i]):
            i += 1
            continue
        name = os.path.basename(tokens[i])
        if name not in WRAPPER_VALUES:
            break
        i += 1
        while i < len(tokens) and (tokens[i].startswith("-") or name == "env" and re.match(r"^\w+=", tokens[i])):
            m = GIT_ENV.match(tokens[i]) if name == "env" else None
            if m:
                env[m[1]] = m[2]
            i += 2 if tokens[i] in WRAPPER_VALUES[name] else 1
        i += name == "timeout" and i < len(tokens)  # duration
    prog = tokens[i:]
    name = os.path.basename(prog[0]) if prog else ""
    flag = next((k for k, t in enumerate(prog[1:-1], 1) if re.match(r"^-\w*c\w*$", t)), None)
    script = " ".join(prog[1:]) if name == "eval" else prog[flag + 1] if name in SHELLS and flag else None
    if name == "export":
        env.update(m.groups() for m in map(GIT_ENV.match, prog[1:]) if m)
    elif script is not None and depth < 3:
        for part in split_commands(script)[0]:
            try:
                inner = shlex.split(part)
            except ValueError:
                inner = part.split()
            env.update(git_env(inner, depth + 1))
    return env


def unknown_value(v):
    """A `GIT_DIR` / `GIT_WORK_TREE` value with a substitution (`$`, a backtick, `~`): its directory is unknown before
    the shell runs — the gate counts it as possibly the framework repository (errs to a deny)."""
    return bool(v) and bool(re.search(r"[$`~]", v))


def git_repos(project, seg, env):
    """Repositories of one `git … commit` (words `seg`) with the inherited `env`: `-C` moves the directory (cumulative);
    `--git-dir` (else `GIT_DIR`) names the repository — `<dir>/.git` → `<dir>`, relative — from the final directory;
    without it — the nearest folder up from the directory with `.git` (none — the directory itself); `--work-tree` (else
    `GIT_WORK_TREE`) — counted too; a value with a substitution (`unknown_value`) — the framework repository too."""
    cwd, git_dir, work = Path(project), env.get("GIT_DIR"), env.get("GIT_WORK_TREE")
    for j, x in enumerate(seg[1:], 1):
        if x == "commit":
            break
        nxt = seg[j + 1] if j + 1 < len(seg) else None
        if x == "-C" and nxt is not None:
            cwd = cwd / os.path.expanduser(nxt)
        elif x == "--git-dir" and nxt is not None or x.startswith("--git-dir="):
            git_dir = nxt if x == "--git-dir" else x.split("=", 1)[1]
        elif x == "--work-tree" and nxt is not None or x.startswith("--work-tree="):
            work = nxt if x == "--work-tree" else x.split("=", 1)[1]
    if git_dir:
        repo = cwd / os.path.expanduser(git_dir)
        repo = repo.parent if repo.name == ".git" else repo
    else:
        here = cwd.resolve()
        repo = next((d for d in (here, *here.parents) if (d / ".git").exists()), cwd)
    return [repo] + ([cwd / os.path.expanduser(work)] if work else []) + ([DF] if unknown_value(git_dir) or unknown_value(work) else [])


def line_repos(project, line, env, depth=0):
    """Repositories the `git … commit` commands of one line commit into: parts of `split_commands`, each through
    `simple` (`sh -c`, `eval`, wrappers), bodies of `$(…)` — recursively; a part of only assignments (`export GIT_DIR=…`,
    `GIT_DIR=…`) carries them to the following parts (counted even unexported — the gate errs to a deny)."""
    parts, subs = split_commands(line)
    env, out = dict(env), []
    for part in parts:
        try:
            tokens = shlex.split(part)
        except ValueError:
            tokens = part.split()
        if tokens and all(t == "export" or re.match(r"^\w+=", t) for t in tokens):
            env.update(git_env(tokens))
            continue
        own = {**env, **git_env(tokens)}
        for cmd in simple(tokens, depth):
            try:
                seg = shlex.split(cmd)
            except ValueError:
                continue
            if seg and seg[0] == "git" and "commit" in seg:
                out += git_repos(project, seg, own)
    if depth <= 3:
        for body in subs:
            out += line_repos(project, body, env, depth + 1)
    return out


def commit_targets(project, lines):
    """The repositories the `git … commit` commands of the lines commit into (`line_repos`, `git_repos`): `-C`,
    `--git-dir`, `--work-tree`, the `GIT_DIR` / `GIT_WORK_TREE` prefixes; `cd dir && git commit` (not parsed) — the
    session's repository. No commit command — `[project]`. No subprocesses."""
    out = [r for line in lines for r in line_repos(project, line, {})]
    return out or [Path(project)]


HOOK_SECONDS = 40  # the git calls of one decision together (leak check, stop `check`s): under the runtime's hook limit
DEADLINE = None  # monotonic time they end by — set by `decide_items`; a condition's tool takes it (`leaks`, `reviewed`)


def decide_items(project, agent, items):
    """(decision, reason) or None: subjects [(stop kind, rule field, string)] against the project stops; with autonomy
    permissions «full» an `ask` of a stop not in its «ask» list is dropped (own checks — a leak, a framework write, a
    «NOT CHECKED» question — carry no id and stay). The external calls of the decision share HOOK_SECONDS (`DEADLINE`):
    past it each one fails at once — the stop asks «NOT CHECKED» before the runtime drops the hook unanswered."""
    global DEADLINE
    DEADLINE = time.monotonic() + HOOK_SECONDS
    found = []
    if any(kind == "Edit" and field == "path" and framework_copy(Path(os.path.normpath(project / subject)), project)
           for kind, field, subject in items):
        found.append(("deny", "The framework copy in the project (.jdi/framework) is derived and not edited from the project: "
                              "a project rule — «Project rules» of `AGENTS.md`, a project SDK reference — `.jdi/sdk-ref/`, a framework gap — "
                              "a line in the task rules-log and a word to the user (core/principles.md, «Gaps and disputes»)."))
    for kind, field, subject in items:  # a commit — its staged files and message scanned for secrets and personal data
        if kind == "Bash" and field == "line":
            try:
                sys.path.insert(0, str(DF / "tools" / "guard"))
                import leaks  # noqa: PLC0415
                leaks.DEADLINE = DEADLINE
                leak = leaks.commit_check(Path(project), subject, session_cwd(items))
            except Exception as e:  # noqa: BLE001 — a failed scan asks: neither a silent pass nor a lock
                fail_open(project, f"leak check before a commit: {type(e).__name__}: {e}")
                leak = ("ask", f"leak check: NOT CHECKED — {type(e).__name__}. Secrets and personal data in what this "
                               "command commits were not checked: look at the diff before the «yes».")
            if leak:
                found.append(leak)
            break
    reason = clone_edit(project, items)
    if reason:
        found.append(("ask", reason))
    loaded, failed = load_rules(project)
    for r, where, mdir in loaded:
        for kind, field, subject in items:
            if r.get("tool") != kind or not isinstance(r.get(field), str) or r.get("decision") not in ("ask", "deny"):
                continue
            try:
                hit = rule_hit(r, kind, field, subject)
            except re.error as e:
                fail_open(project, f"stop {r.get('id')} ({where}): regular expression not parsed — {e}")
                continue
            if hit:
                res = applies(r, agent, project, items, mdir)
                tag = f"{en('guard.stop')} {r.get('id')}, {where}]"
                if isinstance(res, NotChecked):
                    found.append(("ask", f"{r.get('reason', '')} NOT CHECKED — {res}. {tag}"))
                elif res:
                    extra = f" {res}" if isinstance(res, str) else ""
                    found.append((r["decision"], f"{r.get('reason', '')}{extra} {tag}", r.get("id")))
                    if failed and r.get("id") == "git-commit" and where == "core":
                        found.append(("ask", f"Stops of {'; '.join(failed)} NOT CHECKED — not parsed: a module's commit "
                                             "stops did not run, check the commit yourself before the «yes»."))
                break
    auto = autonomy(project)
    if auto["permissions"] == "full":
        found = [f for f in found if f[0] == "deny" or len(f) < 3 or f[2] in auto["ask"]]
    if not found:
        return None
    decision = "deny" if any(f[0] == "deny" for f in found) else "ask"
    return decision, " ".join(f[1] for f in found if f[0] == decision)


NOT_REGEX = {"id", "tool", "decision", "reason", "check"}  # stop fields that are not regular expressions


def selftest(project) -> list[str]:
    """Whether the stops check now, nothing written to `.jdi/guard.log` or `stops.jsonl`: a harmless commit command and
    an edit path through the same evaluation as `decide` (stops loaded, the leak scan of what is staged, the conditions
    of the stops that match), every regular expression of every stop compiled (a stop scoped to an agent, a shell or
    another tool is not reached by one call). Returns the causes it would log now; [] — the stops check
    (`tools/health/health.py`, `guard-fail-open`: past lines of the log alone are not a breakage). Not replayed: the
    runtime hook's input of one call."""
    global fail_open
    causes, real = [], fail_open
    fail_open = lambda _project, what: causes.append(what)  # noqa: E731 — collect instead of logging
    try:
        project = Path(project)
        items = request_items({"bash": "git commit -m selftest", "edit": ["README.md"]}, project)
        decide_items(project, None, items)
        for r, where, _dir in rules(project):
            for k, v in r.items():
                if k not in NOT_REGEX and isinstance(v, str):
                    try:
                        re.compile(v)
                    except re.error as e:
                        causes.append(f"stop {r.get('id')} ({where}): regular expression not parsed — {e}")
    except Exception as e:  # noqa: BLE001 — the same failure `decide` would log
        causes.append(f"{type(e).__name__}: {e}")
    finally:
        fail_open = real
    return causes


def cwd_subject(cwd) -> list:
    """The folder a shell line runs in (the runtime's `cwd`) as a subject `("Bash", "cwd", <path>)`: no stop matches it,
    a `check` and the leak check before a commit resolve the line's `git add` paths from it (`session_cwd`)."""
    return [("Bash", "cwd", cwd)] if isinstance(cwd, str) and cwd else []


def session_cwd(items):
    """The `cwd` subject of the items, or None — unknown: the line is taken as run in the project root."""
    return next((s for kind, field, s in items if kind == "Bash" and field == "cwd"), None)


def request_items(data, project):
    """`decide` input → stop subjects."""
    items = []
    if isinstance(data.get("bash"), str):
        items += bash_subjects(data["bash"], project) + cwd_subject(data.get("cwd"))
    edit = data.get("edit")
    raw = [edit] if isinstance(edit, str) else edit if isinstance(edit, list) else []
    raw += patch_paths(data.get("patch"))
    items += edit_subjects(raw, project)
    items += text_subjects(data.get("text"), project) + text_subjects(patch_texts(data.get("patch")), project)
    if isinstance(data.get("sql"), str):
        items.append(("Sql", "query", data["sql"]))
    if isinstance(data.get("tool"), str):
        items.append(("Tool", "name", data["tool"]))
    return items


def main():
    if sys.argv[1:2] == ["autonomy"]:  # for rules and installers: the project's autonomy, one line each
        a = autonomy(Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd())
        print(f"permissions: {a['permissions']}" + (f" (still asked: {', '.join(a['ask']) or 'none'})" if a["permissions"] == "full" else ""))
        print(f"questions: {a['questions']}")
        return 0
    if sys.argv[1:] != ["decide"]:
        print(__doc__)
        return 2
    result, data = None, None
    try:
        data = json.loads(sys.stdin.read(), strict=False)
        if isinstance(data, dict):
            project = Path(data.get("project") or os.getcwd())
            agent = data.get("agent") if isinstance(data.get("agent"), str) else None
            items = request_items(data, project)
            result = decide_items(project, agent, items) if items else None
            record(project, agent, data.get("tool") if isinstance(data.get("tool"), str) else
                   "Bash" if "bash" in data else "Edit" if data.get("edit") or data.get("patch") else "Sql", result)
    except Exception as e:  # noqa: BLE001 — an evaluation failure must not stop work
        result = None
        fail_open(data.get("project") if isinstance(data, dict) else None, f"{type(e).__name__}: {e}")
    print(json.dumps({"decision": result[0], "reason": result[1]} if result else {}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
