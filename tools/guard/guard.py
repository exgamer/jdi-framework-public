#!/usr/bin/env python3
"""Stops before action — shared evaluation for runtime modules (core/contract.md, «Stops before action»; file format —
core/modules.md, «Stops file»). A runtime turns a call of its tool into stop subjects (shell command, edit path, patch
text, SQL) and gets a decision; runtime hooks and plugins are thin wrappers over this.

  guard.py decide   — stdin: {"project": <root>, "agent": <subagent name or null>, "bash": <command>,
                      "edit": [<path>, …], "patch": <patch text>, "sql": <query>} (any of the fields);
                      stdout: {"decision": "ask"|"deny", "reason": "… [stop <id>, <where>]"} or {} — no stop
  guard.py autonomy [<project>] — `.jdi/settings.json` «autonomy»: «permissions: full|ask» (full — `ask` stops pass except
                      the «ask» list, default network-upload, db-volume; a runtime also skips its own prompt) and
                      «questions: recommended|ask» (role-chain.md, «Autonomy»)

Stops — core/guard.json and the guard slot of all project modules and their chains (tools/modules/manifest.py: list
.jdi/modules.json, no list — by detect). Own check, not from data: an edit inside <project>/.jdi/framework when it is
a copy, not a symlink (maintain/rules-editing.md, «Where the framework is edited»), — deny. A stop with an `agent`
field — only for a subagent with a matching name; a `line` rule — over the whole command line (`line_text`: heredoc bodies and
quoted arguments with a separator blanked); a write by a command (`>`, `>>`) is also checked by `Edit` stops on
the target path outside quotes and heredoc bodies (also tee, touch, mkdir, mv, the target of cp and ln; not inside
sh -c); an argument that is a symlink: the path it points to is appended to the command for the rules. A rule with
`file_heredoc_text` — the body of `cat > file <<EOF` is not in its `command` (text written, not read).
Own errors do not block work: input, manifest, stops file or regular expression not parsed — {} (exit 0) and one
warning line on stderr and in `<project>/.jdi/guard.log` (`fail_open`): the stops did not check this call.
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


def simple(tokens, depth=0):
    """Words of a simple command → [normalized line, …]: without wrappers, name without path; sh -c '…', eval and a
    command in a container (docker exec, docker compose exec|run, kubectl exec) — also as separate commands."""
    while tokens:
        t = tokens[0]
        if t in ("{", "}", "!", "then", "do", "else", "if", "elif", "while", "until", "done", "fi") or re.match(r"^\w+=", t):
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


def rules(project):
    """Stops of the core and the project modules: [(rule, source)]."""
    files = [(DF / "core" / "guard.json", "core")]
    try:
        sys.path.insert(0, str(DF / "tools" / "modules"))
        from manifest import chain, manifests, project_modules
        allm = manifests()
        names, _ = project_modules(project, allm)
        seen = []
        for n in names:
            for c in chain(n, allm) if n in allm else []:
                if c not in seen:
                    seen.append(c)
        files += [(allm[n]["_dir"] / allm[n]["slots"]["guard"], n) for n in seen if "guard" in allm[n].get("slots", {})]
    except Exception as e:  # noqa: BLE001 — modules unparsable: core stops remain, the hook does not fail
        fail_open(project, f"project modules not parsed ({type(e).__name__}: {e}) — only core stops")
    out = []
    for path, where in files:
        try:
            out += [(r, where) for r in json.loads(path.read_text(encoding="utf-8"))["rules"]]
        except (OSError, ValueError, KeyError, TypeError) as e:
            fail_open(project, f"stops file {path} ({where}) not parsed: {type(e).__name__}")
            continue
    return out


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


CLONE_WRITE = re.compile(r"(?<![\w-])(?:rm|mv|cp|tee|touch|mkdir|ln|patch|truncate)\b|\b(?:sed|perl)\s+-i|sdk-ref/|"
                         r"\bgit\s+(?:add|commit|checkout|reset|stash|restore|apply|rm|mv|merge|rebase|cherry-pick)\b|[^<>&0-9]>{1,2}\s*[^&\s]")


def clone_edit(project, items) -> bool:
    """A write into the framework repository from another project: an edit target inside it, or a command that changes
    to it (`cd <repository>`) and writes there (generators, `sed -i`, `>`, git writes; `install.sh` and reads — not)."""
    clone = framework_clone(project)
    if clone is None:
        return False
    forms = {str(clone), str(clone).replace(str(Path.home()), "~", 1), str(clone).replace(str(Path.home()), "$HOME", 1)}
    for kind, field, subject in items:
        if kind == "Edit":
            path = Path(os.path.normpath(project / os.path.expanduser(subject)))
            if path == clone or clone in path.parents:
                return True
        elif field == "line":
            for f in forms:
                for m in re.finditer(r"(?:^|[;&|(]\s*)cd\s+[\"']?" + re.escape(f) + r"(?=[\"'/\s;&|)]|$)", subject):
                    if CLONE_WRITE.search(subject[m.end():]):
                        return True
    return False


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


def workshop_commit(project, f):
    """A commit question in the framework repository itself (its own session; installed copies have no `maintain/`)
    gets the diff review status of the batch (`maintain/tools/check/reviewed.py`): the user sees whether it was
    reviewed before saying «yes» (Claude Code shows the reason; the opencode prompt — only stop ids)."""
    tool = DF / "maintain" / "tools" / "check" / "reviewed.py"
    if len(f) < 3 or f[2] != "git-commit" or not tool.is_file() or Path(project).resolve() != DF:
        return f
    try:
        sys.path.insert(0, str(tool.parent))
        from reviewed import status
        line = status(DF)
    except Exception as e:  # noqa: BLE001 — the status must not stop the question
        fail_open(project, f"diff review status: {type(e).__name__}: {e}")
        return f
    return (f[0], f"{f[1]} {line}." if line else f[1], f[2])


def decide_items(project, agent, items):
    """(decision, reason) or None: subjects [(stop kind, rule field, string)] against the project stops; with autonomy
    permissions «full» an `ask` of a stop not in its «ask» list is dropped (own checks — a leak, a framework write — stay)."""
    found = []
    if any(kind == "Edit" and framework_copy(Path(os.path.normpath(project / subject)), project)
           for kind, _, subject in items):
        found.append(("deny", "The framework copy in the project (.jdi/framework) is derived and not edited from the project: "
                              "a project rule — «Project rules» of `AGENTS.md`, a project SDK reference — `.jdi/sdk-ref/`, a framework gap — "
                              "a line in the task rules-log and a word to the user (core/principles.md, «Gaps and disputes»)."))
    for kind, field, subject in items:  # a commit — its staged files and message scanned for secrets and personal data
        if kind == "Bash" and field == "line":
            try:
                sys.path.insert(0, str(DF / "tools" / "guard"))
                from leaks import commit_check
                leak = commit_check(Path(project), subject)
            except Exception as e:  # noqa: BLE001 — the scanner failing must not stop the work
                fail_open(project, f"leak check before a commit: {type(e).__name__}: {e}")
                leak = None
            if leak:
                found.append(leak)
            break
    if clone_edit(project, items):
        found.append(("ask", "A write into the framework repository from another project: the framework is changed only in "
                             "its own repository session; for this project — «Project rules» of `AGENTS.md`, `.jdi/sdk-ref/`, rules-log. "
                             "Confirm only if the user asked for exactly this framework change."))
    for r, where in rules(project):
        if "agent" in r and not (agent and re.search(r["agent"], agent)):
            continue
        if isinstance(r.get("shell"), str) and not re.search(r["shell"], Path(os.environ.get("SHELL", "")).name):
            continue  # the stop is for one shell only (the runtime runs commands in the user's $SHELL)
        for kind, field, subject in items:
            if r.get("tool") != kind or not isinstance(r.get(field), str) or r.get("decision") not in ("ask", "deny"):
                continue
            try:
                hit = rule_hit(r, kind, field, subject)
            except re.error as e:
                fail_open(project, f"stop {r.get('id')} ({where}): regular expression not parsed — {e}")
                continue
            if hit:
                found.append((r["decision"], f"{r.get('reason', '')} {en('guard.stop')} {r.get('id')}, {where}]", r.get("id")))
                break
    found = [workshop_commit(project, f) for f in found]
    auto = autonomy(project)
    if auto["permissions"] == "full":
        found = [f for f in found if f[0] == "deny" or len(f) < 3 or f[2] in auto["ask"]]
    if not found:
        return None
    decision = "deny" if any(f[0] == "deny" for f in found) else "ask"
    return decision, " ".join(f[1] for f in found if f[0] == decision)


NOT_REGEX = {"id", "tool", "decision", "reason"}  # stop fields that are not regular expressions


def selftest(project) -> list[str]:
    """Whether the stops check now, nothing written to `.jdi/guard.log` or `stops.jsonl`: a harmless commit command and
    an edit path through the same evaluation as `decide` (stops loaded, the leak scan of what is staged, the diff review
    status in the framework repository), every regular expression of every stop compiled (a stop scoped to an agent, a
    shell or another tool is not reached by one call). Returns the causes it would log now; [] — the stops check
    (`tools/health/health.py`, `guard-fail-open`: past lines of the log alone are not a breakage). Not replayed: the
    runtime hook's input of one call."""
    global fail_open
    causes, real = [], fail_open
    fail_open = lambda _project, what: causes.append(what)  # noqa: E731 — collect instead of logging
    try:
        project = Path(project)
        items = request_items({"bash": "git commit -m selftest", "edit": ["README.md"]}, project)
        decide_items(project, None, items)
        workshop_commit(project, ("ask", "", "git-commit"))
        for r, where in rules(project):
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


def request_items(data, project):
    """`decide` input → stop subjects."""
    items = []
    if isinstance(data.get("bash"), str):
        items += bash_subjects(data["bash"], project)
    edit = data.get("edit")
    raw = [edit] if isinstance(edit, str) else edit if isinstance(edit, list) else []
    raw += patch_paths(data.get("patch"))
    items += edit_subjects(raw, project)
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
