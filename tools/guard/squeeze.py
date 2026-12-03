#!/usr/bin/env python3
"""Long tool output → a short summary plus the full log on disk, for a small model window (`approaches/process/models.md`,
«Compact orchestrator»). Deterministic, no model call.

  squeeze.py text --command CMD [--log FILE] [--lines N] [--exit CODE]
                    — stdin: the full output; stdout: the output unchanged (≤ N lines) or the summary; the full output
                      is written to FILE (default: `.jdi/tmp/logs/<n>.log` of the current directory)
  squeeze.py hook --project P [--agent A] [--task K]
                    — for runtime plugins: stdin {"command", "output", "exit"}; stdout {"output": <summary>} or {} —
                      leave the output as it is (card gate off, short output, any own error)

Card gate (`hook`): the model of the agent (`jdi-<role>--<model>` — that model; `jdi-<role>` — the config model of the
role; another agent or none — the session model `default`): card field `squeeze` — `on`, `off` or a line count N (every
long output, own threshold); no field — every output over LINES when the card window is under the compact threshold
(`models.py` COMPACT_WINDOW), else — and with no model config or no card — the large-window mode: a log (tests, linters,
builds, installs — by the command or by log-shaped or repeated lines) over WIDE lines → summary; content (files, diffs,
history, query results, JSON, grep matches) — never; unrecognized output over HUGE lines — head and tail with the cut
named and the log path; else unchanged.
Log: `.jdi/tmp/tasks/<key>/logs/<n>.log` (`workdir.task_tmp`: never committed; a key with other than letters, digits,
`_`, `.`, `-` — no log, the output unchanged) — key from `--task`, else the only unfinished task mark of
`tools/resume/resume.py` whose `{TASKS}/<key>/` exists; else `.jdi/tmp/logs/<n>.log`. A framework log folder keeps
the last KEEP_LOGS `<n>.log` (the oldest by number go; regular files of that name only; a symlinked folder on the way —
the log is written, nothing removed); a new log never overwrites one (the next number); the `--log FILE` folder is never
cleaned. The rest of `.jdi/tmp` — `tools/machine/machine.py` `tmp_trim`.
Summary by kind (command, then content): go test, phpunit/pest, pytest — counts, each failed test with its file:line
lines; linters — count per rule and the first findings; grep — count per file and the first matches; build and other —
head, tail. Error lines (error, fail, panic, exception, traceback, fatal) are kept, repeats collapsed «(×N)», with the
failed tests and findings up to KEPT lines, the rest — a count (the summary does not grow with the output); grep
matches are content, linter findings (`file:line: …`) are counted per rule, not errors. The summary ends with the log path and the total line count. The exit code is not
changed: `hook` returns only the text, `--exit` only adds the line «exit: N».
Output the runtime already cut (`squeeze(..., cut_at=N)`: the runtime module knows its limit, Claude Code — `hooks.py
posttool`) — the summary and the log start with the line «cut by the runtime at N characters»: counts are of the head only,
a failure may be in the lost tail, the result — from a run with output to a file and its exit code. Where nothing is
squeezed (gate off, short output, content, a bad task key) the text stays as it is under the line «cut by the runtime at N
characters: the text below is only the head» (`runtime_cut_content`): `squeeze` with `cut_at` never returns None.
Exit: 0; 2 — bad arguments.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
LINES = 80  # output up to this many lines stays unchanged (small window: every long output is squeezed)
WIDE = 150  # a large window: only a log (tests, linters, builds, installs) longer than this is squeezed
HUGE = 1000  # a large window: unrecognized output longer than this — head and tail kept, the middle cut, the path given
HEAD, TAIL = 200, 50  # lines kept around the cut
FIRST = 20  # findings, matches, head and tail lines in a summary
KEPT = 30  # failed-test and error lines in a summary (with the findings): the summary does not grow with the output
KEEP_LOGS = 20  # `<n>.log` a framework log folder keeps
LOG_NAME = re.compile(r"[0-9]+\.log")
NO_TASK_LOGS = Path(".jdi") / "tmp" / "logs"  # logs without a task, project-relative
ERROR = re.compile(r"(?i)\b(?:error|errors|fail|failed|failure|failures|panic|exception|traceback|fatal)\b|^--- FAIL")
FILE_LINE = re.compile(r"[\w./@-]+\.\w{1,5}:\d+")
GO_TEST = re.compile(r"\bgo\s+test\b|\bgotestsum\b")
PHPUNIT = re.compile(r"\b(?:phpunit|pest|artisan\s+test|paratest)\b")
PYTEST = re.compile(r"\b(?:pytest|py\.test)\b")
LINTER = re.compile(r"\b(?:golangci-lint|go\s+vet|staticcheck|phpstan|psalm|phpcs|eslint|ruff|flake8|pylint|mypy|lint\.py|"
                    r"greps\.py|deptrac|rector)\b")
GREP = re.compile(r"^\s*(?:grep|egrep|fgrep|rg|ag|git\s+grep)\b")
RULE = re.compile(r"\((\w[\w./-]*)\)\s*$|\[(\w[\w./-]*)\]\s*$")
TESTIFY = re.compile(r"^\s+(?:Error Trace|Error|Messages|expected|actual|Diff|[-+]{3} (?:Expected|Actual)|[-+]\s)", re.I)
LINT_LINE = re.compile(r"^\s*([\w./@-]+\.\w{1,5}):(\d+)(?::\d+)?:?\s")


# content the agent reads as such — never squeezed on a large window: files, diffs, history, data
CONTENT_CMD = re.compile(r"(?:^|[;&|(]\s*)(?:cat|bat|less|more|head|tail|sed|awk|nl|jq|yq|curl|wget|psql|mysql|sqlite3|"
                         r"git\s+(?:diff|show|log|blame|cat-file|grep|ls-files|status)|grep|egrep|fgrep|rg|ag|find|ls|tree|du|"
                         r"printenv|pip3?\s+(?:freeze|list|show)|composer\s+(?:show|outdated)|npm\s+(?:ls|outdated)|"
                         r"go\s+list)\b")
CONTENT_TEXT = re.compile(r"^(?:diff --git |@@ -\d|commit [0-9a-f]{7,40}\b|\(\d+ rows?\)$|\s*-+\+-[-+]*$)", re.M)
# a log by the command: builds, installs, deploys, the framework's own runs
BUILD_CMD = re.compile(r"(?:^|[;&|(]\s*)(?:\w+=\S*\s+)*(?:(?:sudo|nice(?:\s+-n\s+\d+)?|time)\s+)*(?:"
                       r"go\s+(?:build|vet|mod\s+(?:download|tidy)|get|install|generate)\b|make\b(?!\s+-n)|"
                       r"(?:npm|pnpm|yarn|bun)\s+(?:ci|install|i|add|run\s+build|build)\b|composer(?:\.phar)?\s+(?:install|update|require)\b|"
                       r"pip3?\s+install\b|uv\s+(?:sync|pip\s+install|add)\b|poetry\s+(?:install|add)\b|cargo\s+(?:build|install)\b|"
                       r"mvn\b|gradle\b|docker(?:\s+compose|-compose)?\s+(?:build|up|pull|push)\b|kubectl\s+(?:apply|rollout)\b|"
                       r"(?:python3?\s+)?\S*(?:selfcheck|lint)\.py\b|terraform\s+(?:plan|apply|init)\b|ansible-playbook\b)")
LOG_LINE = re.compile(r"^\s*(?:\[?\d{4}-\d{2}-\d{2}[ T]\d|\[?(?:INFO|WARN(?:ING)?|ERROR|DEBUG|TRACE|FATAL|NOTICE)\b|#\d+ \[|"
                      r"[\w./@-]+\.\w{1,5}:\d+(?::\d+)?:\s|npm (?:WARN|ERR!|notice)|-\s+(?:Installing|Downloading|Updating|"
                      r"Removing)\b|(?:Step|Downloading|Pulling|Building|Compiling|Installing|Collecting|Resolving)\b)|"
                      r"\b\d{1,3}%(?:\s|\||$)", re.I)


def is_content(command: str, text: str) -> bool:
    """Files, diffs, history, query results, JSON — the agent needs the text itself."""
    head = text.lstrip()[:1]
    return bool(CONTENT_CMD.search(command) or CONTENT_TEXT.search(text[:20000]) or head in ("{", "["))


def is_log(command: str, lines: list[str]) -> bool:
    """A log: a known test or linter kind, a build/install command, or most lines log-shaped or repeated."""
    if kind(command, lines) != "other" or BUILD_CMD.search(command):
        return True
    sample = lines[:400]
    shaped = sum(1 for ln in sample if LOG_LINE.search(ln))
    return shaped >= 0.3 * len(sample) or len(set(sample)) < 0.5 * len(sample)


def runtime_cut(chars: int) -> str:
    """The line on output the runtime cut before the hook saw it: the summary and the log are of the head only."""
    return (f"[cut by the runtime at {chars} characters: this summary and the log hold only the head — counts are not "
            f"totals, a failure may be in the lost tail; for the result run the command with output to a file and read "
            f"its exit code: `cmd > file 2>&1; echo exit $?`]")


def cut(text: str, log: str) -> str:
    """Huge unrecognized output: the head and the tail, the middle named and left in the log."""
    lines = text.splitlines()
    a, b = HEAD + 1, len(lines) - TAIL
    return "\n".join([f"[cut: {len(lines)} lines, lines {a}–{b} not shown; full output — {log}; "
                       f"read the needed place: sed -n '{a},{b}p' {log}]"] + lines[:HEAD]
                      + [f"… lines {a}–{b} cut — in the log …"] + lines[-TAIL:])


def kind(command: str, lines: list[str]) -> str:
    """Summary kind: by the command first, then by the content."""
    body = "\n".join(lines[:400])
    if GO_TEST.search(command) or re.search(r"^(?:--- FAIL|ok\s+\S+\s+[\d.]+s|FAIL\s+\S+)", body, re.M):
        return "go test"
    if PHPUNIT.search(command) or re.search(r"^(?:PHPUnit \d|Tests: \d+, Assertions)", body, re.M):
        return "phpunit"
    if PYTEST.search(command) or re.search(r"^=+ (?:test session starts|FAILURES)", body, re.M):
        return "pytest"
    if LINTER.search(command):
        return "linter"
    if GREP.search(command):
        return "grep"
    return "other"


def collapse(lines: list[str]) -> list[str]:
    """Repeated lines once, with «(×N)»; order of first occurrence."""
    n = Counter(lines)
    seen, out = set(), []
    for line in lines:
        if line not in seen:
            seen.add(line)
            out.append(line + (f"  (×{n[line]})" if n[line] > 1 else ""))
    return out


def errors(lines: list[str]) -> list[str]:
    return collapse([ln for ln in lines if ERROR.search(ln)])


def failed_blocks(lines: list[str], start: re.Pattern, stop: re.Pattern) -> list[str]:
    """Each failed test: its header line and the following lines with file:line or an error word, until the next header."""
    out, inside = [], False
    for ln in lines:
        if start.search(ln):
            inside = True
            out.append(ln)
        elif inside and stop.search(ln):
            inside = False
        elif inside and (FILE_LINE.search(ln) or ERROR.search(ln)):
            out.append("    " + ln.strip())
    return out


def go_test(lines):
    c = Counter(m.group(1) for ln in lines for m in [re.match(r"^\s*--- (PASS|FAIL|SKIP)", ln)] if m)
    pk = Counter("ok" if ln.startswith("ok") else "FAIL" for ln in lines if re.match(r"^(?:ok|FAIL)\s+\S+", ln))
    head = [f"go test: tests passed {c['PASS']}, failed {c['FAIL']}, skipped {c['SKIP']}; packages ok {pk['ok']}, "
            f"FAIL {pk['FAIL']}"]
    out, buf, after = [], {}, False  # -v prints a test's log lines before its «--- FAIL», without -v — after it
    test = None
    for ln in lines:
        m = re.match(r"^\s*=== (?:RUN|CONT)\s+(\S+)", ln)
        f = re.match(r"^\s*--- (FAIL|PASS|SKIP): (\S+)", ln)
        if m:
            test, after = m.group(1), False
        elif f:
            if f.group(1) == "FAIL":
                out += [ln] + ["    " + x.strip() for x in buf.get(f.group(2), [])]
            after, test = f.group(1) == "FAIL", None
        elif re.match(r"^(?:ok|FAIL|PASS)\b", ln):
            after = False
        elif FILE_LINE.search(ln) or ERROR.search(ln) or ln.lstrip().startswith("panic") or TESTIFY.search(ln):
            if after:
                out.append("    " + ln.strip())
            elif test:
                buf.setdefault(test, []).append(ln)
    build = [ln for ln in lines if re.match(r"^#\s+\S+|^\S+\.go:\d+:\d+:", ln)]
    return head, collapse(out + build)


def phpunit(lines):
    tail = [ln for ln in lines if re.search(r"^(?:OK \(|Tests: \d+|FAILURES!|ERRORS!)|Tests:\s+\d+", ln)]
    fails = failed_blocks(lines, re.compile(r"^\d+\) \S+"), re.compile(r"^(?:FAILURES!|ERRORS!|OK \()"))
    return ["phpunit: " + ("; ".join(t.strip() for t in tail[-2:]) or "no totals line")], collapse(fails)


def pytest(lines):
    tail = [ln for ln in lines if re.match(r"^=+ .*\b(?:passed|failed|error)", ln)]
    fails = [ln for ln in lines if re.match(r"^(?:FAILED|ERROR)\s", ln) or re.match(r"^\S+\.py:\d+:", ln)]
    return ["pytest: " + (tail[-1].strip("= ") if tail else "no totals line")], collapse(fails)


def linter(lines):
    found = [ln for ln in lines if LINT_LINE.match(ln)]
    rules = Counter(next(g for g in m.groups() if g) if (m := RULE.search(ln)) else "other" for ln in found)
    per = ", ".join(f"{r} {n}" for r, n in rules.most_common())
    return [f"linter: findings {len(found)}" + (f" — {per}" if per else "")], found[:FIRST]


def grep(lines):
    files = Counter(m.group(1) for ln in lines for m in [re.match(r"^([^:\s][^:]*):", ln)] if m)
    head = [f"grep: matches {sum(files.values())} in {len(files)} files"]
    head += [f"  {f}: {n}" for f, n in files.most_common(FIRST)]
    if len(files) > FIRST:
        head.append(f"  … {len(files) - FIRST} more files")
    return head, lines[:FIRST]


KINDS = {"go test": go_test, "phpunit": phpunit, "pytest": pytest, "linter": linter, "grep": grep}


def summary(command: str, text: str, log: str, exit_code=None, limit: int = LINES) -> str | None:
    """The summary, or None when the output is short (≤ limit lines)."""
    lines = text.splitlines()
    if len(lines) <= limit:
        return None
    k = kind(command, lines)
    head, body = KINDS[k](lines) if k in KINDS else ([f"output: {len(lines)} lines"], [])
    out = [f"[squeezed: {len(lines)} lines → summary; full output — {log}; read it only at the needed place "
           f"(sed -n 'A,Bp', grep)]"]
    if exit_code is not None:
        out.append(f"exit: {exit_code}")
    out += head
    if k != "grep":  # error lines stay; grep matches are content, linter findings — counted per rule above
        have = {b.strip() for b in body}
        rest = [ln for ln in lines if not (k == "linter" and LINT_LINE.match(ln))]
        body += [ln for ln in errors(rest) if ln.strip() not in have]
    out += body[:KEPT] + ([f"… {len(body) - KEPT} more failure and error lines — in the log"] if len(body) > KEPT else [])
    out += ["--- first lines:"] + lines[:FIRST // 2] + ["--- last lines:"] + lines[-FIRST // 2:]
    return "\n".join(out)


def _no_link(folder: Path) -> bool:
    """The folder and every folder above it inside `.jdi` — not a symlink (a symlinked one may lead to the user's files)."""
    parts = folder.parts
    if ".jdi" not in parts:
        return not folder.is_symlink()
    top = len(parts) - parts[::-1].index(".jdi")
    return not any(Path(*parts[:i]).is_symlink() for i in range(top, len(parts) + 1))


def write_log(folder: Path, text: str, keep: int = KEEP_LOGS) -> Path:
    """A framework log folder (`.jdi/tmp/logs`, `.jdi/tmp/tasks/<key>/logs`): `<max+1>.log`, created exclusively (taken —
    the next number); then the oldest `<n>.log` over `keep` go — regular files of that exact name, not through a symlink."""
    folder.mkdir(parents=True, exist_ok=True)
    nums = [int(p.stem) for p in folder.glob("*.log") if LOG_NAME.fullmatch(p.name)]
    n = max(nums, default=0) + 1
    while True:
        path = folder / f"{n}.log"
        try:
            with open(path, "x", encoding="utf-8") as f:
                f.write(text)
            break
        except FileExistsError:
            n += 1
    if _no_link(folder):
        with os.scandir(folder) as it:
            old = sorted((int(e.name[:-4]), e.path) for e in it
                         if LOG_NAME.fullmatch(e.name) and e.is_file(follow_symlinks=False))
        for _, p in old[:max(len(old) - keep, 0)]:
            try:
                os.unlink(p)
            except OSError:
                pass
    return path


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, DF / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _task_exists(wd, project: Path, key: str) -> bool:
    try:
        return wd.task_dir(project, key).is_dir()
    except ValueError:  # a mark with a key that is not a folder name
        return False


def task_key(project: Path) -> str | None:
    """The only unfinished task mark (`resume.py`) whose `{TASKS}/<key>/` exists."""
    keys = {e["task"] for e in _load("df_resume", "tools/resume/resume.py").load(project)}
    wd = _load("df_workdir", "tools/modules/workdir.py")
    keys = [k for k in keys if _task_exists(wd, project, k)]
    return keys[0] if len(keys) == 1 else None


def card_limit(project: Path, agent: str | None) -> tuple[str, int] | None:
    """(mode, line threshold) for this agent's model, or None (off): `all` — every long output (a small window, `squeeze: on`
    or a number); `logs` — a large window, no model config or no card: logs over WIDE lines, content never."""
    mm = _load("df_models", "tools/models/models.py")
    m = mm.Models(project)
    if m.config is None:
        return ("logs", WIDE)
    a = agent or ""
    role, _, model = a.partition("--")
    if not model and role.startswith("jdi-"):
        r = role[len("jdi-"):]
        r = next((k for k, v in mm.ROLE_AGENT.items() if v == role), r)
        model = m.model_of(r)
    model = model or m.session_model()
    card = m.card(model) if isinstance(model, str) else None
    if not card:
        return ("logs", WIDE)
    s = card.get("squeeze")
    if s == "off":
        return None
    if mm.pos_int(s):
        return ("all", s)
    return ("all", LINES) if s == "on" or mm.compact(card) else ("logs", WIDE)


def runtime_cut_content(chars: int) -> str:
    """The line on content (a file read, a diff) the runtime cut before the hook saw it: the text below is the head only."""
    return (f"[cut by the runtime at {chars} characters: the text below is only the head — read the rest by address: "
            f"`sed -n`/`head -c` on the file, or output to a file]")


def squeeze(project: Path, agent: str | None, command: str, text: str, exit_code=None, task: str | None = None,
            cut_at: int | None = None) -> str | None:
    """The summary when the card gate is on and the output is long (the full log written), else None.
    Library entry for runtime hooks (Claude Code `PostToolUse`); `cut_at` — the runtime cut the output at this many
    characters before the hook: the summary and the log say so on their first line. With `cut_at` never None: where
    nothing is squeezed (gate off, short output, content, a bad task key) — the line `runtime_cut_content` and the
    original text."""
    out = _squeeze(project, agent, command, text, exit_code, task, cut_at)
    if out is None and cut_at and isinstance(text, str) and isinstance(command, str):
        return f"{runtime_cut_content(cut_at)}\n{text}"
    return out


def _squeeze(project: Path, agent: str | None, command: str, text: str, exit_code, task: str | None,
             cut_at: int | None) -> str | None:
    if not isinstance(text, str) or not isinstance(command, str):
        return None
    gate = card_limit(project, agent)
    if gate is None:
        return None
    mode, limit = gate
    lines = text.splitlines()
    if len(lines) <= limit:
        return None
    action = "summary"
    if mode == "logs":  # a large window: logs only; content never; unrecognized — only when huge, cut with the path
        if is_content(command, text):
            return None
        if not is_log(command, lines):
            if len(lines) <= HUGE:
                return None
            action = "cut"
    key = task or task_key(project)
    try:
        folder = _load("df_workdir", "tools/modules/workdir.py").task_tmp(project, key) / "logs" if key else project / NO_TASK_LOGS
    except ValueError:  # a key that would lead the log out of `.jdi/tmp/tasks/` — no log, the output as it is
        return None
    note = runtime_cut(cut_at) if cut_at else None
    log = write_log(folder, f"{note}\n{text}" if note else text)
    rel = str(log.relative_to(project) if log.is_relative_to(project) else log)
    out = cut(text, rel) if action == "cut" else summary(command, text, rel, exit_code, limit)
    return f"{note}\n{out}" if note and out else out


def hook(project: Path, agent: str | None, task: str | None) -> dict:
    data = json.loads(sys.stdin.read() or "{}")
    s = squeeze(project, agent, data.get("command") or "", data.get("output"), data.get("exit"), task)
    return {"output": s} if s else {}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("text")
    t.add_argument("--command", required=True)
    t.add_argument("--log")
    t.add_argument("--lines", type=int, default=LINES)
    t.add_argument("--exit", type=int)
    h = sub.add_parser("hook")
    h.add_argument("--project", required=True)
    h.add_argument("--agent")
    h.add_argument("--task")
    a = ap.parse_args()
    if a.cmd == "hook":
        try:
            print(json.dumps(hook(Path(a.project).resolve(), a.agent, a.task), ensure_ascii=False))
        except Exception:  # noqa: BLE001 — own error: the output stays as it is
            print("{}")
        return 0
    text = sys.stdin.read()
    if len(text.splitlines()) <= a.lines:
        sys.stdout.write(text)
        return 0
    log = Path(a.log) if a.log else None
    log = write_log(NO_TASK_LOGS, text) if log is None else log
    if a.log:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(text, encoding="utf-8")
    print(summary(a.command, text, str(log), a.exit, a.lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
