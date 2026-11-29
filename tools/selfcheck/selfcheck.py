#!/usr/bin/env python3
"""Check gate: one self-check command — scope by the diff, the task's run journal, red base
(`approaches/process/self-check.md`, check runs).

  selfcheck.py <project> --task KEY --base REV [--files F ...] [--format] [--full] [--integration] [--sub DIR] [--container NAME] [--no-install] [--force]
      run: stack commands and framework analyzers (slots `verify.commands`, `verify.affected`, `lint` of the project's
      stack module; no stack — of the direction (two — the first, with a warning), and the result in docs/tasks/<KEY>/ is
      the input; `verify.commands` of the project list without a stack module replace the direction's commands; a stack
      module plus a direction off its chain (a web client next to a Go service) — «side» checks: that direction's `lint`
      and `verify.commands` of the project list, for files under the folders holding the direction's `suggest` file
      (`web/package.json` → `web/`; such files are not the stack's input; the folder not there yet — not run, a warning;
      a direction without a `suggest` file or outside a git work tree — on every change); a test
      module named in the project list — its analyzer (`lint.py <engine> <folder>`) on each folder holding its `suggest`
      file; each side check only for changes under its folders; failure paths from the side folder — to the project's); a row —
      in docs/tasks/<KEY>/checks.jsonl, full output — in .jdi/tmp/tasks/<KEY>/checks-<mode>-<hash>.log (`workdir.task_tmp`,
      never committed; the newest KEEP_LOGS of a mode kept, older ones removed by the run); a `--files` row records the
      affected picking (`affected`: narrow | full, `affected_why`, `commands`) and after it — a line when over SELECT_FULL
      of the last SELECT_WINDOW narrow runs of the project went full (`select_signal`); after a full run —
      «checks slow down» when the full runs' median is over `selfcheck.budget` (minutes) or 1.5× the first runs since
      the time base; a row keeps the load average at the start and the end (`load`) and the cores (`cpus`): a run with
      load over the cores is «under load», not in the medians
  selfcheck.py slow <project> [--time-reset --task KEY]  — that check-time line alone (testing.md#check-budget;
      `parallel.py status`); `--time-reset` — a `time-base` row into the task's journal: growth counts from the runs after
      it (the end of a «test infrastructure» task)
  selfcheck.py run [--project DIR] -- <command>  — a test or build command outside the gate (a narrow test while
      debugging, a wide run the guard stopped: `go test ./...`, `vitest run`, `playwright test` without files): the
      project's run lock and a machine slot, `nice`, the runner capped to `DF_CPUS`; its output and exit code, no journal row
      --files — only own files (a developer in a shared working tree; a directory — its tracked and new files): a failure in a foreign file (changed since --base,
      not in --files) does not hold — line «foreign»; in an untouched file — own, except a planned break: a docs/tasks/<KEY>/
      plan.md row marks `builds after: T…` and one of those tasks (not the run's own) is not done — a failure in a file of
      that task (its «files») is «expected», does not hold; a failure in a generated file (swagger.json, `DO NOT EDIT`) in the
      «files» of a not-done plan.md row not covering the run — «expected» too; a build error naming a package of a break's
      rows (Go — the import alias of their folder) — «expected» in any row's run (L20); all failures «expected» yet a
      test package of the run's own files without a pass line (slot `verify.passed`, Go `ok <pkg>`) — «not run», exit 2
      (L19); otherwise — the whole diff since --base (from `git merge-base HEAD <base>`: a branch name gone ahead brings
      no foreign files).
      A relative path is from the project root (not the current dir); a file not in the project and not deleted since
      --base — refused «file outside the project» (exit 2)
      --full — all `verify.commands` without picking the affected ones (before handing in a step, after editing shared code)
      --integration — integration tests absent from `verify.commands` (slot `verify.integration`: Go — build tag), for the
      affected code, no analyzers; DB and environment — from env variables (`approaches/process/testing.md`, rules)
  selfcheck.py <project> --task KEY --base REV --baseline   — full red base on a clean tree (by default the base is lazy — below)
      (analyzers — over the whole project, no --base: old violations of files the task will touch go into the base)
  selfcheck.py gate <project> --task KEY --files F ... [--agent A] [--accept [--no-edits]] [--fix-review] [--id T] [--model M] — gate: the last run covering the files is green and
      taken from their current content (exit 0), otherwise exit 1 and the reason (for the runtime hook: `runtime.ops`,
      role-finish gate); files of slot `verify.integration-files` (built only by the integration run) — also the last
      `--integration` run covering them, on their current content. Gated agents: the developer and the performer of each
      `program` chain step (a direction: its result in docs/tasks/KEY/ is the input); the developer's files — within its
      plan.md row «files» (a test next to a covered file allowed; short path — the state.md `Files:` line, over 3 code files
      — «short path is 1–3 files — full path», unless answers.md has the user's choice over files; `--fix-review` — a review fix round: the brief's files, no
      row binding, attempt id `review-fix`); another --agent — exit 0. A developer's `--accept` on a green run where no file
      changed since the run's base — exit 1 «no file of the result changed» (a task with nothing to edit — `--no-edits`). `--accept` (the orchestrator
      accepting a role result) — the outcome is an attempt row of checks.jsonl for `tools/models/models.py next` (`--id` —
      default the plan row covering the files; a «nothing run» last run — outcome `env`; no run of the files yet — exit 2,
      «run selfcheck.py first», no row); without it — no row; --files as one string (spaces or line breaks) — exit 2,
      no row (as the plain run)
  selfcheck.py prefix <project> --task KEY --test NAME [--base REV] [--symptom TEXT] [--sub DIR] [--container NAME]
      the bug test before the fix (approaches/process/bugfix.md, «Check before the fix»): the file naming NAME (the diff's
      test files, then the repository) picks the module (a direction's folder — `web/` — its slots, else the stack's);
      its slot `verify.test` with NAME (`<test dir>`, `<test file>`) on a copy of --base (default HEAD — the tree is clean
      at the start of /jdi-fix) plus the diff's test files of that package only and untracked `.env*`, then on the
      working tree; an integration test file — the environment checked as `--integration`; exit 0 — fails on the copy
      (by NAME, with --symptom in the output when given) and passes in the tree; 1 — the fix is not accepted (passes
      before, fails not by the test, fails after) — the reason; 2 — did not run (the test not found or not run, no slot,
      no test DB, the copy or the container). A row — in checks.jsonl, mode `prefix`

The stack module computes what is affected (slot `verify.affected`: a command, stdin — changed files, stdout — JSON
{"full": bool, "reason": str, "commands": [...]}); no slot or «full» — all `verify.commands`. Unknown — everything:
err only on the side of extra. A run with the same scope and same file content already green under the same framework stamp is not repeated
(the tool writes the journal, not the agent; `--force` — run again; `framework_stamp`: a plain run — `tools/lint`, `tools/selfcheck`,
leaks.py and the project's modules — code, data, `RULES.md`; `--integration` — its slots, their scripts and selfcheck.py). The base is lazy: without a `--baseline` row new
failures are checked against the base only for what failed — failed parts run again on a copy of the base commit in a
temp dir (`--container` — inside the project, `.jdi/tmp/`, in the same container); matching by name (not «exit N») — «inherited» (journal row, field inherited; not checked
again); a part that did not start on the copy, failed as a whole or failed where it passed in the tree (environment) —
«base not taken», not «inherited» (the journal keeps their exit code and error class, never the part's output; a copy
that did not come up — row field `base_error`, the reds are not judged, exit 2, the gate refuses with the reason, the
attempt — `env`); the copy is a git working tree of the base (`git ls-files` works). The gate judges a red run by the
row's files: a failure outside them, in a part whose `inputs` (row `parts`) the files do not touch — `not mine: <check> —
<file>` and a pass. `--baseline` on a tree without changes since the base — full base in advance;
«green» — no failures beyond the base (test, rule, command — by name, without line number).
`--format` (a writer: developer, QA; never the reviewer) — before the checks slot `format` of the stack module on the run's files (not `--baseline`, `--integration`): the form
is fixed by the formatter, a line «format: N of M file(s) changed»; a missing tool or config — «format: not run», not a failure.
A check root outside a git repository (a multi-repo project folder) — «not run», exit 2, naming the nested repositories to run from. A line rule candidate («candidate — verify») is not a failure. Red on the same file content as the previous red run of the same scope — line «same answer again». Output: one cause
reported by several parts (build, vet, test) — one line with the part names, quoted import paths cut to the package.
The leaks part (`tools/guard/leaks.py`) also scans `AGENTS.md`, `CLAUDE.md` changed since --base (not check input otherwise).
Exit: 0 — green, 1 — new failures, 2 — nothing ran or base not taken (write so in the report);
a part did not start (tool missing: exit 127, lint.py — 2) — «not run: …», rules of that part — by eye, and the run is not
green (exit 2) even when the others passed; output is read with undecodable bytes replaced (never «did not start»);
while a planned break is open, a build error (slot `verify.build-errors`) in a file the run does not own and a failure of
the plan.md mark `fixed by QA: <test folders, test names>` are «expected»; a part over
`DF_PART_TIMEOUT` seconds (1200; a project's own — `selfcheck.part_timeout` of `.jdi/settings.json`, e.g. a long
`--integration` over many test packages) — killed with its children, «not run: timeout N s», exit 2 without new failures.
--container with a project not mounted into it: the stack module's slot `verify.stand` (a stand script, `--project <dir>`)
copies the project into the container on the stand's vendor and prints «stand dir: <dir>»; stack commands run there, the
analyzer gets the mapping in `DF_STAND_DIRS` (container — `DF_CONTAINER`), output paths are mapped back; the stand's vendor not fitting the project's
composer.json or no slot — «gates not run: <why>» (exit 2). Every «nothing ran» exit 2 (gates not run, no commands) writes a
run row too (`status: not-run`, `reason`): the gate reads it as «nothing run — say so in the report» (self-check.md).
Heavy work one at a time: runs of one project wait for each other (lock — a queue of parallel agents, including one
test DB; over `DF_LOCK_TIMEOUT` seconds (default 2 × the part limit — the larger of its own and the one the holder
wrote into the lock file, `limit=N`; at least 1800) — exit 2), and heavy runs of all projects and copies of one machine —
at most `DF_MACHINE_SLOTS` at once (default — half the cores, at most 4; `/jdi-parallel` stages wait for each other;
a busy machine — a `busy: <tag> pid N, copy …, task …, since …` line at once and every 5 min, over the limit — «not run»,
exit 2). Before the slot — `machine.before_heavy`: `.jdi/tmp` trim, free disk below `machine.disk_stop_gb` — «not run»
with the path and the clean commands (exit 2), load or memory pressure — waiting with the reason, then the run goes;
commands under `nice`, parallelism — `DF_CPUS`, passed to the runners that ignore it (Go — `GOFLAGS=-p`, vitest/jest
`--maxWorkers`, playwright `--workers`: in the command, or after the package script running one — the project is not
changed). A side direction's slot `verify.affected` picks the side commands for the side files of a point run (frontend:
`vitest related`, eslint on the files, build — only `--full`); without it — the whole side set, with a warning. Skipped tests (slot `verify.skipped`: no DB, no env variable)
— line «skipped»: green with skips is not «checked», the report says what did not run.
`--integration` with a service of slot `verify.integration-services` set but not answering (TCP, 2 s) — «not run».
`--integration` with a variable of slot `verify.integration-env` (Go — `TEST_DATABASE_URL`) empty while the checked code
reads it (with --files — their folders: the variable there or in a folder they import) — not run (exit 2, a «not run» row) with what to set, before any test fails for the missing DB.
`--integration` settings (`selfcheck` of `.jdi/settings.json`): `integration_p` / `integration_timeout` not an integer ≥ 1 —
refused before any test (exit 2, the line names the value); `DF_INTEGRATION_TIMEOUT` (`-timeout` of the slot; set in the
environment — kept) — `integration_timeout`, else 2 × the median slowest package of the green integration runs (pass-line
times, part field `slowest`), at least 600 s, below the part limit; the part limit — `DF_PART_TIMEOUT`/`part_timeout`, else 1.5 × the median of the last green runs
of the kind (full/point), at least 1200 s; the values with sources — the first output and log line. «Already checked» of
`--integration` — also the whole tree changed since the base and these settings (`integration_tree`).
Old journals and Russian module texts are read too (tools/lang/terms.py, `selfcheck.*`, `placeholder.*`).
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import fnmatch
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))
from manifest import chain, chain_spec, chain_tops, manifests, project_modules  # noqa: E402
sys.path.insert(0, str(DF / "tools" / "guard"))
from untrusted import refused as untrusted  # noqa: E402
sys.path.insert(0, str(DF / "tools" / "guard"))
import leaks  # noqa: E402
sys.path.insert(0, str(DF / "tools" / "journal"))
import journal as checks  # noqa: E402 — the check journal's owner (`selfcheck.py` has its own `journal()`)
from workdir import task_tmp, work_path  # noqa: E402

sys.path.insert(0, str(DF / "tools" / "lang"))
from terms import en, forms, rx, starts  # noqa: E402

sys.path.insert(0, str(DF / "tools" / "plan"))
import plan as planmd  # noqa: E402 — tools/plan/plan.py: plan.md rows, the `builds after` mark

sys.path.insert(0, str(DF / "tools" / "machine"))
import lock as machlock  # noqa: E402 — the machine queue and the project run lock (tools/machine/lock.py)
import machine  # noqa: E402 — disk, load and memory room before a heavy run (tools/machine/machine.py)
sys.path.insert(0, str(DF / "tools" / "progress"))
import progress  # noqa: E402 — a line per part of a full run, the estimate of what is left (tools/progress/progress.py)

SKIP = ("docs/tasks/", ".jdi/", ".claude/", "AGENTS.md", "CLAUDE.md")  # task artifacts, work dir and JDI copy, roles, the
# project doc and its bridge (`approaches/process/project-doc.md`: any performer may update them) — not check input
INTERPRETERS = ("python3", "python", "sh", "bash", "php", "node")  # part name — by the script, not the interpreter
# interpreter flags taking the next word (`php -d memory_limit=2G`) and with inline code (`python3 -c '…'`)
ARG_FLAGS = {"php": ("-d", "-c", "-z"), "python3": ("-W", "-X"), "python": ("-W", "-X"), "node": ("-r", "--require")}
CODE_FLAGS = {"php": ("-r",), "python3": ("-c",), "python": ("-c",), "node": ("-e", "-p"), "sh": ("-c",), "bash": ("-c",)}
MISSING = (127,)
SHELL_MISSING = re.compile(r"^(?:sh|bash|zsh|dash)(?:: line \d+)?: (?:\d+: )?\S+: (?:command )?not found$"
                           r"|Command \"[\w:.-]+\" is not defined"
                           r"|There are no commands defined in the \"[\w:.-]+\" namespace"
                           r"|^Could not open input file: \S+$", re.M)  # shell; composer script missing; php: no script file
EYES = forms("real.lint_rest")  # lint.py list: what the analyzer cannot see — to the log, a count to the output
EXIT_CODE = re.compile(rf": {rx('selfcheck.exit')} \d+$")  # failure without a name: «<part>: exit N»
PART_TIMEOUT = int(os.environ.get("DF_PART_TIMEOUT") or 1200)  # seconds per part (and per slot command); expiry — «not run»
PASS_TIME = re.compile(r"\s(\d+(?:\.\d+)?)s$")  # a pass line ending with its time (Go `ok <package> 12.3s`): `slowest`
NEW_SHOWN = 40  # failure lines printed per list (new, red base, a part's failure lines); the rest — a count, the log
INHERITED_SHOWN, FOREIGN_SHOWN, EXPECTED_SHOWN = 20, 10, 5  # the same for inherited, foreign (and skipped), expected
KEEP_LOGS = 5  # full logs `checks-<mode>-<hash>.log` kept per mode in a task's run folder: older ones — removed by the next run

FAILURE_CLASS = re.compile(r"^([A-Za-z_][\w.]*(?:Error|Exception|Exit|Interrupt))\b")


def failure_class(stderr: str) -> str:
    """A short failure reason for the journal (`checks.jsonl` is committed with the task artifacts): the error class of
    the last stderr line (a Python traceback's `ValueError: …` → `ValueError`), else «no JSON on stdout»; never the
    text itself — it carries machine paths and user names."""
    last = (stderr or "").strip().splitlines()[-1:] or [""]
    m = FAILURE_CLASS.match(last[0].strip())
    return m.group(1) if m else "no JSON on stdout"


def bounded(argv, timeout=None, **kw) -> subprocess.CompletedProcess:
    """`subprocess.run` with a time limit that kills the whole process group (children holding the pipes too);
    expiry — subprocess.TimeoutExpired."""
    timeout = timeout or PART_TIMEOUT
    with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace",
                          start_new_session=True,
                          stdin=subprocess.PIPE if "input" in kw else None,
                          **{k: v for k, v in kw.items() if k != "input"}) as p:
        try:
            out, err = p.communicate(kw.get("input"), timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            raise
    return subprocess.CompletedProcess(argv, p.returncode, out, err)


def git(project, *args):
    r = subprocess.run(["git", *args], cwd=project, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def fork(project: Path, base: str) -> str:
    """The commit the task's diff starts from: `git merge-base HEAD <base>` — a branch name gone ahead (`main`) does not
    bring its new files into the run; no common commit, not a git tree — `base` as given."""
    try:
        r = subprocess.run(["git", "merge-base", "HEAD", base], cwd=project, capture_output=True, text=True)
    except OSError:  # no such folder (a command filled for another place)
        return base
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else base


def changed(project: Path, base: str, task: str | None = None) -> list[str]:
    """Files changed since the base and new ones (paths from the project root), no task artifacts; task — a direction
    without a stack: the task result lives in docs/tasks/<task>/ and is the check input (except the run journal)."""
    prefix = git(project, "rev-parse", "--show-prefix").strip()
    diff = {f.removeprefix(prefix) for f in git(project, "diff", "--name-only", fork(project, base), "--", ".").split("\n") if f}
    new = set(git(project, "ls-files", "--others", "--exclude-standard").split("\n")) - {""}
    own = f"docs/tasks/{task}/" if task else None
    if own and (project / own).is_dir():  # docs/tasks/ may be in .gitignore — walk the dir for result files
        new |= {p.relative_to(project).as_posix() for p in (project / own).rglob("*") if p.is_file()}
    return sorted(f for f in diff | new if not f.startswith(SKIP)
                  or own and f.startswith(own) and not Path(f).name.startswith("checks"))


PROJECT_DOC = ("AGENTS.md", "CLAUDE.md")


def project_doc(project: Path, base: str) -> list[str]:
    """The project doc and its bridge changed since the base or new (`project-doc.md`, «Format»: no secrets, personal data) —
    not check input (SKIP), but the leaks part scans them; git failing — none."""
    run = lambda *a: subprocess.run(["git", *a, "--", *PROJECT_DOC], cwd=project, capture_output=True, text=True)  # noqa: E731
    diff, new = run("diff", "--name-only", "--relative", fork(project, base)), run("ls-files", "--others", "--exclude-standard")
    return sorted({f for r in (diff, new) if not r.returncode for f in r.stdout.split() if f in PROJECT_DOC})


def rel(project: Path, f: str) -> str:
    """Path from --files relative to the project root: a relative one is from the project root, not the current dir."""
    p = Path(f)
    return os.path.relpath((p if p.is_absolute() else project / p).resolve(), project)


def expand(project: Path, files) -> list[str]:
    """--files paths from the project root; a directory — its files (tracked and new, not ignored): the stack sees files,
    a directory is «unknown input» and a full run."""
    out = set()
    for f in files:
        r = rel(project, f)
        if r != "." and not r.startswith("..") and (project / r).is_dir():
            listed = git(project, "ls-files", "--cached", "--others", "--exclude-standard", "--", r).split("\n")
            out |= {x for x in listed if x}
        else:
            out.add(r)
    return sorted(out)


def run_dirs(project: Path, parts) -> list[str] | None:
    """Folders the integration commands run (their package arguments: `./x/...`, an import path ending in a project
    folder); `./...` or none recognised — None (the whole project)."""
    out = set()
    for _, cmd in parts:
        for t in cmd.split():
            t = t.strip("'\"")
            if t in ("./...", "...", "."):
                return None
            t = t.removeprefix("./").removesuffix("/...")
            segs = t.split("/")
            for k in range(len(segs)):  # an import path: drop the module prefix until a project folder is left
                cand = "/".join(segs[k:])
                if cand and (project / cand).is_dir():
                    out.add(cand + "/x")  # a file inside — integration_env_missing takes its folder
                    break
    return sorted(out) or None


def integration_env_missing(project: Path, slots: dict, files=None) -> list[str]:
    """Variables of slot `verify.integration-env` the checked code reads (`git grep`) but the environment leaves empty:
    without them the integration tests fail or skip all at once — «not run», not a red run of the change. `files` — only
    their folders count: the variable in the folder or a folder naming (importing) a folder that reads it; none — the
    whole project."""
    def grep(*spec):
        spec = [*spec[:-1], "--", *spec[-1], ":!*.md", ":!.env*", ":!.jdi/", ":!docs/tasks/", ":!vendor/", ":!node_modules/"]
        r = subprocess.run(["git", "grep", "--untracked", *spec], cwd=project, capture_output=True, text=True)
        if r.returncode > 1:  # not a git repository
            r = subprocess.run(["git", "grep", "--no-index", *spec], cwd=project, capture_output=True, text=True)
        return r
    dirs = sorted({str(Path(f).parent) for f in files or []})
    whole = not dirs or "." in dirs
    out = []
    for name in slots.get("verify.integration-env", []):
        if os.environ.get(name, "").strip():
            continue
        r = grep("-l", "-F", name, ["."])
        if r.returncode != 0:
            continue
        readers = {str(Path(x).parent) for x in r.stdout.split("\n") if x}
        if whole or any(d in readers for d in dirs) or any(
                grep("-q", "-F", x, dirs).returncode == 0 for x in readers if x != "."):
            out.append(name)
    return out


def service_address(value: str) -> tuple[str, int] | None:
    """host and port of a service variable: a URL (`postgres://u:p@host:5432/db`, `redis://host:6379/0`) or `host:port`."""
    from urllib.parse import urlsplit
    v = value.strip()
    try:
        u = urlsplit(v if "://" in v else "tcp://" + v)
        port = u.port or {"postgres": 5432, "postgresql": 5432, "redis": 6379, "rediss": 6379, "mysql": 3306,
                          "amqp": 5672}.get(u.scheme)
    except ValueError:
        return None
    return (u.hostname, port) if u.hostname and port else None


def services_down(slots: dict) -> list[str]:
    """Variables of slot `verify.integration-services` set in the environment whose address does not accept a TCP
    connection within 2 s: the run would fail every test on «connection refused» or a timeout — «not run» instead."""
    import socket
    down = []
    for name in slots.get("verify.integration-services", []):
        addr = service_address(os.environ.get(name, ""))
        if not addr:
            continue
        try:
            socket.create_connection(addr, timeout=2).close()
        except OSError:
            down.append(f"{name} ({addr[0]}:{addr[1]})")
    return down


def integration_files(project: Path, slots: dict, files) -> list[str]:
    """Files built only by the integration run: content matches slot `verify.integration-files` (Go — the build tag)."""
    marks = [re.compile(x, re.M) for x in slots.get("verify.integration-files", [])]
    out = []
    for f in files if marks else []:
        try:
            head = (project / f).read_text(encoding="utf-8", errors="replace")[:4000]
        except OSError:
            continue
        if any(m.search(head) for m in marks):
            out.append(f)
    return out


IMPORT_PATH = re.compile(r'"(?:[\w.-]+/)+([\w.-]+)"')


def brief(failures: list[str], limit: int, width: int = 220) -> list[str]:
    """Output lines: one cause from several parts (`go build: x.go msg`, `go vet: x.go msg`) — one line «go build, go vet:
    x.go msg»; quoted import paths — the last element; a line — up to `width` characters (full — the log)."""
    groups: dict[str, list[str]] = {}
    for f in failures:
        part, _, rest = f.partition(": ")
        groups.setdefault(IMPORT_PATH.sub(r"\1", rest or part), []).append(part if rest else "")
    out = []
    for rest, parts in list(groups.items())[:limit]:
        line = (", ".join(dict.fromkeys(p for p in parts if p)) + ": " if any(parts) else "") + rest
        out.append(line if len(line) <= width else line[:width - 1] + "…")
    if len(groups) > limit:
        out.append(f"… {len(groups) - limit} more — in the log")
    return out


FIXED_BY_QA = re.compile(r"fixed by QA\s*:\s*([^;|]+?)(?:\s+[—–-]\s|;|$)", re.I)


def qa_fixes(project: Path, task: str) -> list[str]:
    """Items of plan.md «context» marks `fixed by QA: <tests>` — test folders or files (matched inside the failure line) and
    test names (`TestLogout*`, a glob) the task's change breaks by plan and QA rewrites in Phase 5."""
    try:
        rows = planmd.parse((project / "docs" / "tasks" / task / "plan.md").read_text(encoding="utf-8"), full=True)
    except (OSError, ValueError):
        return []
    items = [x for r in rows for m in FIXED_BY_QA.finditer(r[4]) for x in qa_items(m.group(1))]
    return [x for x in items if "/" in x or "*" in x or x.startswith("Test")]  # a bare word («tests», «auth») would hide anything


QA_IN_FILE = re.compile(r"^\S+\s+(?:в|in)\s+(\S+\.\w+)$")


def qa_items(text: str) -> list[str]:
    """`fixed by QA:` list items: commas outside parentheses; `folder (TestA, helper in x_test.go)` — each name in it, not
    the whole folder; `<name> in <file>` (a helper in a test file) — the file, under the group's folder or as `*<file>`."""
    parts, depth, cur = [], 0, ""
    for ch in text + ",":
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth <= 0:
            parts.append(cur.strip())
            cur, depth = "", 0
        else:
            cur += ch
    items = []
    for part in filter(None, parts):
        head, _, inner = part.partition("(")
        head = head.strip().strip("`")
        names = [x.strip().strip("`") for x in inner.rstrip(")").split(",")] if inner else [head]
        for n in filter(None, names):
            m = QA_IN_FILE.match(n)
            if m:
                fn = m.group(1).strip("`")
                n = fn if "/" in fn else (f"{head.rstrip('/')}/{fn}" if "/" in head else "*" + fn)
            items.append(n)
    return items


def qa_hit(failure: str, item: str) -> bool:
    """A failure of a `fixed by QA` item: a folder — a path prefix of the failure's file or package; a name — a glob."""
    token = re.sub(r":\d+(:\d+)?:?$", "", failed_file(failure))  # file:line:col
    if "/" in item:
        item = item.strip("/")
        return token.startswith(item + "/") or token == item or ("/" + item + "/") in ("/" + token + "/")
    return fnmatch.fnmatch(token, item)


def own_package(failure: str, files: list[str], sub) -> bool:
    """The failure's file or package is a folder of the run's own files (a package path ends with that folder)."""
    token = failed_file(failure)
    dirs = {str(Path(f).parent) for f in files} | ({f"{sub}/{Path(f).parent}" for f in files} if sub else set())
    here = str(Path(token).parent) if Path(token).suffix else token
    return any(here == d or here.endswith("/" + d) for d in dirs if d not in ("", "."))


def planned_breaks(project: Path, task: str, files: list[str]) -> tuple[list[str], list[str], list[str]]:
    """Open planned breaks for a `--files` run: plan.md rows with `builds after: T…` where a listed task, not covering
    the run's files, is not done — («T1 → T3» lines, file patterns of those tasks: a failure in a file they cover is
    theirs; file patterns of the breaking rows); no plan or mark — empty."""
    path = project / "docs" / "tasks" / task / "plan.md"
    try:
        rows = planmd.parse(path.read_text(encoding="utf-8"), full=True)
    except (OSError, ValueError):
        return [], [], []
    segs = [planmd.segments(f) for f in files]
    mine = {r[0] for r in rows if any(planmd.overlap(planmd.segments(p), s) for p in r[1] for s in segs)}
    status, pats = {r[0]: r[7] for r in rows}, {r[0]: r[1] for r in rows}
    owners, covered, breaking = [], [], []
    for r in rows:
        for d in planmd.builds_after(r[4]):
            if d not in mine and d in status and not starts(status[d].strip(), "plan.status.done"):
                owners.append(f"{r[0]} → {d}")
                covered += pats[d]
                breaking += pats[r[0]]
    return list(dict.fromkeys(owners)), covered, breaking


def break_dirs(patterns: list[str]) -> set[str]:
    """Folders of a planned break's rows: each «files» pattern's folder up to its first glob segment."""
    out = set()
    for p in patterns:
        segs = p.split("/")[:-1] if "/" in p else []
        cut = next((i for i, x in enumerate(segs) if re.search(r"[*?{\[]", x)), len(segs))
        if cut:
            out.add("/".join(segs[:cut]))
    return out


GO_IMPORT = re.compile(r'^\s*(?:import\s+)?(?:(\w+)\s+)?"([\w.~/-]+)"\s*$', re.M)


def names_break(project: Path, failure: str, dirs: set[str], sub) -> bool:
    """A build error naming a package of a planned break (`tariffdomain.NewX` — the failing file's import alias of a break
    folder; `run.SourceSession`, `*source.Repository` — a package name, the last folder): that break surfacing in any
    run, not only the breaking row's (L20)."""
    quals = set(re.findall(r"(?<![\w.])(\w+)\.[A-Z]", failure.split(": ", 1)[-1].split(" ", 1)[-1]))
    if not quals or not dirs:
        return False
    text = ""
    for x in (failed_file(failure), f"{sub}/{failed_file(failure)}" if sub else None):
        try:
            text = (project / x).read_text(encoding="utf-8", errors="replace")[:6000] if x else text
            break
        except OSError:
            continue
    alias = {(a or path.rsplit("/", 1)[-1]): path for a, path in GO_IMPORT.findall(text)}
    last = {d.rsplit("/", 1)[-1] for d in dirs}
    # a package name without the import — only where Go prints a type (`*source.Repository`, `type run.X`, `[]pkg.T`):
    # `service.Create undefined` — `service` may be a variable, not the break's package
    typed = set(TYPE_QUAL.findall(failure.split(": ", 1)[-1]))
    return any(any(alias[q] == d or alias[q].endswith("/" + d) for d in dirs) if q in alias else q in typed and q in last
               for q in quals)


TYPE_QUAL = re.compile(r"(?:\*|\[\]|\bmap\[[^\]]*\]|\bchan\s+|\btype\s+\*?|\bas\s+\*?|\bundefined:\s+)(\w+)\.[A-Z]")


OWN_TEST = re.compile(r"_test\.\w+$|\.(?:test|spec)\.\w+$|Test\.php$")


def own_unrun(files: list[str], sub, expected: list[str], passed: set[str]) -> list[str]:
    """Folders of the run's own tests and own packages whose build failed «expected» with no pass line of slot
    `verify.passed` (Go `ok <package>`): all failures expected, yet nothing of the run's own was compiled and run — not
    green (L19)."""
    dirs = {str(Path(f).parent) for f in files}
    need = {str(Path(f).parent) for f in files if OWN_TEST.search(f)}
    for f in expected:
        if f.endswith("[build failed]"):
            token = failed_file(f)
            need |= {d for d in dirs if token == d or token.endswith("/" + d) or sub and token.endswith(f"/{sub}/{d}")}
    hit = lambda d: any(p == d or p.removeprefix("./") == d or p.endswith("/" + d) for p in passed)  # noqa: E731
    return sorted(d for d in need if d not in ("", ".") and not hit(d))


GENERATED = re.compile(r"(?:^|/)swagger\.(?:json|ya?ml)$|\.pb(?:\.gw)?\.go$|_gen\.go$|_generated\.\w+$")


def generated(project: Path, path: str, sub) -> bool:
    """A generated artifact: a known generator output name or a «Code generated … DO NOT EDIT» head."""
    if GENERATED.search(path):
        return True
    for p in (project / path, project / sub / path) if sub else (project / path,):
        try:
            if re.search(r"^// Code generated .* DO NOT EDIT\.$|^# Code generated .* DO NOT EDIT",
                         p.read_text(encoding="utf-8", errors="replace")[:600], re.M):
                return True
        except OSError:
            continue
    return False


def later_owners(project: Path, task: str, files: list[str]) -> dict[str, list[str]]:
    """Not-done plan.md rows not covering the run's files: task id → its «files» (a later task regenerating an artifact)."""
    try:
        rows = planmd.parse((project / "docs" / "tasks" / task / "plan.md").read_text(encoding="utf-8"), full=True)
    except (OSError, ValueError):
        return {}
    segs = [planmd.segments(f) for f in files]
    mine = {r[0] for r in rows if any(planmd.overlap(planmd.segments(p), s) for p in r[1] for s in segs)}
    deps = {r[0]: set(r[2]) for r in rows}

    def after(t, seen=()):  # t depends on one of the run's tasks, directly or through others
        return any(d in mine or (d not in seen and after(d, seen + (t,))) for d in deps.get(t, ()))
    return {r[0]: r[1] for r in rows if not starts(r[7].strip(), "plan.status.done") and r[0] not in mine
            and after(r[0])}


def failed_file(failure: str) -> str:
    return failure.split(": ", 1)[-1].split(" ")[0].removeprefix("./")


def outside_file(project: Path, failure: str, files: list[str], sub) -> bool:
    """The failure names a project file (its first word after the part) that is not among `files`."""
    token = failed_file(failure)
    paths = {token, f"{sub}/{token}" if sub else token}
    return any((project / x).is_file() for x in paths) and not paths & set(files)


def not_own(failure: str, files: list[str], sub) -> bool:
    """The failure's first word (a file, a package path, a test name) is not one of the run's own files."""
    token = failed_file(failure)
    return not {token, f"{sub}/{token}" if sub else token} & set(files)


NOT_MINE_LINES = 5  # the gate's «not mine» output: lines shown, the rest — a count


def split_red(run: dict, files: list[str]) -> tuple[list[str], list[tuple[str, str]]]:
    """A red run judged by the row's `files`: (the row's failures, [(check, file)] of the rest). A failure is the row's when
    it names one of `files` (or a folder holding one); else, when its part recorded `inputs` and no file of the row starts
    with one of them — not the row's; a failure naming no file and a part without `inputs` (an older row) — the row's."""
    inputs = {p.get("name"): p.get("inputs") for p in run.get("parts", [])}
    sub = run.get("sub")
    mine, other = [], []
    for f in run.get("new", []):
        token = failed_file(f)
        paths = {token, f"{sub}/{token}" if sub else token}
        folder = token.rstrip("/").removesuffix("/...")
        if paths & set(files) or (folder and any(x.startswith(folder + "/") for x in files)):
            mine.append(f)
            continue
        ins = inputs.get(f.split(": ", 1)[0])
        if ins and not any(x.startswith(i) for x in files for i in ins):
            other.append((f.split(": ", 1)[0], token))
        else:
            mine.append(f)
    return mine, other


def not_mine_lines(other: list[tuple[str, str]]) -> list[str]:
    """`not mine: <check> — <file>` per failure (up to NOT_MINE_LINES lines, the rest — a count)."""
    lines = [f"not mine: {c} — {token}" for c, token in other[:NOT_MINE_LINES]]
    return lines + ([f"not mine: {len(other) - NOT_MINE_LINES} more"] if len(other) > NOT_MINE_LINES else [])


# dependency files: a version change (SDK upgrade) changes the result of the same code — they enter the run hash
DEP_FILES = ("go.mod", "go.sum", "go.work", "go.work.sum", "composer.json", "composer.lock",
             "package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
             "pyproject.toml", "uv.lock", "poetry.lock", "requirements*.txt")


def dep_files(project: Path, sub) -> list[str]:
    """Dependency files of the project root and of the subproject `sub` that exist (a name with `*` — a glob)."""
    roots = [""] + ([f"{sub}/"] if sub else [])
    return [r + n for r in roots for g in DEP_FILES
            for n in (sorted(x.name for x in (project / r).glob(g) if x.is_file()) if "*" in g
                      else [g] if (project / (r + g)).is_file() else [])]


def tree_hash(project: Path, files) -> str:
    h = hashlib.sha1()
    for f in sorted(files):
        p = project / f
        h.update(f.encode() + b"\0" + (hashlib.sha1(p.read_bytes()).digest() if p.is_file() else b"deleted") + b"\0")
    return h.hexdigest()[:16]


# code every run's verdict comes from: selfcheck and what it imports (planned breaks, markers, the module chain, the journal)
STAMP_DEPS = ("tools/selfcheck", "tools/plan/plan.py", "tools/lang", "tools/modules", "tools/journal")
STAMP_TOOLS = (*STAMP_DEPS, "tools/lint", "tools/guard/leaks.py")  # what a plain run's verdict comes from
# besides the project's modules; an integration run — the slots below, the scripts they call and selfcheck.py itself
STAMP_INTEGRATION = ("verify.integration", "verify.affected", "verify.failures", "verify.passed", "verify.skipped",
                     "verify.build-errors", "verify.integration-env", "verify.integration-services")
DF_REF = re.compile(r"\{DF\}/(\S+?\.\w+)(?=[\s'\"]|$)")
_STAMPS: dict = {}


def stamp_files(project: Path, integration: bool, module=None) -> tuple[list[Path], str]:
    """(framework files, slot data) a run's verdict depends on: integration — `selfcheck.py`, the stack chain's slots of
    STAMP_INTEGRATION and the `{DF}/…` scripts they run; otherwise — STAMP_TOOLS and the folders of the project's modules
    with their chains (code, data, `RULES.md`; not `examples/`, not the rule texts `*.md`)."""
    if integration:
        _, slots, _ = stack_slots(project, None if module == "project" else module)
        data = {k: slots.get(k) for k in STAMP_INTEGRATION}
        refs = sorted({m.group(1) for k in STAMP_INTEGRATION for c in (slots.get(k) or []) if isinstance(c, str)
                       for m in DF_REF.finditer(c)})
        return [*tool_files(STAMP_DEPS), *(DF / r for r in refs)], json.dumps(data, sort_keys=True)
    allm = manifests()
    try:
        names, _ = project_modules(project, allm)
        dirs = {allm[c]["_dir"] for n in names if n in allm for c in chain(n, allm)}
    except (OSError, ValueError, KeyError):
        dirs = set()
    return tool_files([*sorted(dirs), *STAMP_TOOLS]), ""


def tool_files(roots) -> list[Path]:
    """Files under the roots (relative to the framework or absolute): code, data, `RULES.md`; not `examples/`, caches, rule
    texts `*.md`."""
    files = []
    for root in (r if isinstance(r, Path) else DF / r for r in roots):
        for f in ([root] if root.is_file() else sorted(root.rglob("*"))):
            rel_ = f.relative_to(root).parts if f != root else ()
            if (f.is_file() and "examples" not in rel_ and "__pycache__" not in rel_ and f.suffix != ".pyc"
                    and (f.suffix != ".md" or f.name == "RULES.md")):
                files.append(f)
    return files


def framework_stamp(project: Path | None = None, integration: bool = False, module=None) -> str:
    """Version of the framework part a run's verdict comes from (`stamp_files`): an update elsewhere (rule texts, other
    modules, tools) keeps the runs; an analyzer or a slot edit — runs again (L271). An integration run — only its commands,
    their scripts and selfcheck.py: a 50-minute run is not repeated for a new lint rule."""
    key = (str(project), integration, module if integration else None)
    if key not in _STAMPS:
        files, data = stamp_files(Path(project or "."), integration, module)
        h = hashlib.sha1(data.encode())
        for f in files:
            try:
                h.update(str(f.relative_to(DF) if DF in f.parents else f).encode() + b"\0" + hashlib.sha1(f.read_bytes()).digest())
            except OSError:
                h.update(str(f).encode() + b"\0-")
        _STAMPS[key] = ("itg:" if integration else "run:") + h.hexdigest()[:12]
    return _STAMPS[key]


def run_hash(project: Path, files, sub) -> str:
    """Hash of a run: its files and the dependency files."""
    return tree_hash(project, [*files, *dep_files(project, sub)])


def stack_slots(project: Path, module: str | None = None, agent: str | None = None) -> tuple[str | None, dict, list[str]]:
    """Resolve the check chain for one task step. A mixed project states its chain if the role is ambiguous."""
    allm = manifests()
    names, _ = project_modules(project, allm)
    names = list(dict.fromkeys(n for n in names if n in allm))
    chains = {name: chain(name, allm) for name in names}
    tops = chain_tops(names, allm, chains)
    available = {}
    for name in tops:
        slots = {}
        for member in chains[name]:
            slots.update(allm[member].get("slots", {}))
        available[name] = slots
    stacks = [name for name in tops if allm[name]["kind"] == "stack"]
    own = project_commands(project) if not stacks else []
    primary = [name for name in tops if name in stacks or available[name].get("verify.commands")
               or (not stacks and available[name].get("lint"))]
    candidates = primary or tops[-1:]
    mixed = len(candidates) > 1
    if agent is not None and module is None:
        role = agent.removeprefix("jdi-")
        matches = []
        for name in candidates:
            steps = [step.partition(":")[0].removeprefix("jdi-") for step in available[name].get("chain", [])]
            if role in steps or (role == "code" and not steps and name in stacks):
                matches.append(name)
        candidates = matches or candidates
    if module is not None and module not in available:
        raise ValueError(f"module {module}: pick a configured chain owner ({', '.join(tops) or 'none'})")
    if module is None and len(candidates) > 1:
        raise ValueError(f"several check chains apply: {', '.join(candidates)}. Pass --module <chain owner> for this step")
    best = module or (candidates[0] if candidates else None)
    if not best:
        return ("project", {"verify.commands": own}, []) if own else (None, {}, [])
    slots = available[best]
    if mixed:
        slots["_mixed_checks"] = True
    steps = [step.partition(":")[0].removeprefix("jdi-") for step in slots.get("chain", [])]
    if best not in stacks or (steps and "code" not in steps):
        slots["_result_scope"] = True
    if own:
        slots["verify.commands"] = own
    warn = []
    if best in stacks and not slots.get("chain"):
        side_slots(project, names, allm, best, slots, warn)
    elif best not in stacks:
        slots.pop("verify.affected", None)
    return best, slots, warn


def chain_rows(history, module, slots):
    """Legacy rows without a chain are usable only when the project has one check chain."""
    covered = (module,) if slots.get("_mixed_checks") else (None, module)
    return [row for row in history if row.get("module") in covered]


def side_slots(project: Path, names: list[str], allm: dict, best: str, slots: dict, warn: list[str]) -> None:
    """A mixed project — a stack module plus a direction of another part (a web client next to a Go service): the `lint`
    slot of each listed direction off the stack chain and `verify.commands` of the project list are «side» checks;
    their files — under the folders holding the direction's `suggest` file (`web/package.json` → `web/`), not the stack's
    input. Keys `_side.commands`, `_side.roots`, `_side.what` of `slots` (`plan` runs them)."""
    on_chain = set(chain(best, allm))
    dirs = [n for n in names if allm.get(n, {}).get("kind") == "direction" and n not in on_chain]
    suggest = {d: [s["file"] for s in allm[d].get("suggest", []) if isinstance(s, dict) and s.get("file")] for d in dirs}
    from manifest import list_path  # noqa: PLC0415 — the module list's owner
    in_list = list_path(project).is_file()
    tests = [n for n in names if in_list and allm.get(n, {}).get("kind") == "test" and n not in on_chain]
    listed = None  # outside a git work tree — unknown: no side folders, the side checks run on every change
    if any(suggest.values()) or tests:  # the files only when a folder is to be found
        r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=project, capture_output=True, text=True)
        listed = r.stdout.splitlines() if r.returncode == 0 else None
    # a direction whose folder is not there yet (no `web/`) — skipped with its lint and `verify.affected`, not every change
    missing = {d for d in dirs if listed is not None and suggest[d] and not folders_of(listed, suggest[d])}
    cmds, pats, what, affected = [], [], [], {}
    for d in dirs:
        lint = [c for m in chain(d, allm) if m not in on_chain for c in allm[m].get("slots", {}).get("lint", [])]
        if d in missing:
            if lint:
                warn.append(f"side checks ({d}): not run — no folder with {', '.join(suggest[d])}")
            continue
        if lint:
            cmds += lint
            what.append(d)
            pats += suggest[d]
        aff = [c for m in chain(d, allm) if m not in on_chain for c in allm[m].get("slots", {}).get("verify.affected", [])]
        if aff:
            affected.setdefault("cmd", aff[-1])  # the most specific module's; the first direction having one
            affected.setdefault("dir", d)
    gone = bool(dirs) and missing == set(dirs)  # every direction the list's commands may belong to has no folder
    listed = listed or []
    dir_roots = folders_of(listed, pats)
    cmd_roots = {c: dir_roots for c in cmds}  # a direction's side checks — for its folders
    names_of = {}
    # a test module named in the project list (kind test, off the stack chain: UI tests next to a service), with an analyzer
    # (slot `lint.engine`): `lint.py <engine> <folder>` on each folder holding its `suggest` file (`e2e/pytest.ini` → `e2e/`),
    # only for changes there; by detection or `default` alone — not run
    for t in tests:
        engines = list((allm[t].get("slots", {}).get("lint.engine") or {}).keys())
        tpats = [s["file"] for s in allm[t].get("suggest", []) if isinstance(s, dict) and s.get("file")]
        troots = folders_of(listed, tpats, leaf=True)
        for e in engines:
            for r in troots:
                c = f"python3 {{DF}}/tools/lint/lint.py {e} <project root>{'' if r == '.' else '/' + shlex.quote(r)} --base <base>"
                cmds.append(c)
                cmd_roots[c] = [r]
                names_of[c] = f"lint.py {e} {r}"
        if engines and troots:
            what.append(t)
            pats += tpats
    own = project_commands(project) if dirs else []  # a single-stack project: the list's commands stay unused, as before
    if own and gone:  # the list's commands belong to the missing direction folders — skipped with them
        warn.append("side checks (verify.commands of the project list): not run — no direction folder")
        own = []
    if own:
        cmds += own
        what.append("verify.commands of the project list")
    if not cmds:
        return
    for c in own:
        cmd_roots[c] = dir_roots
    roots = sorted(set(dir_roots) | {r for c, rs in cmd_roots.items() if c in names_of for r in rs})
    slots["_side.commands"] = list(dict.fromkeys(cmds))
    slots["_side.cmd_roots"] = cmd_roots  # a side command runs for changes under its folders only
    slots["_side.names"] = names_of  # a test module's part — named by engine and folder (not «lint.py» of the stack)
    slots["_side.roots"] = roots  # «.» or none — the side checks run on every change, the stack still sees all files
    slots["_side.what"] = what
    if affected:  # the direction picks what the side files affect (`verify.affected`), like the stack for its own
        slots["_side.affected"] = affected


def folders_of(listed: list[str], pats: list[str], leaf: bool = False) -> list[str]:
    """Folders holding a file matching `pats` (outside `node_modules`, `vendor` and `.jdi` — the framework copy with its
    examples): the outermost — a direction's root (a match on
    any path segment); `leaf` — the folder of the file itself, nested ones collapsed into the outer (a test module's root)."""
    roots = set()
    for f in listed if pats else []:
        segs = f.split("/")
        if any(x in ("node_modules", "vendor", ".jdi") for x in segs):
            continue
        for i in range(len(segs)):
            if any((not leaf or i + pat.count("/") == len(segs) - 1)
                   and len(segs) - i > pat.count("/")  # a glob with a folder level (`.github/workflows/*.yml`) — its segments in a row
                   and all(fnmatch.fnmatch(s, p) for s, p in zip(segs[i:], pat.split("/"))) for pat in pats):
                roots.add("/".join(segs[:i]) or ".")
                break
    def nested(r: str, o: str) -> bool:  # `r` lies inside another root `o` (a root file of a test module covers all)
        return r != o and (r.startswith(o + "/") or (leaf and o == "."))
    return sorted(r for r in roots if not any(nested(r, o) for o in roots))


def project_commands(project: Path) -> list[str]:
    """`verify.commands` of the project list — for a project without a stack module (core/contract.md, no stack module)."""
    from manifest import list_path  # noqa: PLC0415 — the module list's owner
    lst = list_path(project)
    try:
        cmds = json.loads(lst.read_text(encoding="utf-8")).get("verify.commands", [])
    except (OSError, ValueError, AttributeError):
        return []
    return [c for c in cmds if isinstance(c, str)] if isinstance(cmds, list) else []


def fallback(cmd: str) -> str | None:
    """Fallback command of a slot: «main  # or: fallback» — when the main one is missing in the project (no composer script)."""
    m = re.search(rf"  {rx('command.or')} (.+)$", cmd)
    return m.group(1).strip() if m else None


def fill(cmd: str, project: Path, base: str, sub: str | None, container: str | None, task: str | None = None) -> str:
    cmd = cmd.split("  #")[0].strip()  # a note in the slot — after «  #»
    q = shlex.quote  # a path with a space — one word of the command
    cmd = cmd.replace("{DF}", q(str(DF)))
    at = fork(project, base) if any(ph in cmd for ph in forms("placeholder.base")) else base  # analyzers diff from it too
    subst = {"placeholder.project": q(str(project)), "placeholder.base": q(at), "placeholder.sub": sub or "."}
    if any(ph in cmd for ph in forms("placeholder.integration_p")):
        subst["placeholder.integration_p"] = str(integration_p(project))
    if task:
        subst["placeholder.key"] = q(task)
    for key, value in subst.items():
        for ph in forms(key):
            cmd = cmd.replace(ph, value)
    if container:
        for ph in forms("selfcheck.ph.container"):
            cmd = cmd.replace(ph, container)
    return cmd


def prune_logs(log_path: Path, mode: str, keep: int = KEEP_LOGS) -> list[str]:
    """Older full logs of the mode in the task's run folder beyond the newest `keep` (with the one about to be written) — removed:
    a log serves the run it was written by and the roles reading that run (the same hash); the journal row stays. Runs of
    one mode are serialized by the lock, so no log of the mode is being written. Returns the removed names."""
    old = sorted((f for f in log_path.parent.glob(f"checks-{mode}-*.log") if f != log_path),
                 key=lambda f: f.stat().st_mtime, reverse=True)[max(keep - 1, 0):]
    for f in old:
        try:
            f.unlink()
        except OSError:
            pass
    return [f.name for f in old]


def journal(project: Path, task: str) -> Path:
    """The task's own check journal — its owner `tools/journal/journal.py` (`check_path`)."""
    return checks.check_path(project / "docs" / "tasks" / task)


def root_mark(project: Path) -> str:
    """The project root a row was run in — a hash, not the path (no home folder in the journal): a copy of the project
    folder carries the journal, but its runs are not this root's."""
    return hashlib.sha256(str(project.resolve()).encode()).hexdigest()[:12]


def no_machine_paths(project: Path, text: str) -> str:
    """A journal text without machine paths (the journal is committed): the project root → `.`, the temp folder →
    `$TMPDIR`, the home folder → `~` — a refusal line names the disk path or the copy it holds."""
    for real, mark in ((project, "."), (Path(tempfile.gettempdir()), "$TMPDIR"), (Path.home(), "~")):
        for p in sorted({str(real), str(real.resolve())}, key=len, reverse=True):
            if len(p) > 1:
                text = text.replace(p, mark)
    return text


REASON_MAX = 300  # a journal row's reason fields are cut to this, after their paths are replaced
REASON_FIELDS = ("reason", "affected_why")


def write_row(project: Path, task: str, row: dict) -> None:
    """A row into the task's check journal through its owner; the task folder is made if missing. Its texts — without
    machine paths (`no_machine_paths`); the reason fields are then cut to `REASON_MAX` here, not by callers: a cut
    before the replacement could split a path and leave its head in the journal."""
    d = project / "docs" / "tasks" / task
    d.mkdir(parents=True, exist_ok=True)
    row = {k: no_machine_paths(project, v) if isinstance(v, str) else v for k, v in row.items()}
    row = {k: v[:REASON_MAX] if k in REASON_FIELDS and isinstance(v, str) else v for k, v in row.items()}
    if not checks.append_check(d, {**row, "root": root_mark(project)}):
        print(f"check journal not written: {journal(project, task)}", file=sys.stderr)


def rows(project: Path, task: str) -> list[dict]:
    """This root's rows of the task journal: a row with another `root` — a run in a copy of the folder (an A/B copy,
    a moved clone) — is not counted as this project's; a row without `root` (written before the field) — counted."""
    path = journal(project, task)
    if not path.is_file():
        return []
    out, mark = [], root_mark(project)
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("root", mark) == mark:
            out.append(r)
    return out


CANDIDATE = "candidate — verify"  # a line rule candidate (`tools/lint/greps.py`): the reviewer decides, not a failure


FILE_LINE = re.compile(r"^(\S+?\.\w+):\d+(?::\d+)?: (?!candidate)(.+)$")  # an analyzer finding `file:line: message`


def failures(name: str, output: str, code: int, fail_re) -> list[str]:
    found = []
    for line in output.splitlines():
        if CANDIDATE in line:
            continue
        for rx in fail_re:
            m = rx.match(line)
            if m:
                found.append(f"{name}: {' '.join(m.groups())}" + (" [build failed]" if "build failed" in line else ""))
                break
    if code and not found:  # only indented failure lines (lint.py «project code does not compile:» and its error lines) —
        for line in output.splitlines():  # the files, not «exit N»: a planned break in another task's files is then seen
            m = line[:1].isspace() and CANDIDATE not in line and next((m for rx in fail_re if (m := rx.match(line.strip()))), None)
            if m:
                found.append(f"{name}: {' '.join(m.groups())}")
    if code and not found:
        found.append(f"{name}: {en('selfcheck.exit')} {code}")
    return sorted(set(found))


STAND = {"cmd": None, "dirs": {}}  # slot verify.stand of the stack module; synced dirs: host dir → dir in the container


def tail(text: str, limit: int) -> str:
    """The end of a text up to `limit` characters, cut at a line start (no line break — at a word): no word cut in half."""
    if len(text) <= limit:
        return text
    end = text[-limit:]
    cut = end.find("\n")
    cut = cut if cut >= 0 else end.find(" ")
    return "…" + (end[cut + 1:] if 0 <= cut < len(end) - 1 else end)


def stand_sync(container: str, path: Path, why: str) -> str:
    """A project not mounted into the container — copied onto the stand's vendor (slot `verify.stand`); error — OSError."""
    try:
        r = bounded([*shlex.split(STAND["cmd"]), "--project", str(path)], env=dict(os.environ, DF_CONTAINER=container))
    except subprocess.TimeoutExpired:
        raise OSError(f"{why}; the stand did not answer in {PART_TIMEOUT} s (DF_PART_TIMEOUT)") from None
    m = re.search(r"^stand dir: (\S+)$", r.stdout, re.M)
    if r.returncode or not m:
        fit = " (the stand's vendor does not fit the project)" if r.returncode == 3 else ""
        raise OSError(f"{why}; the stand did not take it{fit}: {tail((r.stderr or r.stdout).strip(), 500)}")
    STAND["dirs"][path] = m.group(1)
    return m.group(1)


def stand_env(container) -> dict:
    """Environment of a part: the container (`DF_CONTAINER`) and synced dirs for the stack analyzer (`DF_STAND_DIRS`)."""
    env = {"DF_CONTAINER": container} if container else {}
    if STAND["dirs"]:
        env["DF_STAND_DIRS"] = json.dumps({str(k): v for k, v in STAND["dirs"].items()})
    return env


def in_container(container: str, project: Path) -> str:
    try:
        running, mounts = subprocess.check_output(["docker", "inspect", container, "--format",
                                                   "{{.State.Running}} {{json .Mounts}}"], stderr=subprocess.DEVNULL,
                                                  text=True).split(" ", 1)
    except subprocess.CalledProcessError:
        raise OSError(f"container {container} not found (docker inspect)") from None
    if running != "true":
        raise OSError(f"container {container} is not running")
    mounts = json.loads(mounts)
    for m in sorted(mounts, key=lambda m: -len(m["Source"])):
        src = Path(m["Source"]).resolve()
        if project == src or src in project.parents:
            return m["Destination"].rstrip("/") + "/" + str(project.relative_to(src))
    for src, dst in sorted(STAND["dirs"].items(), key=lambda x: -len(str(x[0]))):
        if project == src or src in project.parents:
            return dst + ("/" + str(project.relative_to(src)) if project != src else "")
    why = f"project {project} is not mounted into container {container}"
    if STAND["cmd"]:
        return stand_sync(container, project, why)
    raise OSError(why)


def cpus() -> str:
    """Parallelism of one check run — `DF_CPUS`, default a quarter of the cores."""
    return os.environ.get("DF_CPUS") or str(max(1, (os.cpu_count() or 4) // 4))


# test runners that ignore DF_CPUS and take every core by default: (regex of the runner with its subcommand, limit flag)
RUNNERS = ((re.compile(r"(?<![\w./-])vitest(?:\s+(?:run|related|watch|bench))?(?=\s|$)"), "--maxWorkers"),
           (re.compile(r"(?<![\w./-])jest(?=\s|$)"), "--maxWorkers"),
           (re.compile(r"(?<![\w./-])playwright\s+test(?=\s|$)"), "--workers"))
PKG_RUN = re.compile(r"^(npm|pnpm|yarn)((?:\s+(?:--prefix|--dir|-C|--cwd)\s+\S+)*)\s+(?:run(?:-script)?\s+)?([\w:.-]+)(\s.*)?$")


def package_script(cmd: str, cwd: Path) -> tuple[str, str] | None:
    """(manager, script body) of `npm [--prefix D] run S`, `npm test`, `pnpm [--dir D] S`, `yarn [--cwd D] S`; else None."""
    m = PKG_RUN.match(cmd.strip())
    if not m or m.group(3) in ("exec", "install", "ci", "i", "add", "dlx", "x"):
        return None
    words = m.group(2).split()
    pkg = Path(cwd) / (words[1] if len(words) > 1 else ".") / "package.json"
    try:
        body = json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {}).get(m.group(3))
    except (OSError, ValueError, AttributeError):
        return None
    return (m.group(1), body) if isinstance(body, str) else None


def limited(cmd: str, cwd: Path) -> str:
    """The command with the parallelism of its test runner capped to `DF_CPUS` (vitest/jest `--maxWorkers`, playwright
    `--workers`): the runner in the command — the flag after it; a package script running one (`npm run test` →
    `vitest run`) — passed to the script; the flag already given, a chained script or another command — as is. The
    project is not changed. Go — `GOFLAGS=-p` (`limit_env`)."""
    n = cpus()
    out = cmd
    for rx_, flag in RUNNERS:
        if flag not in out:
            out = rx_.sub(lambda m: f"{m.group(0)} {flag}={n}", out, count=1)
    if out != cmd or any(c in cmd for c in ";&|\n"):
        return out
    pkg = package_script(cmd, cwd)
    if not pkg or any(c in pkg[1] for c in ";&|"):
        return cmd
    flag = next((f for rx_, f in RUNNERS if rx_.search(pkg[1])), None)
    if not flag or flag in pkg[1] or flag in cmd:
        return cmd
    sep = "-- " if pkg[0] == "npm" and not re.search(r"\s--(?:\s|$)", cmd) else ""  # `npm test -- --coverage`: one `--`
    return f"{cmd} {sep}{flag}={n}"


# in a container: the container's own GOFLAGS (`-mod=vendor`) kept, `-p` added unless set (`-p=N`, `-p N`; not `-pgo`)
GO_CAP = ('case " $GOFLAGS " in *" -p="*|*" -p "[0-9]*) ;; *) GOFLAGS="${GOFLAGS:+$GOFLAGS }-p=$DF_CPUS"; '
          'export GOFLAGS;; esac; ')


def limit_env(env: dict) -> dict:
    """Go builds and tests at most `DF_CPUS` packages at once (`GOFLAGS=-p`) unless GOFLAGS already sets -p."""
    flags = env.get("GOFLAGS", "")
    if not re.search(r"(?:^|\s)-p[=\s]", flags):
        env["GOFLAGS"] = f"{flags} -p={env.get('DF_CPUS') or cpus()}".strip()
    return env


ITG_ENV: dict = {}  # an integration run: DF_INTEGRATION_TIMEOUT (`-timeout` of slot verify.integration), set by cmd_run


def format_files(project: Path, slots: dict, files: list[str], sub, container) -> list[str]:
    """Slot `format` ({glob of the file name: command with `<files>`, `{DF}` — the framework folder}): the formatter on the run's files before the checks
    — the form is fixed, not reported; the command runs from the check root (`--sub` with `composer.json`), in
    `--container` when given (a project not mounted there — «not run», never a stand copy). Lines for the output; a
    missing tool or config, a non-zero exit — «format: not run — …», not a failure: the checks then find the form."""
    spec = slots.get("format") or {}
    root = project / sub if sub and (project / sub / "composer.json").is_file() else project
    pre = "" if root == project else root.relative_to(project).as_posix() + "/"
    out = []

    class _Null:
        def write(self, _):
            pass

    for pattern, cmd in spec.items():
        own = [f[len(pre):] for f in files if f.startswith(pre) and fnmatch.fnmatch(Path(f).name, pattern) and (project / f).is_file()]
        if not own:
            continue
        before = {f: (root / f).read_bytes() for f in own}
        c = cmd.replace("{DF}", shlex.quote(str(DF))).replace("<files>", " ".join(shlex.quote(f) for f in own))
        res = run_part("format", c, root, container, _Null(), [])
        touched = [f for f in own if (root / f).is_file() and (root / f).read_bytes() != before[f]]  # also on a failure:
        names = (": " + ", ".join(pre + f for f in touched[:5]) + (f" … {len(touched) - 5} more" if len(touched) > 5 else "")
                 + " — read again before the next edit") if touched else ""  # gofmt -w rewrites the rest, exits 2
        if res["missing"] or res["code"]:
            why = (res.get("tail") or [f"exit {res['code']}"])[-1][:160]
            out.append(f"format: not run ({pattern}) — {why}" + (f"; changed anyway{names}" if touched else ""))
            continue
        out.append(f"format: {len(touched)} of {len(own)} file(s) changed by the formatter ({pattern}){names}")
    return out


PKGS_KEPT = 50  # the slowest packages a part keeps (slot `verify.durations`)


def durations(lines: list[str], dur_re) -> dict[str, float]:
    """{package: seconds} of a part's output by slot `verify.durations` (named groups `pkg` and `sec` or `ms`), the
    PKGS_KEPT slowest."""
    got: dict[str, float] = {}
    for l in lines:
        for rx_ in dur_re:
            m = rx_.match(l)
            if m:
                d = m.groupdict()
                t = float(d["sec"]) if d.get("sec") else float(d["ms"]) / 1000 if d.get("ms") else None
                if t is not None and d.get("pkg"):
                    got[d["pkg"]] = round(max(got.get(d["pkg"], 0.0), t), 2)
                break
    return dict(sorted(got.items(), key=lambda x: -x[1])[:PKGS_KEPT])


def run_part(name, cmd, cwd: Path, container, log, fail_re, skip_re=(), pass_re=(), dur_re=()) -> dict:
    env = limit_env(dict(os.environ, DF_CPUS=cpus(), **stand_env(container), **ITG_ENV))
    argv = ["nice", "-n", "10", "sh", "-c", limited(cmd, cwd)]
    start = time.monotonic()
    try:
        if container and not cmd.startswith(("python3 ", "git ")):  # stack commands — in the container, framework tools — here
            argv = ["docker", "exec", "-e", f"DF_CPUS={env['DF_CPUS']}", *(x for k, v in ITG_ENV.items() for x in ("-e", f"{k}={v}")),
                    "-w", in_container(container, cwd), container,
                    "sh", "-c", GO_CAP + limited(cmd, cwd)]
        r = bounded(argv, cwd=cwd, env=env)
    except subprocess.TimeoutExpired:
        why = f"timeout {PART_TIMEOUT}s (DF_PART_TIMEOUT or selfcheck.part_timeout of .jdi/settings.json; or run the slow packages one by one)"
        log.write(f"$ {cmd}\n{en('selfcheck.not-run')}: {why}\n\n")
        return {"name": name, "cmd": cmd, "code": 124, "sec": float(PART_TIMEOUT), "missing": True, "timeout": why,
                "eyes": [], "failures": [], "skipped": [], "tail": [why]}
    except (OSError, subprocess.CalledProcessError, ValueError) as e:  # no docker, container not running
        log.write(f"$ {cmd}\ndid not start: {e}\n\n")
        return {"name": name, "cmd": cmd, "code": 127, "sec": 0.0, "missing": True, "eyes": [], "failures": [],
                "skipped": [], "tail": [str(e)]}
    sec = round(time.monotonic() - start, 1)
    out = r.stdout + r.stderr
    for host, inside in STAND["dirs"].items():  # stand copy paths — back to the project's
        out = out.replace(inside, str(host))
    log.write(f"$ {cmd}\n{out}\n[exit {r.returncode}, {sec} s]\n\n")
    # did not start — exit 127, lint.py — 2 or a traceback «no program»; not by a test failure text («…: not found»)
    lint_part = name == "lint.py" or name.startswith("lint.py ")  # a stack analyzer or a test module's (`lint.py playwright e2e`)
    missing = (r.returncode in MISSING or (lint_part and r.returncode == 2)
               or SHELL_MISSING.search(out[-800:]) is not None
               or (lint_part and "Traceback" in out and "FileNotFoundError" in out[-800:]))
    if name.startswith("lint.py "):  # its findings `file:line: message` — failures by file, whatever the stack's patterns
        fail_re = [*fail_re, FILE_LINE]
    lines = out.splitlines()
    hits = [l for l in lines if CANDIDATE not in l and any(rx.match(l) for rx in fail_re)]
    eyes = [l for l in lines[next((i for i, l in enumerate(lines) if l.startswith(EYES)), len(lines)):] if l.startswith("- ")]
    skipped = sorted({" ".join(m.groups()) or m.group(0) for l in lines for m in [next((rx.match(l) for rx in skip_re
                                                                                       if rx.match(l)), None)] if m})
    passed = sorted({m.group(1) for l in lines for rx_ in pass_re for m in [rx_.match(l)] if m})
    took = [float(t.group(1)) for l in lines if any(rx_.match(l) for rx_ in pass_re) for t in [PASS_TIME.search(l)] if t]
    pkgs = durations(lines, dur_re)
    return {"name": name, "cmd": cmd, "code": r.returncode, "sec": sec, "missing": missing, "eyes": eyes,
            "skipped": skipped, "passed": passed, **({"slowest": max(took)} if took else {}), **({"pkgs": pkgs} if pkgs else {}),
            "failures": [] if missing else failures(name, out, r.returncode, fail_re),
            "tail": (hits or lines[-15:])[:NEW_SHOWN] if r.returncode else []}


slow_tick = progress.slow_tick  # the one ticker lives in tools/progress/progress.py


def part_name(cmd: str) -> str:
    cmd = re.sub(r"^cd\s+\S+\s+&&\s+", "", cmd)  # a command run from a subfolder — named by what it runs
    cmd = re.sub(r"^(?:npx\s+(?:--\s+)?|npm\s+exec\s+(?:--\s+)?|pnpm\s+exec\s+)(?=\S)", "", cmd)
    pkg = PKG_RUN.match(cmd)
    if pkg and pkg.group(3) not in ("exec", "install", "ci", "i", "add", "dlx", "x"):
        return f"{pkg.group(1)} {pkg.group(3)}"  # `npm --prefix web run test` — «npm test»
    words = cmd.split()
    if words[0] in INTERPRETERS:
        i = 1
        while i < len(words) and words[i].startswith("-"):
            if words[i] in CODE_FLAGS.get(words[0], ()):
                return words[0]
            if words[i] == "-m" and words[0].startswith("python") and i + 1 < len(words):
                return words[i + 1]
            i += 2 if words[i] in ARG_FLAGS.get(words[0], ()) else 1
        rest = words[i:]
        script = next((w for w in rest if "vendor/bin/" in w), rest[0] if rest else words[0])
        return Path(script).name
    first = Path(words[0]).name
    return (f"{first} {words[1]}" if len(words) > 1 and not words[1].startswith(("-", "/", "."))
            and "/" not in words[1] and not re.search(r"\.\w+$", words[1]) else first)  # a file argument — not in the name


def plan(project: Path, slots: dict, files: list[str], full: bool, base: str, sub, container,
         no_install=False, baseline=False, integration=False, task=None, pick=None) -> tuple[list, list[str]]:
    """[(name, command)], warnings. `pick` — a dict to fill with the stack's affected picking of a narrow run:
    `affected` (narrow | full), `affected_why` (the picker's reason), `commands` (stack commands to run)."""
    warn = []
    verify = [fill(c, project, base, sub, container, task) for c in slots.get("verify.integration" if integration else "verify.commands", [])]
    commands = None
    side = [] if integration else slots.get("_side.commands", [])
    roots = [r for r in slots.get("_side.roots", []) if r != "."]
    under = lambda f: any(f == r or f.startswith(r + "/") for r in roots)  # noqa: E731
    side_files = [f for f in files if under(f)]
    stack_files = [f for f in files if not under(f)]
    cmd_roots = slots.get("_side.cmd_roots", {})
    if side and not full and roots:  # a side command — only for changes under its own folders
        side = [c for c in side if not [r for r in cmd_roots.get(c, []) if r != "."]
                or any(f == r or f.startswith(r + "/") for f in side_files for r in cmd_roots[c] if r != ".")]
    if slots.get("_side.commands"):
        where = ", ".join(f"{r}/" for r in roots) if roots else "every change"
        run_side = full or not roots or (bool(side_files) and bool(side))
        warn.append(f"side checks ({', '.join(slots.get('_side.what', []))}; {where}): "
                    + (f"run — {len(side_files)} files" if roots and run_side and not full else "run" if run_side
                       else "not run — no changed files there"))
        if not run_side:
            side = []
    side_src = list(side)  # the slot form: per-command names and folders are keyed by it
    side = [fill(re.sub(rf"\s+--base\s+{rx('placeholder.base')}", "", c) if baseline else c, project, base, sub, container, task)
            for c in side]
    # a side part is named by its source command (`npm test`, not the picked `vitest related …`): the baseline row and the
    # lazy base run it whole and match failures by the name; names clashing in the whole side set (`npm --prefix web run
    # test`, `npm --prefix admin run test`) — by the source command itself, the same in every run
    short = [part_name(c) for c in side]
    named = slots.get("_side.names", {})
    src = list(side_src)
    side_name = {c: named.get(o) or (re.sub(rf"\s+--base\s+{re.escape(base)}(?=\s|$)", "", c.split("  #")[0])[:80]
                                      if short.count(n) > 1 else n) for c, n, o in zip(side, short, src)}  # the same with and without --base
    side = [(c, c) for c in side]  # (source command, command to run)
    if side and not full and not baseline and files:
        side = side_pick(project, slots, [c for c, _ in side], side_files if roots else files, base, sub, container, task, warn)
    why = ""
    if side_files and not stack_files and not full:
        commands = []  # only side files changed: the stack has nothing to pick
        why = "only side files changed"
    elif not full and slots.get("verify.affected"):
        aff = fill(slots["verify.affected"][0], project, base, sub, container, task)
        row = own_row(project, task, stack_files)[0] if task else None
        if row and re.fullmatch(r"T\d+", row) and aff.endswith("maintain/tools/check/affected.py"):  # the workshop picker names the caller's row
            aff += f" --row {row}"
        env = dict(os.environ, DF_VERIFY_COMMANDS=json.dumps(verify, ensure_ascii=False),  # the module decides what to keep
                   DF_SELFCHECK_MODE="integration" if integration else "",
                   DF_INTEGRATION_FULL_OVER=str(integration_full_over(project)))
        try:
            r = bounded(["sh", "-c", aff], cwd=project, input="\n".join(stack_files) + "\n", env=env)
            res = json.loads(r.stdout)
        except subprocess.TimeoutExpired:
            res = {"full": True, "reason": f"picking the affected: timeout {PART_TIMEOUT}s (DF_PART_TIMEOUT)"}
        except ValueError:  # the journal gets the exit code and the error class only: stderr carries machine paths
            print(f"picking the affected failed — its stderr:\n{r.stderr.strip()[-2000:]}", file=sys.stderr)
            res = {"full": True, "reason": f"picking the affected failed (exit {r.returncode}): {failure_class(r.stderr)}"}
        why = str(res.get("reason") or "no reason given")
        if res.get("full"):
            warn.append(f"full run: {why}")
        else:
            commands = res.get("commands", [])
            if pick is not None:  # the proof's inputs of each command: the gate judges a red by them
                pick["_inputs"] = {c: v for c, v in (res.get("inputs") or {}).items() if isinstance(v, list)}
            if res.get("reason"):
                warn.append(res["reason"])
    elif not full:
        why = "the stack module cannot pick the affected (slot verify.affected) — full run"
        warn.append(why)
    if pick is not None and not full:
        pick.update(affected="full" if commands is None else "narrow", affected_why=why,
                    commands=len(verify if commands is None else commands))
    if commands is None:
        commands = verify
    parts = [(part_name(c), c) for c in commands]
    parts += [(side_name.get(src) or part_name(src), c + (" --no-install" if no_install and "lint.py" in c else ""))
              for src, c in side]  # stack parts keep their stable short name
    for c in [] if integration else slots.get("lint", []):
        if baseline:  # base — analyzer over the whole project: old violations of files touched later (PHP — whole file) go in
            c = re.sub(rf"\s+--base\s+{rx('placeholder.base')}", "", c)
        c = fill(c, project, base, sub, container, task)
        parts.append((part_name(c), c + (" --no-install" if no_install and "lint.py" in c else "")))
    if not integration and not baseline and files:  # any stack and direction: secrets fail, personal data — candidates
        scan = sorted(set(files) | set(project_doc(project, base)))  # the project doc too, as the commit check sees it
        parts.append(("leaks.py", f"python3 {shlex.quote(str(DF / 'tools' / 'guard' / 'leaks.py'))} scan "
                                  f"{shlex.quote(str(project))} --base {shlex.quote(base)} --files {' '.join(shlex.quote(f) for f in scan)}"))
    return parts, warn


def side_pick(project: Path, slots: dict, side: list[str], files: list[str], base, sub, container, task,
              warn: list[str]) -> list[tuple[str, str]]:
    """Side commands for a point run: the side direction's `verify.affected` picks them for the side files (frontend —
    `vitest related`, eslint on the files, build — only `--full`); no slot — all of them, with a warning: the whole
    side test suite runs on each point run (approaches/process/self-check.md, check runs)."""
    aff = slots.get("_side.affected")
    if not aff:
        dirs = [w for w in slots.get("_side.what", []) if not w.startswith("verify.commands")]
        warn.append(f"side checks run whole in a point run: {', '.join(dirs) or 'no side direction'} has no slot "
                    "verify.affected — every side test on each run")
        return [(c, c) for c in side]
    cmd = fill(aff["cmd"], project, base, sub, container, task)
    env = dict(os.environ, DF_VERIFY_COMMANDS=json.dumps(side, ensure_ascii=False))
    try:
        r = bounded(["sh", "-c", cmd], cwd=project, input="\n".join(files) + "\n", env=env)
        res = json.loads(r.stdout)
    except subprocess.TimeoutExpired:
        res = {"full": True, "reason": f"timeout {PART_TIMEOUT}s (DF_PART_TIMEOUT)"}
    except ValueError:
        res = {"full": True, "reason": f"failed (exit {r.returncode}): {r.stderr.strip()[:300]}"}
    if res.get("full"):
        warn.append(f"side checks ({aff['dir']}) — all: {res.get('reason', 'no reason given')}")
        return [(c, c) for c in side]
    if res.get("reason"):
        warn.append(f"side checks ({aff['dir']}): {res['reason']}")
    out = []  # a picked command — {"from": source, "cmd": picked}, a command kept whole — the string
    for c in res.get("commands", []):
        if isinstance(c, str):
            out.append((c, c))
        elif isinstance(c, dict) and isinstance(c.get("cmd"), str):
            out.append((c["from"] if c.get("from") in side else c["cmd"], c["cmd"]))
    return out


DEP_COPY = {"vendor": ("autoload.php", "composer", "bin"), "node_modules": (".bin",)}  # the rest in them — symlinks


def dep_dirs(project: Path, sub) -> list[str]:
    """Folders whose dependencies a base copy needs: the root, `sub`, and a first-level folder holding its own
    `node_modules`/`vendor` (a client in `web/` next to a Go service)."""
    out = list(dict.fromkeys([".", sub or "."]))
    for d in list(out):
        base = project / d
        out += [str(Path(d) / c.name) for c in sorted(base.iterdir()) if c.is_dir() and not c.name.startswith(".")
                and c.name not in DEP_COPY and any((c / dep).is_dir() for dep in DEP_COPY)] if base.is_dir() else []
    return list(dict.fromkeys(out))


def base_copy(project: Path, base: str, sub, tmp: Path) -> str | None:
    """Copy of the base commit into tmp: a git working tree of the base (`git init`, the project's objects as
    `alternates` — nothing is written into the project's repository —, `read-tree`, `checkout-index`, `HEAD` at the base;
    a subproject prefix — the tree of the prefix, no `HEAD`): checks that call `git ls-files` work on it. Dependencies
    outside git — a real dir: the loader and command wrappers (`vendor/autoload.php`, `composer/`, `bin/`;
    `node_modules/.bin`) — copies, packages — symlinks: PHP resolves a symlink in `__DIR__`, and a loader via a
    symlinked `vendor` would load project classes from the working tree. Untracked `.env*` — copies (test
    environment). Error — as text."""
    prefix = git(project, "rev-parse", "--show-prefix").strip().rstrip("/")
    base = fork(project, base)
    common = Path(git(project, "rev-parse", "--git-common-dir").strip())
    objects = (common if common.is_absolute() else project / common).resolve() / "objects"
    steps = [["git", "init", "-q", str(tmp)], None, ["git", "-C", str(tmp), "read-tree", f"{base}:{prefix}" if prefix else base],
             ["git", "-C", str(tmp), "checkout-index", "-a", "-f", "-u"]]
    if not prefix:
        steps.append(["git", "-C", str(tmp), "update-ref", "HEAD", base])
    for step in steps:
        if step is None:  # the project's objects are read through alternates: the copy is cheap
            (tmp / ".git" / "objects" / "info").mkdir(parents=True, exist_ok=True)
            (tmp / ".git" / "objects" / "info" / "alternates").write_text(f"{objects}\n", encoding="utf-8")
            continue
        r = subprocess.run(step, cwd=project, capture_output=True, text=True)
        if r.returncode:
            return f"copy of base {base}: git {step[1] if step[1] != '-C' else step[3]} exit {r.returncode} — {r.stderr.strip()[:200]}"
    for d in dep_dirs(project, sub):
        src_d, dst_d = project / d, tmp / d
        if not dst_d.is_dir():
            continue
        for dep, copied in DEP_COPY.items():
            src = src_d / dep
            if not src.is_dir() or (dst_d / dep).exists():
                continue
            (dst_d / dep).mkdir()
            for item in src.iterdir():
                if item.name in copied:
                    if item.is_dir():
                        shutil.copytree(item, dst_d / dep / item.name, symlinks=True)
                    else:
                        shutil.copy2(item, dst_d / dep / item.name)
                else:
                    (dst_d / dep / item.name).symlink_to(item.resolve())
            for f in (dst_d / dep / "composer").glob("*.php"):  # map with absolute paths — point to the copy
                text = f.read_text(encoding="utf-8", errors="replace")
                if str(src_d.resolve()) in text:
                    f.write_text(text.replace(str(src_d.resolve()), str(dst_d)), encoding="utf-8")
        for env in src_d.glob(".env*"):
            if env.is_file() and not (dst_d / env.name).exists():
                shutil.copy2(env, dst_d / env.name)
    return None


def real_deps(project: Path, sub, tmp: Path) -> None:
    """Dependencies of a base copy for a container — real copies, not symlinks (a host path does not exist there)."""
    for dep in DEP_COPY:
        for d in dep_dirs(project, sub):
            link = tmp / d / dep
            if link.is_dir():
                shutil.rmtree(link)
                shutil.copytree(project / d / dep, link, symlinks=True)


def base_temp(project: Path, prefix: str, container) -> Path:
    """Temp dir of a base copy: for a container — inside the project (mounted), else the system temp dir."""
    parent = work_path(project, "tmp") if container else None
    if parent:
        parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=parent))


def stand_drop(container, tmp: Path) -> None:
    """A base copy synced to the stand — removed there too."""
    for host, inside in list(STAND["dirs"].items()):
        if host == tmp or tmp in host.parents:
            subprocess.run(["docker", "exec", container, "rm", "-rf", inside], capture_output=True)
            del STAND["dirs"][host]


def base_failures(project: Path, base: str, parts: list[tuple[str, str, list[str]]], sub, fail_re, log,
                  container=None, journal: dict | None = None) -> tuple[set, list[str]]:
    """Lazy base: failed parts [(command, its failures in the tree)] run again on a copy of the base commit in a temp dir
    (`base_copy`); the analyzer there — over the whole project, as with `--baseline`. Returns the copy's failures and the
    reasons a part was not checked: it did not start on the copy, failed as a whole (only «exit N») or failed where it
    passed in the tree (different environment) — its failures are not «inherited» but «base not taken». `container` —
    the copy inside the project (mounted), dependencies copied, stack commands run in the container as in the tree.
    `journal` — a dict filled for the check journal (`checks.jsonl` is committed): `notes` — the same reasons without the
    part's output tail (its exit code and error class only: the tail carries machine paths and user names), `error` —
    the copy did not come up at all (the base is not judged)."""
    jr = journal if journal is not None else {}
    jr.update(notes=[], error=None)
    tmp = base_temp(project, "jdi-base-", container)
    try:
        err = base_copy(project, base, sub, tmp)
        if err:
            nt = en("selfcheck.base-not-taken")
            jr.update(notes=[f"{nt}: {err.split(' — ')[0]}"], error=err.split(" — ")[0])
            return set(), [f"{nt}: {err}"]
        if container:
            real_deps(project, sub, tmp)
        cwd = tmp / sub if sub and (tmp / sub / "composer.json").is_file() else tmp
        found, notes = set(), []
        for name, cmd, tree in parts:
            # the project path → the copy; the framework path (a copy inside the project, `.jdi/framework`) stays
            # (tokens first: the copy for a container is inside the project, its path starts with the project's)
            keep, qp, pp = "\0DF\0", "\0QP\0", "\0PP\0"
            c = cmd.replace(str(DF), keep).replace(shlex.quote(str(project)), qp).replace(str(project), pp)
            c = c.replace(qp, shlex.quote(str(tmp))).replace(pp, str(tmp)).replace(keep, str(DF))
            lint = "lint.py" in c
            if lint:
                c = re.sub(r"\s+--base\s+\S+", "", c)
            log.write("[base — commit copy]\n")
            res = run_part(name, c, cwd, container, log, fail_re)
            got = {f.replace(str(tmp), str(project)) for f in res["failures"]}
            named = {f for f in got if not EXIT_CODE.search(f)}
            nt = en("selfcheck.base-not-taken")
            why = tail(" ".join(" ".join(res.get("tail") or []).split()), 240)  # the cause — console and log only
            cls = FAILURE_CLASS.match(((res.get("tail") or [""])[-1]).strip())  # the journal: exit code and error class
            how = f"exit {res.get('code')}" + (f", {cls.group(1)}" if cls else "")
            if res["missing"]:
                notes.append(f"{nt}: {res['name']} did not start on the copy" + (f" — {why}" if why else ""))
                jr["notes"].append(f"{nt}: {res['name']} did not start on the copy ({how})")
            elif res["code"] and not named:
                notes.append(f"{nt}: {res['name']} failed as a whole on the copy (exit {res['code']}; environment?)" + (f" — {why}" if why else ""))
                jr["notes"].append(f"{nt}: {res['name']} failed as a whole on the copy ({how}; environment?)")
            elif not lint and named - set(tree):  # analyzer on the copy covers the whole project, extra there is normal
                notes.append(f"{nt}: {res['name']} failed on the copy where it passed in the tree "
                             f"({len(named - set(tree))}; the copy's environment differs)")
                jr["notes"].append(notes[-1])
            else:
                found |= named
        return found, notes
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if container:
            stand_drop(container, tmp)


TEST_PATH = leaks.TEST_PATH  # a test file — one definition, `tools/guard/leaks.py`


def test_run(cmd: str, name: str, cwd: Path, container, log, fail_re) -> tuple[str, dict]:
    """(state, part): state — «fails» (by the test), «passes», «broken» (fails not by the test: build, panic as a whole),
    «absent» (the test did not run), «missing» (the command did not start)."""
    res = run_part(part_name(cmd), cmd, cwd, container, log, fail_re)
    if res["missing"]:
        return "missing", res
    log.flush()
    text = Path(log.name).read_text(encoding="utf-8", errors="replace")
    log_text = text[text.rfind("$ " + cmd):].split("\n", 1)[-1]  # without the command line (it names the test)
    ran = name in log_text or re.search(r"OK \([1-9]\d* tests?|Tests: [1-9]", log_text)
    if res["code"] == 0:
        return ("passes" if ran else "absent"), res
    by_name = (any(name in f for f in res["failures"]) and not any("build failed" in f for f in res["failures"])
               and not re.search(r"^panic: |Fatal error|Error: Class .* not found", log_text, re.M))
    return ("fails" if by_name else "broken"), res


def test_file_of(project: Path, name: str, tests: list[str]) -> str | None:
    """The file holding the bug test: the first of the diff's test files naming it, else a tracked test file naming it
    (`git grep`); none — None."""
    key = test_key(name)
    word = re.compile(rf"(?<![\w$]){re.escape(key)}(?![\w$])")
    decl = re.compile(rf"\b(?:func|function|def)\s+(?:\([^)]*\)\s*)?{re.escape(key)}\s*\(")

    def pick(files: list[str]) -> str | None:  # a declaration of the test first, then a whole-word mention
        texts = {}
        for f in files:
            try:
                texts[f] = (project / f).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
        return (next((f for f, t in texts.items() if decl.search(t)), None)
                or next((f for f, t in texts.items() if word.search(t)), None))

    found = pick(tests)
    if found:
        return found
    r = subprocess.run(["git", "grep", "-l", "-F", key], cwd=project, capture_output=True, text=True)
    return pick([f for f in r.stdout.splitlines() if TEST_PATH.search(f) and not f.startswith(SKIP)])


def test_key(name: str) -> str:
    """The searchable part of a test name: a Go subtest `TestA/case` — `TestA`; a PHPUnit filter `Class::testX` — `testX`;
    a regex anchor or a vitest title — as given."""
    key = name.strip().strip("^$")
    if "::" in key:
        key = key.rsplit("::", 1)[-1]
    if re.match(r"(?:Test|Benchmark|Fuzz|Example)\w*/", key):
        key = key.split("/", 1)[0]
    return key


def test_slots(project: Path, test_file: str, module, slots: dict) -> tuple:
    """(module, slots) the bug test runs by: a direction off the stack chain whose folder holds the test file (`web/` —
    the folder of its `suggest` file `package.json`) — its chain's slots; otherwise the stack's (`stack_slots`)."""
    allm = manifests()
    names, _ = project_modules(project, allm)
    on = set(chain(module, allm)) if module in allm else set()
    dirs = [n for n in names if allm.get(n, {}).get("kind") == "direction" and n not in on]
    if not dirs:
        return module, slots
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=project, capture_output=True, text=True)
    listed = r.stdout.splitlines() if r.returncode == 0 else []
    for d in dirs:
        pats = [x["file"] for x in allm[d].get("suggest", []) if isinstance(x, dict) and x.get("file")]
        if any(root != "." and test_file.startswith(root + "/") for root in folders_of(listed, pats)):
            own = {}
            for n in chain(d, allm):
                own.update(allm[n].get("slots", {}))
            return d, own
    return module, slots


def cmd_prefix(args) -> int:
    global PART_TIMEOUT
    project = Path(args.project).resolve()
    try:
        run_dir = task_tmp(project, args.task)  # the key checked before any write
    except ValueError as error:
        print(f"{en('selfcheck.not-run')}: {error}")
        return 2
    PART_TIMEOUT = part_timeout(project)
    try:
        module, slots, _ = stack_slots(project, args.module)
    except ValueError as error:
        print(error)
        return 2
    tests = sorted({f for f in changed(project, args.base) if TEST_PATH.search(f) and (project / f).is_file()})
    log_path = run_dir / f"checks-prefix-{hashlib.sha1(args.test.encode()).hexdigest()[:8]}.log"
    stamp = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")  # noqa: E731

    def not_run(why: str, files=()) -> int:  # a «not run» row: did not run is not «the fix is not accepted»
        print(f"{en('selfcheck.not-run')}: {why}")
        write_row(project, args.task, {"time": stamp(), "mode": "prefix", "module": module, "base": args.base,
                                       "test": args.test, "code": 2, "status": "not-run", "reason": why,
                                       "files": list(files)})
        return 2
    test_file = test_file_of(project, args.test, tests)
    if not test_file:
        return not_run(f"test {args.test} not found in the test files (the diff since {args.base}, then the repository) — "
                       "check the name (bug.md, «Test»)")
    module, slots = test_slots(project, test_file, module, slots)
    cmds = slots.get("verify.test", [])
    if not cmds:
        return not_run(f"module {module or '—'} (test {test_file}) has no slot verify.test — run the bug test on a copy of "
                       "the base by hand (bugfix.md, «Check before the fix») or write «did not run»", [test_file])
    if integration_files(project, slots, [test_file]) and not args.container:  # the environment — as `--integration`
        empty, down = integration_env_missing(project, slots, [test_file]), services_down(slots)
        if empty or down:
            return not_run((f"{', '.join(empty)} empty in the environment — set the test DB as for `--integration` "
                            "(testing.md, «Infrastructure for the run»)" if empty else f"{', '.join(down)} does not answer")
                           + " and repeat", [test_file])
    fail_re = [re.compile(x, re.M) for x in slots.get("verify.failures", [])]
    STAND["cmd"] = fill(slots["verify.stand"][0], project, args.base, args.sub, args.container) if slots.get("verify.stand") else None
    folder = str(Path(test_file).parent)
    data_dir = re.compile(r"(^|/)(testdata|fixtures?|__fixtures__|__snapshots__)/")
    # the bug test's package only: other test files of the diff, rewritten for the fix's new signatures, do not build on
    # the base — they would make the copy «broken»; its data folders go along
    copied = sorted({test_file} | {f for f in tests if str(Path(f).parent) == folder
                                   or f.startswith(folder + "/") and data_dir.search(f[len(folder):])})
    cwd_of = lambda root: root / args.sub if args.sub and (root / args.sub / "composer.json").is_file() else root  # noqa: E731
    # a copy for a container — inside the project (mounted), dependencies copied, not linked (autoload would run the tree)
    tmp = base_temp(project, "jdi-prefix-", args.container)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with lock(project, task=args.task, refused=lambda why: not_run(why, [test_file])), \
                contextlib.ExitStack() as opened:
            log_path.parent.mkdir(parents=True, exist_ok=True)  # the room check may have trimmed the empty folder
            log = opened.enter_context(log_path.open("w", encoding="utf-8"))
            err = base_copy(project, args.base, args.sub, tmp)
            if not err and args.container:
                real_deps(project, args.sub, tmp)
            if err:
                return not_run(err, copied)
            for f in copied:
                (tmp / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(project / f, tmp / f)
            cmd = fill(cmds[0], project, args.base, args.sub, args.container, args.task)
            for key, value in (("placeholder.test", args.test), ("placeholder.test_dir", folder),
                               ("placeholder.test_file", shlex.quote(test_file))):
                for ph in forms(key):
                    cmd = cmd.replace(ph, value)
            log.write(f"[before the fix — copy of {args.base} + the bug test's package files: {', '.join(copied)}]\n")
            before, rb = test_run(cmd, args.test, cwd_of(tmp), args.container, log, fail_re)
            symptom_ok = not args.symptom or args.symptom in Path(log_path).read_text(encoding="utf-8", errors="replace")
            log.write("[after the fix — working tree]\n")
            after, ra = test_run(cmd, args.test, cwd_of(project), args.container, log, fail_re)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if args.container:
            stand_drop(args.container, tmp)
    tests = copied
    if "missing" in (before, after):
        why, code = f"{en('selfcheck.not-run')}: the command did not start ({cmd}) — write «did not run» in bug.md", 2
    elif before == "absent" or after == "absent":
        why, code = (f"{en('selfcheck.not-run')}: test {args.test} did not run ({'before' if before == 'absent' else 'after'} "
                     f"the fix; {test_file}) — check the name"), 2
    elif before == "passes":
        why, code = f"{args.test} passes before the fix — it does not reproduce the bug: back to bugfix.md, item 2", 1
    elif before == "broken":
        why, code = (f"{args.test} fails before the fix not by an assertion ({'; '.join(rb['failures'][:3])}) — back to "
                     "bugfix.md, item 2; a failure of the copy's environment — «did not run»"), 1
    elif not symptom_ok:
        why, code = f"{args.test} fails before the fix without the symptom «{args.symptom}» — back to bugfix.md, item 2", 1
    elif after != "passes":
        why, code = f"{args.test} {after} after the fix — the fix does not fix it", 1
    else:
        why, code = f"{args.test}: fails before the fix, passes after — accepted", 0
    row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": "prefix", "module": module,
           "base": args.base, "test": args.test, "before": before, "after": after, "code": code, "log": log_path.name,
           "files": tests}
    write_row(project, args.task, row)
    print(f"{why}; log — {log_path}")
    return code


class _Held:
    """The project's run lock file and the machine slots this run holds; closing releases both."""

    def __init__(self, own, slot):
        self.own, self.slot = own, slot

    def close(self):
        self.slot.close()
        self.own.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def lock(project: Path, mode: str = "", task: str | None = None, refused=None):
    """One run per project (a queue of parallel agents, one test DB), the room on the machine (`machine.before_heavy`:
    disk, load, memory), then one of the machine slots (`lock.heavy`): runs of different projects and copies on one
    machine wait for each other instead of loading it all at once. The holder lines carry the mode, task and copy.
    A refusal calls `refused(reason)` (the run's `not-run` row) before exit 2."""
    tag = mode or "check"
    own = machlock.wait_lock([machlock.project_lock(project)],
                             "waiting: another check run of this project is in progress",
                             "another check run of this project holds the lock",
                             machlock.owner_line(tag, PART_TIMEOUT, task, project))
    code, lines = machine.before_heavy(project, "run")
    for line in lines:
        print(line, flush=True)
    if code:
        own.close()
        print(f"{en('selfcheck.not-run')}: {lines[-1]}", flush=True)
        if refused:
            refused(lines[-1])
        sys.exit(2)
    try:
        slot = machlock.heavy(tag, task=task, copy=project, limit=PART_TIMEOUT)
    except machlock.MachineBusy as busy:
        own.close()
        print(f"{en('selfcheck.not-run')}: {busy.line}", flush=True)
        if refused:
            refused(busy.line)
        sys.exit(2)
    return _Held(own, slot)


def not_a_repo(project: Path) -> str | None:
    """The check root is not inside a git repository (a multi-repo project folder): the line naming the service
    repositories to run from — base, diff and the journal need one; inside a repository — None."""
    if subprocess.run(["git", "-C", str(project), "rev-parse", "--git-dir"], capture_output=True).returncode == 0:
        return None
    sys.path.insert(0, str(DF / "tools" / "context"))
    import pack  # noqa: E402 — nested repositories, as the plan reads its paths
    repos = pack.nested_repos(project)
    where = ", ".join(str(project / r) for r in repos) or "none found"
    return (f"{project} is not a git repository — run selfcheck.py from the service repository root (`Paths from:` of the "
            f"plan header; nested repositories: {where}) with the files from it (approaches/process/self-check.md)")


def settings_selfcheck(project: Path) -> dict:
    """`selfcheck` of `.jdi/settings.json` — through its owner (`tools/modules/settings.py`)."""
    import settings  # noqa: PLC0415 — tools/modules is on the path
    return settings.section(project, "selfcheck")


SLOW_GROWTH = 1.5  # the median of the last full runs over the first ones — «checks slow down»
TIME_BASE = "time-base"  # a checks.jsonl row: growth counts from the full runs after the last one
SELECT_WINDOW = 10  # the last narrow (`--files`) runs of the project the picking signal looks at
SELECT_FULL = 0.5  # the share of them the stack's picker sent to the full run — over it, «narrow runs go full»


def select_signal(project: Path) -> str | None:
    """«Narrow runs go full» (testing.md#check-budget): over SELECT_FULL of the last SELECT_WINDOW `--files` runs of every
    task's checks.jsonl had `affected: full` — a line with the three most frequent reasons (paths cut out, so one cause
    counts once) and what to do; fewer runs with the field (rows before it) — no signal. Reads the journals only."""
    runs = []
    for j in checks.project_check_journals(project / "docs" / "tasks"):
        for line in j.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("mode") == "files" and r.get("affected") in ("narrow", "full"):
                runs.append((str(r.get("time", "")), r))
    last = [r for _, r in sorted(runs, key=lambda x: x[0])[-SELECT_WINDOW:]]
    full = [r for r in last if r["affected"] == "full"]
    if len(last) < SELECT_WINDOW or len(full) <= SELECT_FULL * len(last):
        return None
    causes = collections.Counter(re.sub(r"\S*[/\\]\S*|\S+\.\w{1,6}\b", "<file>", str(r.get("affected_why") or "no reason"))
                                 for r in full)
    top = "; ".join(f"{c} (×{n})" for c, n in causes.most_common(3))
    return (f"narrow runs go full: {len(full)} of the last {len(last)} --files runs ran every check; frequent reasons: {top} "
            f"— keep changes within a package, split a large service provider, or narrow the stack's picking rule "
            f"(approaches/process/testing.md#check-budget)")


def load_avg() -> float | None:
    """The 1-minute load average; none on a system without it."""
    try:
        return round(os.getloadavg()[0], 1)
    except (OSError, AttributeError):
        return None


def loaded(r: dict) -> bool:
    """A run under load: its load average over its cores at the start (after the run lock) or, less its own parallelism
    (`par`, its own load), at the end; a row without them — not loaded."""
    n, (start, end) = r.get("cpus"), ((r.get("load") or []) + [None, None])[:2]
    return bool(n) and (start is not None and start > n or end is not None and end > n + (r.get("par") or 0))


def run_kind(mode: str) -> str | None:
    """Budget key of a run (`selfcheck.budget` of `.jdi/settings.json`, minutes): full / files, integration_ — prefixed."""
    if mode.startswith(("baseline", "integration-baseline")):
        return None
    return ("integration_" if mode.startswith("integration-") else "") + ("full" if "+full" in mode else "files")


def slow_lines(project: Path) -> list[str]:
    """Check time against the project's budget and its own first runs (testing.md#check-budget): the median of the
    last 3 full runs over the budget or over 1.5× the first 3 since the last `time-base` row — a line with the base and the
    likely cause; point runs — the median of the last 10 over the budget. Runs under load (`loaded`) are not in the
    medians — counted in the line; fewer than 3 clean runs — «too few clean runs», no signal. Durations — the parts'
    `sec` of every task's checks.jsonl."""
    budget = settings_selfcheck(project).get("budget") or {}
    runs: dict[tuple, list] = {}
    base = ""
    for j in checks.project_check_journals(project / "docs" / "tasks"):
        for line in j.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("mode") == TIME_BASE:
                base = max(base, str(r.get("time", "")))
                continue
            kind = run_kind(r.get("mode", "")) if isinstance(r, dict) and r.get("parts") else None
            if kind and r.get("code") in (0, 1) and not any(x.get("missing") for x in r["parts"]):
                runs.setdefault((kind, r.get("sub") or ""), []).append((r.get("time", ""), sum(x.get("sec") or 0 for x in r["parts"]) / 60, r))
    out = []
    for (kind, sub), xs in sorted(runs.items()):
        print_kind = kind.replace("_", " ") + (f" ({sub})" if sub else "")
        xs = sorted(xs, key=lambda x: x[0])
        busy = [x for x in xs if loaded(x[2]) and str(x[0]) > base]
        clean_rows = [x for x in xs if not loaded(x[2])]
        clean = [x[1] for x in clean_rows]  # the budget — over every clean run
        xs = [x for x in xs if not loaded(x[2]) and str(x[0]) > base]  # the growth — since the time base
        mins = [x[1] for x in xs]
        full = kind.endswith("full")
        if len(clean) < 3:
            if busy and full:
                out.append(f"check time: {print_kind} — too few clean runs ({len(clean)}), under load: {len(busy)}, "
                           f"median {statistics.median(x[1] for x in busy):.1f} min — no signal")
            continue
        last = statistics.median(clean[-3:] if full else clean[-10:])
        cap = budget.get(kind) if isinstance(budget.get(kind), (int, float)) else None
        first = statistics.median(mins[:3]) if full and len(mins) >= 6 else None
        over = cap is not None and last > cap and len(clean) >= (3 if full else 5)
        grew = first is not None and first > 0 and last > SLOW_GROWTH * first
        if not (over or grew):
            continue
        why = []
        integ = [x[2] for x in sorted((y for (k, _), ys in runs.items() if k == "integration_files" for y in ys), key=lambda y: y[0])][-20:]
        esc = sum(any(str(w).startswith("full run:") for w in r.get("warn", [])) for r in integ)
        if kind.startswith("integration") and integ and esc * 3 >= len(integ):
            why.append(f"{esc} of the last {len(integ)} point integration runs were over integration_full_over packages")
        why.append(f"{len(xs)} clean runs since " + (f"the time base {base[:10]}" if base else "the first")
                   if grew else f"{len(clean)} clean runs")
        if busy:
            why.append(f"under load: {len(busy)}, median {statistics.median(x[1] for x in busy):.1f} min")
        pk = grown(xs) if grew else slowest_pkgs(clean_rows[-1][2])
        if pk:
            why.append(pk)
        out.append(f"checks slow down: {print_kind} " + (f"{first:.1f} → " if first is not None else "") + f"{last:.1f} min"
                   + (f" (budget {cap} min)" if cap is not None else "") + "; " + ", ".join(why)
                   + " — propose a «test infrastructure» task to the user (approaches/process/testing.md#check-budget)")
    return out


def run_pkgs(r: dict) -> dict[str, float]:
    """{package: seconds} of a run — its parts' `pkgs` summed by package."""
    out: dict[str, float] = {}
    for p in r.get("parts") or []:
        for k, v in (p.get("pkgs") or {}).items():
            if isinstance(v, (int, float)):
                out[k] = out.get(k, 0.0) + v
    return out


def grown(xs: list) -> str:
    """The 3 packages grown most (seconds) from the first 3 runs to the last 3 (`xs` — (time, minutes, row), oldest
    first), each with the first run over 1.5× its base median — its date and commit; no package times — ''."""
    runs = [(x[0], x[2], run_pkgs(x[2])) for x in xs]
    if not any(p for _, _, p in runs):
        return ""
    def med(rs, k):
        vals = [p[k] for _, _, p in rs if k in p]
        return statistics.median(vals) if vals else None
    first, last = runs[:3], runs[-3:]
    rows = []
    for k in {k for _, _, p in runs for k in p}:
        a, b = med(first, k), med(last, k)
        if a is not None and b is not None and b > a:
            rows.append((b - a, k, a, b))
    out = []
    for _, k, a, b in sorted(rows, reverse=True)[:3]:
        since = next(((t, r) for t, r, p in runs[3:] if p.get(k, 0) > SLOW_GROWTH * a), None)
        out.append(f"{k} {a:.0f} → {b:.0f} s" + (f" (from {str(since[0])[:10]}"
                                                 + (f", {since[1]['head'][:8]}" if since[1].get("head") else "") + ")" if since else ""))
    return "grew most: " + "; ".join(out) if out else ""


def slowest_pkgs(r: dict) -> str:
    """The 3 slowest packages of a run — a budget signal without a growth base."""
    p = sorted(run_pkgs(r).items(), key=lambda x: -x[1])[:3]
    return "slowest: " + "; ".join(f"{k} {v:.0f} s" for k, v in p) if p else ""


def time_reset(project: Path, task: str) -> str:
    """A `time-base` row into the task's journal: check-time growth counts from the full runs after it."""
    write_row(project, task, {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": TIME_BASE})
    return f"check time: the time base set ({task}) — growth counts from the next full runs"


def integration_full_over(project: Path) -> int:
    """Affected packages above which an integration run is one full run: `selfcheck.integration_full_over` of the
    project's `.jdi/settings.json`, else 10."""
    try:
        v = settings_selfcheck(project).get("integration_full_over")
        return int(v) if v else 10
    except (OSError, ValueError, AttributeError, TypeError):
        return 10


def tree_digest(project: Path, base: str, sub) -> str:
    """The whole tree a full run checked: every file changed since the base (with dependency files) and HEAD."""
    return git(project, "rev-parse", "HEAD").strip()[:16] + ":" + run_hash(project, changed(project, base), sub)


def part_timeout(project: Path) -> int:
    """Seconds per part: `DF_PART_TIMEOUT`, else `selfcheck.part_timeout` of the project's `.jdi/settings.json`, else 1200."""
    if os.environ.get("DF_PART_TIMEOUT"):
        return int(os.environ["DF_PART_TIMEOUT"])
    try:
        v = settings_selfcheck(project).get("part_timeout")
        return int(v) if v and int(v) > 0 else 1200
    except (OSError, ValueError, AttributeError, TypeError):
        return 1200


def int_setting(project: Path, key: str) -> tuple[int | None, str | None]:
    """(value, error) of `selfcheck.<key>` of `.jdi/settings.json`: absent — (None, None); not an integer ≥ 1 (0, «abc»,
    negative, true) — (None, the refusal line)."""
    try:
        raw = settings_selfcheck(project).get(key)
    except (OSError, ValueError, AttributeError, TypeError):
        raw = None
    if raw is None:
        return None, None
    ok = (isinstance(raw, int) and not isinstance(raw, bool)) or (isinstance(raw, str) and raw.strip().isdigit())
    if ok and int(raw) >= 1:
        return int(raw), None
    return None, f"selfcheck.{key}: expected an integer ≥ 1, got {json.dumps(raw, ensure_ascii=False)}"


def integration_p(project: Path) -> int:
    """Integration packages at once (`-p` of slot `verify.integration`, placeholder `<integration p>`):
    `selfcheck.integration_p` of the project's `.jdi/settings.json`, else 1 — one test DB for all packages; above 1 only
    with packages on their own DB copies (Go `structure.md#integration-parallel`). A wrong value — refused by `cmd_run`."""
    return int_setting(project, "integration_p")[0] or 1


GO_TIMEOUT = 600  # the test binary limit of `go test` without -timeout (10m): the floor of the default


def integration_history(project: Path, full: bool | None = None) -> list[dict]:
    """Green integration rows of every task's checks.jsonl, oldest first; `full` — only full (True) or point (False) runs."""
    out = []
    for j in checks.project_check_journals(project / "docs" / "tasks"):
        for line in j.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if (isinstance(r, dict) and str(r.get("mode", "")).startswith("integration-") and r.get("code") == 0
                    and r.get("parts") and (full is None or ("+full" in r["mode"]) == full)):
                out.append(r)
    return sorted(out, key=lambda r: r.get("time", ""))


GO_DURATION = re.compile(r"^(\d+)([smh]?)$")


def integration_timeout(project: Path, part_limit: int) -> tuple[str, int | None, str]:
    """(value, seconds — None when not a plain `N[s|m|h]`, source) of the test binary limit (`-timeout
    ${DF_INTEGRATION_TIMEOUT:-600s}` of slot `verify.integration`, the variable set for the run's parts unless the
    environment sets it): `DF_INTEGRATION_TIMEOUT` of the environment, else `selfcheck.integration_timeout`, else 2 × the
    median slowest package of the last 10 green integration runs (`slowest` of their parts — the pass lines' times), at
    least Go's own 10m, and always below the part limit (a hung package — Go's goroutine dump, not a killed part)."""
    env = os.environ.get("DF_INTEGRATION_TIMEOUT", "").strip()
    if env:
        m = GO_DURATION.match(env)
        return env, int(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600}[m.group(2)] if m else None, "env DF_INTEGRATION_TIMEOUT"
    v, _ = int_setting(project, "integration_timeout")
    if v:
        return f"{v}s", v, "selfcheck.integration_timeout"
    below = max(1, part_limit - max(60, part_limit // 10))  # the dump and the report fit before the part is killed
    slow = [max(p["slowest"] for p in r["parts"] if p.get("slowest")) for r in integration_history(project)[-10:]
            if any(p.get("slowest") for p in r["parts"])]
    if slow:
        med = statistics.median(slow)
        t = min(max(GO_TIMEOUT, round(2 * med)), below)
        return f"{t}s", t, f"default: 2 × the median slowest package {med} s of {len(slow)} green runs, at least {GO_TIMEOUT}, below the part limit"
    t = min(GO_TIMEOUT, below)
    return f"{t}s", t, f"default: Go's {GO_TIMEOUT} s (no package times in checks.jsonl), below the part limit"


def integration_part_timeout(project: Path, full: bool) -> tuple[int, str]:
    """(seconds, source) of an integration part: `DF_PART_TIMEOUT` or `selfcheck.part_timeout`, else the larger of 1200
    and 1.5 × the median of the slowest part of the last 5 green integration runs of the same kind (full or point); no
    history — 1200."""
    if os.environ.get("DF_PART_TIMEOUT"):
        return int(os.environ["DF_PART_TIMEOUT"]), "DF_PART_TIMEOUT"
    v, _ = int_setting(project, "part_timeout")
    if v:
        return v, "selfcheck.part_timeout"
    secs = [max(p.get("sec") or 0 for p in r["parts"]) for r in integration_history(project, full)[-5:]]
    if secs:
        med = statistics.median(secs)
        return max(1200, round(1.5 * med)), f"default: 1.5 × median {med} s of {len(secs)} green {'full' if full else 'point'} runs, at least 1200"
    return 1200, "default: no green integration runs in checks.jsonl"


def integration_params(project: Path) -> str:
    """What an integration run depends on besides the tree and the framework: the settings behind `-p` and `-timeout`
    (the slot itself, `-count=1` included, is in the framework stamp)."""
    s = settings_selfcheck(project)
    return hashlib.sha1(json.dumps([s.get("integration_p"), s.get("integration_timeout")]).encode()).hexdigest()[:8]


def integration_tree(project: Path, base: str, sub) -> str:
    """Skip key of an integration run: the whole tree changed since the base (`tree_digest`) and `integration_params`."""
    return tree_digest(project, base, sub) + ":" + integration_params(project)


def cmd_run(args):
    global PART_TIMEOUT
    project = Path(args.project).resolve()
    PART_TIMEOUT = part_timeout(project)
    why = not_a_repo(project) or untrusted(project, project / args.sub if args.sub else None,
                                            *[project / f for f in args.files or []])
    if why:
        print(f"{en('selfcheck.not-run')}: {why}")
        return 2
    try:
        run_dir = task_tmp(project, args.task)  # the key checked before any write: logs and the journal follow it
    except ValueError as error:
        print(f"{en('selfcheck.not-run')}: {error}")
        return 2
    if args.integration and args.baseline:
        sys.exit("--integration and --baseline do not run together: the base is by verify.commands")
    if args.integration:  # a wrong -p silently became 1: a 50-minute strictly sequential run — refuse before any test
        bad = [e for k in ("integration_p", "integration_timeout") for e in [int_setting(project, k)[1]] if e]
        if bad:
            print("; ".join(bad) + " — fix .jdi/settings.json and repeat")
            return 2
    try:
        module, slots, pick = stack_slots(project, args.module)
    except ValueError as error:
        print(error)
        return 2
    own = args.task if slots.get("_result_scope") else None  # the result — in docs/tasks
    if args.baseline:
        if changed(project, args.base):
            print("the red base is taken on a tree without changes since the base — the tree is already changed; "
                  f"{en('selfcheck.base-not-taken')}: write «{en('selfcheck.no-red-base')}» in the report")
            return 2
        files, mode = [], "baseline"
    elif args.files:
        if joined(project, args.files):
            return 2
        files, mode = expand(project, args.files), "files"
        gone = set(git(project, "diff", "--name-only", "--diff-filter=D", fork(project, args.base), "--", ".").split("\n"))
        # created on the branch, then deleted (not in --base): tracked in HEAD or the index, absent in the tree
        gone |= set(git(project, "ls-files", "--deleted", "--", ".").split("\n"))
        gone |= {f for f in set(git(project, "diff", "--name-only", "--diff-filter=D", "HEAD", "--", ".").split("\n")) if f}
        prefix = git(project, "rev-parse", "--show-prefix").strip()
        gone.discard("")
        under = lambda d: sorted(g.removeprefix(prefix) for g in gone if g.startswith(prefix + d + "/"))  # noqa: E731
        files = sorted({x for f in files for x in ([f] if (project / f).exists() or prefix + f in gone or not under(f) else under(f))})
        outside = [f for f in files if f.startswith("..") or not ((project / f).exists() or prefix + f in gone)]
        if outside:
            print("file outside the project (not in the project and not deleted since --base; path — from the project root): " + ", ".join(outside[:10]))
            return 2
    else:
        files, mode = changed(project, args.base, own), "diff"
    if args.full and mode != "baseline":
        mode += "+full"
    if args.integration:
        mode = "integration-" + mode
    # the form first — the hash is of the formatted files; only on `--format` (a writer: developer, QA) — a reviewer
    # without the flag edits no project file
    if args.format and module and files and mode != "baseline" and not args.integration:
        for line in format_files(project, slots, files, args.sub, args.container):
            print(line, flush=True)
    digest = run_hash(project, files, args.sub) if files else git(project, "rev-parse", "HEAD").strip()[:16]
    history = chain_rows(rows(project, args.task), module, slots)
    stamp = framework_stamp(project, args.integration, module)
    itg_tree = integration_tree(project, args.base, args.sub) if args.integration else None
    if not args.force and args.integration:  # a green full integration run on the same whole tree covers any scope
        tree = itg_tree
        r = next((r for r in reversed(history) if r.get("full_tree") == tree and r.get("code") == 0
                  and r.get("base") == args.base and r.get("framework") == stamp
                  and not any(p.get("skipped") for p in r.get("parts", []))), None)
        if r:
            print(f"{en('selfcheck.already')} {r['time']}: a full integration run on the same tree — "
                  f"{en('selfcheck.green')}, not repeating")
            return 0
    if not args.force and mode != "baseline":
        for r in reversed(history):
            # a full run covers a narrow one of the same scope; --files with all changed files is the same as the diff
            narrow = lambda m: m.replace("files", "diff")  # noqa: E731
            same_scope = narrow(r.get("mode", "")) in (narrow(mode), narrow(mode) + "+full")
            skipped_before = any(p.get("skipped") for p in r.get("parts", []))  # the environment is not in the hash: a DB may have appeared
            if (same_scope and r.get("files") == files and r.get("hash") == digest and r.get("code") == 0
                    and r.get("base") == args.base and r.get("sub") == args.sub and not skipped_before
                    and r.get("framework") == stamp  # a framework update — new rules check again
                    and (not args.integration or r.get("itg_tree") == itg_tree)):  # integration: the whole tree, -p, -timeout
                print(f"{en('selfcheck.already')} {r['time']} on the same content ({r['mode']}, {len(files)} files) — "
                      f"{en('selfcheck.green')}, not repeating")
                for p in r.get("parts", []):
                    if p.get("eyes"):
                        print(f"{p['name']}: remaining — check by eye, {len(p['eyes'])} items: list — in "
                              f"{journal(project, args.task)}, row of {r['time']}, field eyes")
                return 0
    def not_run(why: str) -> int:  # a «not run» row: the gate reads it as «nothing run — say so in the report»
        row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": mode, "module": module,
               "base": args.base, "sub": args.sub, "files": files, "hash": digest, "framework": stamp, "code": 2, "status": "not-run",
               "reason": why, "failures": [], "new": [], "parts": [], "warn": []}
        write_row(project, args.task, row)
        return 2

    if not module:
        print("no stack module, direction or project commands (verify.commands in .jdi/modules.json, core/contract.md, "
              "no stack module) — no check commands: «did not run», checks by the checklist by eye")
        return not_run("no stack module, direction or project commands")
    if args.integration and not slots.get("verify.integration"):
        print(f"module {module} has no slot verify.integration — integration tests are part of verify.commands: "
              "run without --integration (DB — from env variables)")
        return 2
    spare = {fill(c, project, args.base, args.sub, args.container, args.task): fill(fallback(c), project, args.base, args.sub,
                                                                                args.container, args.task)
             for c in slots.get("verify.commands", []) if fallback(c)}
    picked = {} if mode == "files" else None  # a narrow run: the affected picking goes into its row
    parts, warn = plan(project, slots, files, args.full or mode == "baseline", args.base, args.sub, args.container,
                       args.no_install, mode == "baseline", args.integration, args.task, picked)
    warn = pick + warn
    pin = (picked or {}).pop("_inputs", {})  # inputs of the picked commands — into the part rows
    if args.integration and not parts:
        print(f"no affected integration tests — {en('selfcheck.not-run')}")
        return not_run("no affected integration tests")
    if args.integration and not args.container:
        empty = integration_env_missing(project, slots, run_dirs(project, parts) if args.files else None)
        if empty:
            names = ", ".join(empty)
            print(f"integration tests not run: {names} empty in the environment — the tests need a separate test DB "
                  "(a running container from `docker ps` or your own throwaway one — testing.md, «Infrastructure for "
                  f"the run»); set it and repeat: `{empty[0]}=… selfcheck.py … --integration`. Not a red run of your change")
            return not_run(f"{names} empty — no test DB")
    if args.integration and not args.container:  # inside a container the addresses resolve there
        down = services_down(slots)
        if down:
            print(f"integration tests not run: {', '.join(down)} does not answer — start the service (`docker ps`) and "
                  "repeat. Not a red run of your change")
            return not_run(f"{', '.join(down)} does not answer")
    if not parts:
        print(f"module {module} has no check commands (slots verify.commands, lint) — «did not run»")
        return not_run(f"module {module} has no check commands")
    fail_re = [re.compile(x, re.M) for x in slots.get("verify.failures", [])]  # slot of the stack module
    skip_re = [re.compile(x) for x in slots.get("verify.skipped", [])]
    pass_re = [re.compile(x) for x in slots.get("verify.passed", [])]
    dur_re = [re.compile(x) for x in slots.get("verify.durations", [])]
    itg = [] if args.integration or mode == "baseline" else integration_files(project, slots, files)
    if itg:
        warn.append(f"files built only by the integration run ({len(itg)}: {', '.join(itg[:3])}) — tests in them are not "
                    "run here; the gate also needs `--integration` on them")
    # a subproject with its own composer.json (monorepo) — stack commands run in it; a psr-4 dir of a monolith — at the root
    cwd = project / args.sub if args.sub and (project / args.sub / "composer.json").is_file() else project
    if args.container:  # the project cannot host the gates — say so once, not a red run (self-check.md, «Running checks»)
        STAND["cmd"] = fill(slots["verify.stand"][0], project, args.base, args.sub, args.container) if slots.get("verify.stand") else None
        try:
            where = in_container(args.container, cwd)
        except (OSError, subprocess.CalledProcessError, ValueError) as e:
            print(f"gates not run: {e}; mount the project into the container (`tools/lint/lint.py php <project> --setup` picks it) and repeat, "
                  "or write «gates not run» in the report with the commands for the user: "
                  + "; ".join(c.split("  #")[0] for c in slots.get("verify.commands", [])))
            return not_run(f"gates not run: {e}")
        if STAND["dirs"]:
            warn.append(f"the project is not mounted into {args.container} — checked on a copy with the stand's vendor ({where}); "
                        "package versions are the stand's, within the project's constraints")
    itg_line = None
    if args.integration:  # the part limit by the run's kind (escalated to full by the picker — the full runs' history)
        PART_TIMEOUT, pt_src = integration_part_timeout(project, args.full or any(w.startswith("full run:") for w in warn))
        p_val, p_src = int_setting(project, "integration_p")[0], "selfcheck.integration_p"
        go_v, go_t, go_src = integration_timeout(project, PART_TIMEOUT)
        if not os.environ.get("DF_INTEGRATION_TIMEOUT", "").strip():
            ITG_ENV["DF_INTEGRATION_TIMEOUT"] = go_v
        itg_line = (f"integration: -p {p_val or 1} ({p_src if p_val else 'default'}), -timeout {go_v} ({go_src}), "
                    f"part limit {PART_TIMEOUT} s ({pt_src})")
        print(itg_line, flush=True)
        if go_t is not None and go_t >= PART_TIMEOUT:
            warn.append(f"-timeout {go_v} ≥ the part limit {PART_TIMEOUT} s: a hung package is killed by the part limit "
                        "without Go's goroutine dump — lower selfcheck.integration_timeout or raise selfcheck.part_timeout")
    held = lock(project, mode, args.task, refused=lambda why: not_run(why))
    load0 = load_avg()  # after the wait: the neighbours' load, not the queue's
    run_dir.mkdir(parents=True, exist_ok=True)  # the room check may have trimmed the empty folder
    log_path = run_dir / f"checks-{mode}-{digest[:8]}.log"  # one per run
    prune_logs(log_path, mode)
    results = []
    prog, labels, stop_tick = None, {}, None
    if args.full and not args.integration:  # a full run: one progress line per part (a repeated name — numbered)
        seen = collections.Counter()
        for name, cmd in parts:
            seen[name] += 1
            labels[cmd] = name if seen[name] == 1 else f"{name} #{seen[name]}"
        prog = progress.Progress("selfcheck-full", list(labels.values()))
        stop_tick = slow_tick(prog)
    with log_path.open("w", encoding="utf-8") as log:
        if itg_line:
            log.write(itg_line + "\n\n")
        for name, cmd in parts:
            print(f"$ {cmd}", flush=True)
            if prog:
                prog.start(labels[cmd])
            res = run_part(name, cmd, cwd, args.container, log, fail_re, skip_re, pass_re, dur_re)
            alt = spare.get(cmd)
            if res["missing"] and alt:  # main command missing in the project — the slot fallback
                print(f"  {en('selfcheck.not-run')} — fallback: $ {alt}", flush=True)
                res = run_part(part_name(alt), alt, cwd, args.container, log, fail_re, skip_re, pass_re, dur_re)
            results.append(res)
            if prog:
                prog.done(labels[cmd], res["code"], res["sec"])
            state = f"{en('selfcheck.not-run')}: {res['timeout']}" if res.get("timeout") else en("selfcheck.not-run") if res["missing"] else (
                "ok" if res["code"] == 0 else f"{en('selfcheck.red')} ({len(res['failures'])})")
            print(f"  {state}, {res['sec']} s", flush=True)
    if prog:
        stop_tick.set()
        print(prog.finish(), flush=True)
    base_rows = [r for r in history if r.get("mode") == "baseline"]
    known = set(base_rows[-1]["failures"]) if base_rows and mode != "baseline" else set()
    known |= {f for r in history if r.get("base") == args.base for f in r.get("inherited", [])}  # already checked against the base
    found = sorted({f for r in results for f in r["failures"]})
    new = [f for f in found if f not in known]
    inherited, lazy_note, jr, unjudged = [], None, {}, []
    if new and not base_rows and mode != "baseline" and not args.integration:  # lazy base: only what failed
        failed = [(r["name"], r["cmd"], r["failures"]) for r in results if set(r["failures"]) & set(new)]
        with log_path.open("a", encoding="utf-8") as log:
            at_base, notes = base_failures(project, args.base, failed, args.sub, fail_re, log, args.container, jr)
        lazy_note = "; ".join(notes) or None
        inherited = [f for f in new if f in at_base]
        new = [f for f in new if f not in at_base]
        if jr.get("error"):  # the copy did not come up: the reds are not judged, not declared new
            unjudged, new = new, []
    held.close()
    foreign, expected, breaks = [], [], []
    if mode.removeprefix("integration-").startswith("files"):  # developer in a shared tree: a failure in a foreign file is not theirs, does not hold the gate
        touched = set(changed(project, args.base, own)) - set(files)  # foreign — changed by others; untouched — own

        side_roots = [r for r in slots.get("_side.roots", []) if r != "."]

        def other(f):
            token = f.split(": ", 1)[-1].split(" ")[0].removeprefix("./")  # the first word of a failure — a path, if it is a file
            token = re.sub(r":\d+(?::\d+)?:?$", "", token)  # `file:line:` — the path
            if os.path.isabs(token):  # an absolute path of a side check — to the project's
                token = os.path.relpath(token, project)
            paths = {token, f"{args.sub}/{token}" if args.sub else token}
            paths |= {f"{r}/{token}" for r in side_roots}  # a side check run in its folder prints paths from it (`web/`)
            return bool(paths & touched)
        foreign = [f for f in new if other(f)]
        if foreign and not [f for f in new if f not in foreign and not f.endswith("[build failed]")]:
            foreign += [f for f in new if f.endswith("[build failed]")]  # the package did not build because of a foreign file
        new = [f for f in new if f not in foreign]
        breaks, covered, breaking = planned_breaks(project, args.task, files) if new else ([], [], [])
        own_rows = {x for t in own_row(project, args.task, files)[:1] if t for x in t.split("+")} if breaks else set()  # a group — its rows
        build_re = [re.compile(x) for x in slots.get("verify.build-errors", [])]
        if breaks:  # planned break (plan.md `builds after`): a failure in a file of the not-done fixing task is its;
            # a build error in a file this run does not own — the break surfacing elsewhere (an assignment to the
            # interface, the analyzer's whole-package stop, another task's run): expected, the final full run checks it
            breaker = any(b.split(" → ")[0] in own_rows for b in breaks)  # this run's task is the one breaking the build
            bdirs = break_dirs(breaking + covered)  # a build error naming a package of the break — the break's

            def surfaced(f):  # the break surfacing outside the run's own package: the breaking task's run, or a package
                if not any(rx.search(f) for rx in build_re) or own_package(f, files, args.sub):  # others are editing
                    return False
                return breaker or names_break(project, f, bdirs, args.sub) or any(
                    failed_file(f) in t or t.startswith(failed_file(f).rsplit("/", 1)[0] + "/") for t in touched)
            expected = [f for f in new if (outside_file(project, f, files, args.sub)
                        and any(planmd.overlap(planmd.segments(failed_file(f)), planmd.segments(c)) for c in covered))
                        or surfaced(f)]
            whole = lambda f: f.endswith("[build failed]") or EXIT_CODE.search(f)  # noqa: E731 — a package or a part as a whole
            if expected and not [f for f in new if f not in expected and not whole(f)]:
                expected += [f for f in new if whole(f)]
            new = [f for f in new if f not in expected]
        later = later_owners(project, args.task, files) if new else {}
        if later:  # a generated artifact (swagger.json) a not-done later task owns: it regenerates it — expected
            def owner(f):
                path = failed_file(f)
                return next((t for t, pats in later.items() if not_own(f, files, args.sub) and generated(project, path, args.sub)
                             and any(planmd.overlap(planmd.segments(path), planmd.segments(p)) for p in pats)), None)
            by_later = {f: owner(f) for f in new if owner(f)}
            expected += list(by_later)
            breaks += [f"{t} regenerates {failed_file(f)}" for f, t in by_later.items()]
            new = [f for f in new if f not in by_later]
        qa = qa_fixes(project, args.task) if new else []
        if qa and any(qa_hit(f"x: {f}", t) for f in files for t in qa):
            qa = []  # a run over the marked tests themselves — QA rewriting them: their failures are its own
        if qa:  # plan.md `fixed by QA: <tests>` — tests the change breaks by plan, rewritten in Phase 5
            by_qa = [f for f in new if not_own(f, files, args.sub) and any(qa_hit(f, t) for t in qa)]
            expected += by_qa
            breaks.append("fixed by QA") if by_qa else None
            new = [f for f in new if f not in by_qa]
    ran = [r for r in results if not r["missing"]]
    missing_parts = [r["name"] for r in results if r["missing"]]
    late = any(r.get("timeout") for r in results)  # a part out of time — not checked, not «new failures»
    unrun = own_unrun(files, args.sub, expected, {p for r in results for p in r.get("passed", [])}) \
        if expected and not new and pass_re else []
    code = 1 if new else 2 if late or missing_parts or unrun or unjudged else 0  # a mandatory part that did not run — never green
    if mode == "baseline":
        code = 2 if not ran or late else 0
    elif not ran:
        code = 2
    if args.integration and (args.full or any(w.startswith("full run:") for w in warn)) and "+full" not in mode:
        mode += "+full"  # escalated by the affected picker (over `integration_full_over` packages): it is the full run
    row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": mode, "module": module,
           "base": args.base, "base_sha": rev(project, fork(project, args.base)), "sub": args.sub, "log": log_path.name, "files": files,
           **({"itg_tree": itg_tree} if args.integration else {}),
           **({"full_tree": itg_tree} if args.integration and "+full" in mode else {}),
           "hash": digest, "framework": stamp, "code": code,
           "failures": found, "new": new, "foreign": foreign, "expected": expected, "inherited": inherited,
           "base_note": "; ".join(jr.get("notes") or []) or None,  # the journal is committed: no part output
           **({"base_error": jr["error"]} if jr.get("error") else {}),
           "parts": [{**{k: r[k] for k in ("name", "code", "sec", "missing", "eyes", "skipped", "slowest", "pkgs") if k in r},
                      **({"inputs": pin[r["cmd"]]} if r.get("cmd") in pin else {})} for r in results],
           "head": rev(project, "HEAD"),
           "warn": warn, "load": [load0, load_avg()], "cpus": os.cpu_count(), "par": int(cpus()), **(picked or {}),
           **({"status": "not-run", "reason": f"own tests not run: {', '.join(unrun[:5])} — the planned break "
               f"({', '.join(breaks[:3])}) stops their build"} if unrun else {})}
    write_row(project, args.task, row)
    for w in warn:
        print(f"warning: {w}")
    if "+full" in mode:
        for line in slow_lines(project):
            print(line)
    signal = select_signal(project) if picked else None
    if signal:
        print(signal)
    if mode == "baseline":
        print(f"red base: {len(found)} failures before edits" + "".join(f"\n  {f}" for f in brief(found, NEW_SHOWN)))
        return code
    if known & set(found):
        print(f"{en('selfcheck.inherited')} (red in the base too): {len(known & set(found))}")
    if inherited:
        print(f"{en('selfcheck.inherited')} (red on the copy of base {args.base} too, only failures checked): {len(inherited)}"
              + "".join(f"\n  {f}" for f in brief(inherited, INHERITED_SHOWN)))
    if lazy_note:
        print(f"base: {lazy_note}")
    for r in results:
        if r.get("eyes"):
            print(f"{r['name']}: remaining — check by eye, {len(r['eyes'])} items: list — in {log_path}, section «{EYES[0]}»")
    if [r for r in results if r["missing"]]:
        print(f"{en('selfcheck.not-run')}: " + ", ".join(r["name"] + (f" ({r['timeout']})" if r.get("timeout") else "")
                                                        for r in results if r["missing"]))
    skipped = [(r["name"], x) for r in results for x in r["skipped"]]
    if skipped:  # marker group — a test name or a number (PHPUnit summary «Skipped: 3»)
        n = sum(int(x) if x.isdigit() else 1 for _, x in skipped)
        print(f"{en('selfcheck.skipped')} tests: {n} (no DB or environment? — report what did not run)"
              + "".join(f"\n  {name}: {x}" for name, x in skipped[:FOREIGN_SHOWN] if not x.isdigit()))
    if foreign:
        print(f"{en('selfcheck.foreign')} (files not in --files, does not hold; to the report, a question to the orchestrator): {len(foreign)}"
              + "".join(f"\n  {f}" for f in brief(foreign, FOREIGN_SHOWN)))
    if expected:
        print(f"expected — planned break ({', '.join(dict.fromkeys(breaks))}: not done; plan.md `builds after`, «files» of a later "
              "task for a generated file), does not hold: "
              f"{len(expected)}" + "".join(f"\n  {f}" for f in brief(expected, EXPECTED_SHOWN)))
    if new:
        print(f"{en('selfcheck.new')}: {len(new)}" + "".join(f"\n  {f}" for f in brief(new, NEW_SHOWN)))
        for r in results:
            if set(r["failures"]) & set(new):
                print(f"--- {r['name']} (output lines with failures — one failure may have several; "
                      f"full — {log_path}):\n" + "\n".join(brief(r["tail"], NEW_SHOWN, 300)))
    same = next((r for r in reversed(history) if code == 1 and r.get("code") == 1 and r.get("files") == files
                 and r.get("hash") == digest and r.get("mode") == mode and r.get("framework") == stamp), None)
    if same:  # the fix round returned the same content — another round will not help
        print(f"{en('selfcheck.repeated')}: file content — as in the red run {same['time']} — no new round, "
              f"next step — models.py next (approaches/process/models.md, escalation)")
    verdict = en("selfcheck.green") if code == 0 else en("selfcheck.red") if code == 1 else (
        f"{en('selfcheck.base-not-taken')}: {jr['error']} — {len(unjudged)} reds are not judged" if unjudged
        else f"{en('selfcheck.not-run')}: {', '.join(missing_parts)} — not green, the rest ran" if ran and missing_parts
        else f"{en('selfcheck.not-run')}: {row['reason']} — not green; run again after "
             f"{', '.join(dict.fromkeys(b.split(' → ')[-1] for b in breaks if ' → ' in b)) or 'the break'} is done"
        if unrun else en("selfcheck.nothing-run"))
    print(f"{en('selfcheck.result')} {verdict}; "
          f"time — {round(sum(r['sec'] for r in results), 1)} s; journal — {journal(project, args.task)}")
    return code


DEVELOPER = "jdi-code"


MODULE_LIST = "module list not parsed"  # the gate's refusal when `gated_roles` fails


class ModuleListError(Exception):
    """The project's module list or a manifest on it does not parse: which roles the gate holds is unknown."""


def gated_roles(project: Path) -> set[str]:
    """Agents the role-finish gate holds: the developer and the performer of every `program` step of the project's
    direction chains (slot `chain`, `core/contract.md#chain`). ModuleListError — the list, a manifest or a chain does not
    parse (a `requires` without a module, broken JSON): not «not gated» — the caller refuses with the reason."""
    roles = {DEVELOPER}
    try:
        allm = manifests()
        names, _ = project_modules(project, allm)
        for c in {c for n in names if n in allm for c in chain(n, allm)}:
            for step in allm[c].get("slots", {}).get("chain", []):
                role, _, level = step.partition(":")
                if level == "program":
                    roles.add(role if role.startswith("jdi-") else f"jdi-{role}")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ModuleListError(str(error) or type(error).__name__) from error
    return roles


def short_files(project: Path, task: str) -> list[tuple[str, list[str]]]:
    """No plan.md rows: the `Files: a, b` line of `docs/tasks/<task>/state.md` (short path, `role-chain.md`, «Short path»),
    else of `bug.md` (`/jdi-fix`: the developer names its files in «Fix» — `bugfix.md`, «`bug.md`»)."""
    for name in ("state.md", "bug.md"):
        try:
            lines = (project / "docs" / "tasks" / task / name).read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for ln in lines:
            label, sep, rest = ln.partition(":")
            if sep and rest.strip() and any(label.strip(" -*#`").casefold() == f.casefold() for f in forms("plan.col.files")):
                pats = [p for f in planmd.split_files(rest.strip()) for p in planmd.expand(f)]
                if pats:
                    return [(name, pats)]
    return []


SHORT_MAX = 3  # `role-chain.md`, «Short path»: «up to 3 files of code (their tests do not count)»
USER_CHOICE = re.compile(r"short path — user's choice:.*\bfiles?\b|короткий путь — выбор пользователя:.*файл", re.I)


def short_size(project: Path, task: str) -> str | None:
    """Short path (no plan.md, the boundary — the state.md `Files:` line) over SHORT_MAX code files (tests, texts and the
    project doc, dependency manifests do not count — `route.py` `code_files`): the class only goes up — a fourth file is the full path (`role-chain.md`, «Short path»);
    the user's `--short` over the files sign (`answers.md` «short path — user's choice: files») — None."""
    folder = project / "docs" / "tasks" / task
    rows_ = [] if (folder / "plan.md").is_file() else short_files(project, task)
    if not rows_ or rows_[0][0] != "state.md":
        return None
    sys.path.insert(0, str(DF / "tools" / "route"))
    from route import code_files  # noqa: PLC0415 — the one «what counts as code» of the short path (route's `files` sign)
    code = [p for p in code_files(rows_[0][1]) if not p.startswith(SKIP)]
    try:
        chosen = USER_CHOICE.search((folder / "answers.md").read_text(encoding="utf-8"))
    except OSError:
        chosen = None
    if len(code) <= SHORT_MAX or chosen:
        return None
    return (f"short path is 1–3 files — full path: state.md «Files:» lists {len(code)} code files ({', '.join(code[:5])}); "
            "the class only goes up (role-chain.md, «Short path»)")


def cover(f: str, pats: list[str]) -> bool:
    return any(planmd.overlap(planmd.segments(f), planmd.segments(p)) for p in pats)


def own_row(project: Path, task: str, code: list[str]) -> tuple[str | None, list[str]]:
    """(plan.md task id, its «files») covering most of the edits; the row in a group of `plan.py groups` (small rows of one
    package and wave — one agent, planning.md «Team») — the group: ids joined by «+», files of all its rows; short path —
    ("state.md", `Files:`); none — (None, [])."""
    path = project / "docs" / "tasks" / task / "plan.md"
    try:
        text = path.read_text(encoding="utf-8")
        rows_ = [(tid, pats) for tid, pats, _ in planmd.parse(text) if pats]
        grouped = planmd.groups(text)
    except OSError:
        rows_, grouped = [], []
    rows_ = rows_ or short_files(project, task)
    if not rows_ or not code:
        return None, []
    tid, pats = max(rows_, key=lambda r: sum(cover(f, r[1]) for f in code))
    g = next((g for g in grouped if tid in g), None)
    if g:
        by_id = dict(rows_)
        return "+".join(g), [p for x in g for p in by_id.get(x, [])]
    return tid, pats


def scope(project: Path, task: str, files: list[str]) -> str | None:
    """Developer files outside its `plan.md` row (`approaches/process/planning.md`, «Team»): the row whose «files» cover
    most of the edits is the task; a test next to a covered file (same folder or name + Test/_test) is allowed. No plan,
    rows — the short path's `Files:` line of state.md; no row covering an edit (fix mode, files as text) — None."""
    code = [f for f in files if not f.startswith(SKIP)]
    tid, pats = own_row(project, task, code)
    mine = [f for f in code if cover(f, pats)]
    if not mine:
        return None
    stem = lambda f: re.sub(r"(?:_test|Test|\.test)$", "", Path(f).stem)  # noqa: E731
    near = {str(Path(f).parent) for f in mine} | {stem(f) for f in mine}
    out = [f for f in code if f not in mine
           and not (planmd.TEST_FILE.search(f) and (str(Path(f).parent) in near or stem(f) in near))]
    where = f"{tid} «Files»" if tid in ("state.md", "bug.md") else f"plan.md task {tid}"
    return f"edited outside the files of {where}: {', '.join(out[:5])}" if out else None


def gate(project: Path, task: str, files, agent: str | None = None, fix_review: bool = False, module=None) -> tuple[bool, str]:
    """(pass, reason): a run covering the files is green and taken from their current content; files built only by the
    integration run (slot `verify.integration-files`) — also an `--integration` run. `agent` — the role finishing: not in
    `gated_roles` — pass; the developer — also its files within its `plan.md` row (`scope`); a direction performer —
    its result in docs/tasks/<task>/ is the run input."""
    if agent:
        try:
            roles = gated_roles(project)
        except ModuleListError as error:
            return False, f"{MODULE_LIST}: {error} — fix .jdi/modules.json or the module's module.json and repeat"
        if agent not in roles:
            return True, "role not gated"
    try:
        module, slots, _ = stack_slots(project, module, agent or DEVELOPER)
    except ValueError as error:
        return False, str(error)
    own = f"docs/tasks/{task}/" if slots.get("_result_scope") else None
    files = sorted({rel(project, f) for f in files} - {""})
    files = [f for f in files if not f.startswith("..") and (not f.startswith(SKIP)
             or own and f.startswith(own) and not Path(f).name.startswith("checks"))]
    if not files:
        return True, "no own files"
    fix_review = fix_review or review_round(project, task)
    out = scope(project, task, files) if agent in (None, DEVELOPER) and not fix_review else None
    big = short_size(project, task) if agent in (None, DEVELOPER) and not fix_review else None
    history = chain_rows(rows(project, task), module, slots)
    ok, why = last_run(project, history, files, integration=False, module=module)
    if why == NO_RUN and last_run(project, history, files, integration=True, module=module)[1] != "no `--integration` run for your files":
        why = (f"{NO_RUN}: only an `--integration` run — it runs no build, analyzers or unit tests; run the plain one too "
               "(`selfcheck.py … --files <your files>` without `--integration`)")
    itg = integration_files(project, slots, files) if ok else []
    if itg:
        ok, iwhy = last_run(project, history, itg, integration=True, module=module)
        why = f"{why}; integration ({len(itg)} files): {iwhy}" if ok else f"integration files ({', '.join(itg[:3])}): {iwhy}"
    if big:
        return False, big + ("" if ok else f"; {why}")
    if out:
        return False, f"{out} — not yours: revert; named in your brief (review findings, short path): say so in the result" + (
            "" if ok else f"; {why}")
    return ok, why


def review_round(project: Path, task: str) -> bool:
    """Development is over (every plan.md row done) and a review exists — a developer now fixes findings across rows."""
    folder = project / "docs" / "tasks" / task
    try:
        rows_ = planmd.parse((folder / "plan.md").read_text(encoding="utf-8"), full=True)
    except (OSError, ValueError):
        return False
    return bool(rows_) and (folder / "review.md").is_file() and all(starts(r[7].strip(), "plan.status.done") for r in rows_)


NO_RUN = "no gate run for your files"  # nothing to judge yet: `last_run` with no run covering the files


def last_run(project: Path, history: list, files: list[str], integration: bool, module=None) -> tuple[bool, str]:
    kind = "an `--integration` run" if integration else "a gate run"
    for r in reversed(history):
        mode = r.get("mode", "")
        if mode.startswith("baseline") or mode.startswith("integration") != integration:
            continue
        if integration and r.get("full_tree") and r.get("code") == 0 and r.get("framework") == framework_stamp(project, True, module or r.get("module")) \
                and r["full_tree"] == integration_tree(project, r.get("base") or "HEAD", r.get("sub")):
            return True, en("selfcheck.green") + " (a full integration run on the same tree)"
        if not set(files) <= set(r.get("files", [])):
            continue
        if r.get("hash") != run_hash(project, r["files"], r.get("sub")):
            return False, f"the last {kind[2:] if kind.startswith('a ') else kind} ({r['time']}) predates the last edits — run again"
        if r.get("framework") and r["framework"] != framework_stamp(project, integration, module or r.get("module")):  # a row without the field — before L271, taken
            return False, f"the last {kind[2:] if kind.startswith('a ') else kind} ({r['time']}) ran under another framework version — run again by the new rules"
        if r.get("base_error"):  # the copy of the base did not come up: the reds were not judged
            return False, (f"{en('selfcheck.base-not-taken')}: {r['base_error']} — reds are not judged; "
                           "fix the copy environment or run --baseline")
        if r.get("code") == 1:
            mine, other = split_red(r, files)
            if mine or not other:
                return False, f"the last run is {en('selfcheck.red')}: " + "; ".join(brief(mine, 5, 200)) + "".join(
                    "\n" + line for line in not_mine_lines(other))
            return True, f"{en('selfcheck.green')} (the red is outside your files)" + "".join(
                "\n" + line for line in not_mine_lines(other))
        gone = [p["name"] for p in r.get("parts", []) if p.get("missing")]
        partly = gone and any(not p.get("missing") for p in r.get("parts", []))
        return True, en("selfcheck.green") if r.get("code") == 0 else (
            f"{en('selfcheck.not-run')}: {', '.join(gone)} — the rest green; say so in the report" if partly
            else f"{en('selfcheck.nothing-run')}" + (f" ({r['reason']})" if r.get("reason") else "") + " — say so in the report")
    return False, NO_RUN if not integration else "no `--integration` run for your files"


def rev(project: Path, ref: str) -> str | None:
    r = subprocess.run(["git", "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"], cwd=project, capture_output=True, text=True)
    return r.stdout.strip() or None


def unchanged(project: Path, task: str, files: list[str]) -> str | None:
    """No file of the result differs from the base of its last run (`git diff` and new files): the role claims work the tree
    does not hold (the developer's acceptance; a task with nothing to edit — `--no-edits`)."""
    fs = sorted({rel(project, f) for f in files} - {""})
    row = next((r for r in reversed(rows(project, task)) if set(fs) & set(r.get("files", [])) and r.get("base")), None)
    base = row and (row.get("base_sha") or row.get("base"))  # the commit the run compared with, not a symbolic ref
    if not base or not fs:
        return None
    run = lambda *a: subprocess.run(["git", *a], cwd=project, capture_output=True, text=True)  # noqa: E731
    diff, new, ign = (run("diff", "--name-only", base, "--", *fs), run("ls-files", "--others", "--exclude-standard", "--", *fs),
                      run("check-ignore", "--", *fs))
    if diff.returncode or new.returncode or diff.stdout.split() or new.stdout.split() or ign.stdout.split():
        return None  # changed, new, ignored (git cannot tell) or git failed (base gone) — no verdict
    return (f"no file of the result changed since {base}: the result claims edits the tree does not hold — check the "
            "report against `git diff`; a task with nothing to edit — `--no-edits`")


def joined(project: Path, files: list[str]) -> bool:
    """A space-separated list passed as one argument — printed, True (the caller exits 2: no run, no attempt row)."""
    if len(files) == 1 and re.search(r"\s", files[0].strip()) and not (project / files[0]).exists():
        print("--files: a list in one string (spaces or line breaks) — pass files as separate arguments")
        return True
    return False


def cmd_gate(args):
    project = Path(args.project).resolve()
    if joined(project, args.files):
        return 2
    args.files = expand(project, args.files)
    ok, why = gate(project, args.task, args.files, args.agent, args.fix_review, args.module)
    if ok and args.accept and not args.no_edits and (args.agent or DEVELOPER) == DEVELOPER \
            and why not in ("role not gated", "no own files"):
        idle = unchanged(project, args.task, args.files)
        if idle:
            ok, why = False, idle
    if why.startswith(MODULE_LIST):  # not the role's fail: the gate cannot tell its roles — no attempt
        print(why)
        return 2
    if args.accept and why.startswith(NO_RUN):  # the orchestrator accepts before any run of these files: its order, not the role's fail
        print(f"{why} — run selfcheck.py first (the role's run with --files), then gate --accept; no attempt recorded")
        return 2
    print(why)
    if args.accept and why != "role not gated":  # the orchestrator's acceptance — the attempt for `models.py next`
        agent = args.agent or DEVELOPER       # (approaches/process/models.md, «Escalation»); hooks, re-checks — no row
        role = agent[4:] if agent.startswith("jdi-") and agent[4:] in chain_spec()[0] else agent
        tid = args.id
        if args.fix_review and not tid:  # a review fix round touches several plan rows — one attempt of the round
            tid = "review-fix"
        if not tid and role == "code":
            tid = own_row(project, args.task, [f for f in (rel(project, x) for x in args.files) if f and not f.startswith(SKIP)])[0]
            tid = None if tid in ("state.md", "bug.md") else tid  # short path, /jdi-fix — models.py takes the task key
        sys.path.insert(0, str(DF / "tools" / "models"))
        from models import ENV, record_attempt  # noqa: E402
        outcome = ENV if ok and (en("selfcheck.nothing-run") in why or en("selfcheck.not-run") in why) \
            or why.startswith(en("selfcheck.base-not-taken")) else ok  # environment
        record_attempt(project, args.task, role, outcome, why, tid, args.model, "selfcheck.py gate")
    return 0 if ok else 1


def cmd_wrap(argv: list[str]) -> int:
    """`run [--project DIR] -- <command>`: a test or build command outside the check gate (a narrow test while debugging,
    a wide run the guard stopped) — under the project's run lock and a machine slot, `nice`, the runner's workers capped
    (`DF_CPUS`: GOFLAGS -p, vitest/jest --maxWorkers, playwright --workers); output as is, its exit code. No journal row:
    it is not the gate's run."""
    if "--" not in argv or argv.index("--") == len(argv) - 1:
        print("usage: selfcheck.py run [--project DIR] -- <command>")
        return 2
    head, cmd = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    root = Path(head[head.index("--project") + 1]).resolve() if "--project" in head and head.index("--project") + 1 < len(head) \
        else Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
                  or Path.cwd())
    line = cmd[0] if len(cmd) == 1 else shlex.join(cmd)  # one string — a shell line; words — one command
    cwd = Path.cwd()
    why = untrusted(cwd) or untrusted(root)
    if why:
        print(f"selfcheck.py run: not run — {why}")
        return 2
    global PART_TIMEOUT
    PART_TIMEOUT = part_timeout(root)  # the lock wait — 2 × the project's part limit
    with lock(root, "run"):
        env = limit_env(dict(os.environ, DF_CPUS=cpus()))
        run = limited(line, cwd)
        print(f"$ {run}  (DF_CPUS={env['DF_CPUS']}, GOFLAGS={env['GOFLAGS']}, nice 10)", flush=True)
        return subprocess.run(["nice", "-n", "10", "sh", "-c", run], cwd=cwd, env=env).returncode


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "run":
        return cmd_wrap(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "prefix":
        p = argparse.ArgumentParser(prog="selfcheck.py prefix")
        p.add_argument("project")
        p.add_argument("--task", required=True)
        p.add_argument("--module", help="configured chain owner for this step")
        p.add_argument("--test", required=True, help="the bug test name (bug.md, «Test»)")
        p.add_argument("--base", default="HEAD", help="the pre-fix commit (default HEAD: the tree is clean at the start)")
        p.add_argument("--symptom", help="text of the symptom expected in the failing output")
        p.add_argument("--sub")
        p.add_argument("--container")
        return cmd_prefix(p.parse_args(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "slow":  # check time against the budget and the first runs (parallel.py status)
        p = argparse.ArgumentParser(prog="selfcheck.py slow")
        p.add_argument("project", nargs="?", default=".")
        p.add_argument("--time-reset", action="store_true", help="a time-base row: growth counts from the runs after it")
        p.add_argument("--task", help="the task whose journal gets the time-base row")
        a = p.parse_args(sys.argv[2:])
        project = Path(a.project).resolve()
        if a.time_reset:
            if not a.task:
                p.error("--time-reset needs --task")
            print(time_reset(project, a.task))
            return 0
        for line in slow_lines(project):
            print(line)
        return 0
    if len(sys.argv) > 1 and sys.argv[1] == "gate":
        p = argparse.ArgumentParser(prog="selfcheck.py gate")
        p.add_argument("project")
        p.add_argument("--task", required=True)
        p.add_argument("--files", nargs="+", required=True)
        p.add_argument("--module", help="configured chain owner for this step")
        p.add_argument("--agent", help="the finishing role's agent: a role outside the gated ones passes")
        p.add_argument("--id", help="plan.md task id of the attempt (default — the row covering the files)")
        p.add_argument("--model", help="the model the role ran on (default — its current model: models.py)")
        p.add_argument("--accept", action="store_true", help="the orchestrator's acceptance of the role result: write the attempt row")
        p.add_argument("--no-edits", action="store_true", help="--accept of a task with nothing to edit (a check): no «unchanged» test")
        p.add_argument("--fix-review", action="store_true", help="a fix round of review findings: the files from the brief, "
                       "not bound to the plan.md row of their last owner")
        return cmd_gate(p.parse_args(sys.argv[2:]))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                usage="%(prog)s <project> --task KEY --base REV [options]\n"
                                      "       %(prog)s gate <project> --task KEY --files F ...   (role-finish gate)\n"
                                      "       %(prog)s prefix <project> --task KEY --test NAME   (bug test before the fix)")
    p.add_argument("project")
    p.add_argument("--task", required=True, help="task key (docs/tasks/<key>)")
    p.add_argument("--base", required=True, help="task base: git merge-base HEAD origin/<branch the task started from>")
    p.add_argument("--files", nargs="+", help="only own files")
    p.add_argument("--module", help="configured chain owner for this step")
    p.add_argument("--full", action="store_true", help="all verify.commands")
    p.add_argument("--baseline", action="store_true", help="red base on a clean tree")
    p.add_argument("--integration", action="store_true", help="integration tests (slot verify.integration)")
    p.add_argument("--sub", help="subproject (PHP)")
    p.add_argument("--container", help="container for stack commands (PHP)")
    p.add_argument("--no-install", action="store_true", help="PHP analyzers do not install tools (reviewer — no network)")
    p.add_argument("--format", action="store_true", help="the stack formatter (slot format) on the run's files first — a writer only")
    p.add_argument("--force", action="store_true", help="run even if the same run is already green")
    return cmd_run(p.parse_args())


if __name__ == "__main__":
    sys.exit(main())
