#!/usr/bin/env python3
"""Sync with the base (`approaches/process/git.md#sync`): how far the task branch is behind the base and whether the base
touched the task's files. Read-only for the branch and the tree: only `git fetch` of the base branch.

  sync.py <project> --base <branch | remote/branch> [--task KEY]
  sync.py <project> --start [--base B] [--task KEY] [--repo DIR] [--record update|origin|local | --release] [--timeout SECONDS]

`--base` — the task base (slot `org.git`; no slot — the main branch); a name without a remote — from `origin`. The ref
compared — `<remote>/<branch>` after `git fetch <remote> <branch>`; the fetch failed (network, no access) — one line
«fetch failed» and the local `<remote>/<branch>` as of the last fetch; no remote — the local branch. `--task` — also the
files the task plans (`{TASKS}/<key>/plan.md` «files», else the `Files:` line of `state.md` / `bug.md`): a later wave
edits them too.

Task files — changed since the fork point (committed and not), new untracked ones; the install folders and task
artifacts do not count. Output: the ref and the fetch, `behind: N`, the base commits (at most 10), `overlap:` (task files
the base changed too), `manifests:` and `migrations:` of the base diff, `pushed:` (the task branch on the remote — rebase
only while «no»), `files:` (task files with the base files — the `--files` of the affected run after the merge; an
overlap or a large base diff — not printed: the full run), `verdict:`.
Exit: 0 — up to date; 1 — behind, no overlap; 2 — behind with overlap (a shared file, the base changed a dependency
manifest or migrations); 3 — bad arguments, not a git repository, no such base.

Start check (`--start`, `approaches/process/git.md#start-check`): before any conclusion about a git repository. One fetch of
the main branch (`--base`, else `origin/HEAD`, else `ls-remote`: the remote's default, then production, master, main, develop)
and of the current branch's upstream on the remote; HEAD, the local main branch and the upstream are compared with the
fetched main. A fetch that did not happen (no remote, network, timeout, a busy ref) — «not checked», never a verdict from the
old local ref. `--timeout` — the common network limit (default FETCH_TIMEOUT). Output (at most 10 lines): `checked:`, `behind:`
(at most 3), at most 5 commits, `verdict:`. Exit: 0 — up to date or accepted; 1 — behind; 3 — bad arguments; 4 — not checked;
5 — not a repository. `--task KEY` — the last record below equal to the fetched main's sha (or `local` and no check) —
`verdict: accepted`. `--record CHOICE --task KEY` — writes the record; `origin` also a separate copy of that commit
(`git worktree add --detach`, outside the project: `worktree: <path>`); `--release --task KEY` removes the copies.
The record — one line in `{TASKS}/<key>/answers.md`, «Decisions»: `- <YYYY-MM-DD>, start-check: <update|origin|local>
<ref>@<sha>` (`ref` — `origin/<main>` or `none`; `sha` — 10 characters). Functions: `start_check`, `start_context(project,
timeout=3.0)` (the session-start hooks), `record_line`, `read_records`, `write_record`.

A project folder that is not a repository, with repositories one level down (`nested`, `workdir.repo_roots(depth=1)`): each
is checked, in parallel, within the one `--timeout`. The ones that count: `--repo DIR` — that one; else `--task KEY` with
`Paths from: <dir>` in its `plan.md` header — that one; else all. Output (at most 10 lines): `checked: N repositories — M up
to date`, a line per repository behind (`<dir>: behind — origin/<main> @ <sha> (<n> commits)`), not checked (`<dir>: not
checked — <reason>`) or accepted (`<dir>: accepted — <choice> (answers.md, <sha>)`), at most 7 and `… and K more: <dirs>`,
`verdict:`. Exit: 0 — all up to date or accepted; 1 — one behind; 4 — none behind, one not checked; 3 — bad arguments (`--repo`
not a nested repository, `--repo` in a repository); 5 — neither the folder nor its subfolders are repositories. The record —
a line per repository behind or not checked, `ref` with the folder: `<dir>:origin/<main>@<sha>` (`<dir>:none@<sha>`); a
record counts only for its folder; `origin` — a copy per repository, `--release` — of all. The hook — at most 5 lines.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
for _d in ("modules", "systems"):  # appended: a hook importing this file keeps its own module names first
    if str(TOOLS / _d) not in sys.path:
        sys.path.append(str(TOOLS / _d))
from repo_url import scrub  # noqa: E402
from workdir import repo_roots, task_dir, task_prefixes  # noqa: E402

SKIP = (".jdi/", ".claude/", ".opencode/", *task_prefixes())  # install files and task artifacts (both layouts) — not the task's code
MANIFESTS = {"go.mod", "go.sum", "go.work", "composer.json", "composer.lock", "package.json", "package-lock.json",
             "yarn.lock", "pnpm-lock.yaml", "requirements.txt", "pyproject.toml", "poetry.lock", "Pipfile.lock",
             "Gemfile", "Gemfile.lock", "Cargo.toml", "Cargo.lock", "pom.xml", "build.gradle", "build.gradle.kts"}
MIGRATION = re.compile(r"(^|/)migrations?(/|$)", re.I)
SHOW = 10  # base commits and files printed
FILES_MAX = 60  # base files over this — no affected list, the full run
FETCH_TIMEOUT = 60
CANDIDATES = ("production", "master", "main", "develop")  # main branch when the remote names no default, in this order
START_COMMITS = 5  # base commits printed by the start check
SHA_LEN = 10
START_HEADER = ("JDI start check (approaches/process/git.md#start-check): say it in the first line of the reply; "
                "no conclusions about this repository's content until the user chooses.")
WORKERS = 8  # repositories checked at once; the rest wait in the queue within the same deadline
CLI_ROWS = 7  # repository lines of `--start` in a folder of repositories (with `checked:`, `… and K more`, `verdict:` — 10)
HOOK_ROWS = 3  # repository lines of the hook (with the header and `… and K more` — 5)
_LIMIT = threading.local()  # `deadline` of the start check running in this thread: its local git calls end with it too


def git(project: Path, *args: str, timeout: float = 30, env: dict | None = None) -> subprocess.CompletedProcess:
    """`env` — the environment of this call (None — the process's); `os.environ` is never changed (threads)."""
    env = dict(os.environ if env is None else env, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    end = getattr(_LIMIT, "deadline", None)
    if end is not None:  # a start check thread does not outlive its deadline by more than a second
        timeout = min(timeout, max(end - time.monotonic(), 0) + 1)
    try:
        # quotepath off — a non-ASCII name is a path, not «"\303\251.txt"»; no renames — a renamed task file shows both names
        return subprocess.run(["git", "-c", "core.quotepath=off", "-c", "diff.renames=false", "-C", str(project), *args],
                              capture_output=True, text=True, timeout=timeout,
                              env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "", f"timed out after {timeout} s")
    except OSError as e:
        return subprocess.CompletedProcess(args, 127, "", str(e))


def lines(r: subprocess.CompletedProcess) -> list[str]:
    return [x for x in r.stdout.splitlines() if x.strip()] if r.returncode == 0 else []


def has_ref(project: Path, ref: str) -> bool:
    return git(project, "rev-parse", "--verify", "--quiet", ref + "^{commit}").returncode == 0


def planned(project: Path, task: str) -> list[str]:
    """Patterns the task plans to edit: plan.md «files», else the `Files:` line of state.md / bug.md."""
    for d in ("plan", "lang"):
        sys.path.insert(0, str(TOOLS / d))
    import plan as planmd  # noqa: PLC0415 — the one parser of plan.md
    from terms import forms  # noqa: PLC0415
    folder = task_dir(project, task)
    try:
        pats = [p for _, ps, _ in planmd.parse((folder / "plan.md").read_text(encoding="utf-8")) for p in ps]
        if pats:
            return pats
    except OSError:
        pass
    for name in ("state.md", "bug.md"):
        try:
            text = (folder / name).read_text(encoding="utf-8")
        except OSError:
            continue
        for ln in text.splitlines():
            label, sep, rest = ln.partition(":")
            if sep and rest.strip() and any(label.strip(" -*#`").casefold() == f.casefold() for f in forms("plan.col.files")):
                return [p for f in planmd.split_files(rest.strip()) for p in planmd.expand(f)]
    return []


def covers(path: str, pats: list[str]) -> bool:
    if (p := str(TOOLS / "plan")) not in sys.path:  # called per file: insert once
        sys.path.insert(0, p)
    import plan as planmd  # noqa: PLC0415
    return any(planmd.overlap(planmd.segments(path), planmd.segments(p)) for p in pats)


def resolve(project: Path, base: str) -> tuple[str | None, str]:
    """(the ref to compare, the remote) after the fetch; None — no such base."""
    remotes = lines(git(project, "remote"))
    head, _, rest = base.partition("/")
    remote, br = (head, rest) if rest and head in remotes else ("origin" if "origin" in remotes else "", base)
    if not remote:
        if not has_ref(project, br):
            print(f"sync: no remote and no branch {br} — check the base (slot org.git)")
            return None, ""
        print(f"sync: no remote — the local branch {br}")
        return br, ""
    ref = f"{remote}/{br}"
    f = git(project, "fetch", "--quiet", remote, f"+refs/heads/{br}:refs/remotes/{ref}", timeout=FETCH_TIMEOUT)
    if f.returncode == 0:
        print(f"sync: {ref} — fetched")
    else:
        err = [x.strip() for x in scrub(f.stderr).splitlines() if x.strip()]  # scrub before the pick and the cut
        why = next((x for x in err if x.startswith(("fatal:", "error:"))), err[0] if err else "no reason given")[:200]
        print(f"sync: fetch failed ({why}) — the local {ref} as of the last fetch")
    if has_ref(project, ref):
        return ref, remote
    if has_ref(project, br):
        print(f"sync: no {ref} — the local branch {br}")
        return br, remote
    print(f"sync: no {ref} and no local {br} — check the base (slot org.git)")
    return None, remote


@dataclass
class Start:
    """The result of the start check: `state` — ok | behind | unchecked | norepo."""
    state: str
    ref: str = ""  # the checked ref, `origin/<main>`
    sha: str = ""  # its commit (10 characters)
    behind: list[str] = field(default_factory=list)  # what is behind and by how much
    commits: list[str] = field(default_factory=list)  # `<sha> <subject>` of the first behind range, at most START_COMMITS
    reason: str = ""  # unchecked: why
    count: int = 0  # behind: the largest number of commits behind


def short(project: Path, ref: str) -> str:
    r = git(project, "rev-parse", f"--short={SHA_LEN}", ref + "^{commit}")
    return r.stdout.strip() if r.returncode == 0 else ""


def why_failed(stderr: str) -> str:
    err = [x.strip() for x in scrub(stderr).splitlines() if x.strip()]  # scrub before the pick and the cut
    return next((x for x in err if x.startswith(("fatal:", "error:"))), err[0] if err else "no reason given")[:200]


def net(project: Path, deadline: float, *args: str) -> subprocess.CompletedProcess:
    """A network git call within the common deadline; no prompt (terminal, ssh)."""
    left = deadline - time.monotonic()
    if left <= 0:
        return subprocess.CompletedProcess(args, 124, "", "timed out")
    # the environment overrides `core.sshCommand`: a configured command (its key) stays as is, the deadline still holds;
    # a copy for this call — checks of several repositories run in threads, `os.environ` is shared
    env_ssh = "GIT_SSH_COMMAND" not in os.environ and "GIT_SSH" not in os.environ \
        and git(project, "config", "--get", "core.sshCommand").returncode != 0
    env = dict(os.environ, GIT_SSH_COMMAND="ssh -o BatchMode=yes") if env_ssh else None
    return git(project, *args, timeout=left, env=env)


def main_branch(project: Path, remote: str, base: str, deadline: float) -> tuple[str, str]:
    """(main branch, ""); (``, reason) when not determined: `--base`, else the local `<remote>/HEAD`, else one `ls-remote`
    (the remote's default branch, then production, master, main, develop — the first that exists)."""
    if base:
        return base, ""
    r = git(project, "symbolic-ref", "--quiet", "--short", f"refs/remotes/{remote}/HEAD")
    if r.returncode == 0 and r.stdout.strip().startswith(remote + "/"):
        return r.stdout.strip()[len(remote) + 1:], ""
    heads = [f"refs/heads/{c}" for c in CANDIDATES]
    r = net(project, deadline, "ls-remote", "--symref", remote, "HEAD", *heads)
    if r.returncode == 124:
        return "", "timeout"
    if r.returncode != 0:
        return "", f"ls-remote failed ({why_failed(r.stderr)})"
    present = set()
    default = ""
    for ln in r.stdout.splitlines():
        if ln.startswith("ref: refs/heads/"):
            default = ln[len("ref: refs/heads/"):].split("\t")[0].strip()
        elif "\trefs/heads/" in ln:
            present.add(ln.split("\trefs/heads/", 1)[1].strip())
    for c in (default, *CANDIDATES):
        if c and (c == default or c in present):
            return c, ""
    return "", "main branch not determined"


def start_check(project: Path, base: str = "", timeout: float = FETCH_TIMEOUT) -> Start:
    """One fetch of the main branch (and the current branch's upstream on the same remote), then HEAD, the local main branch
    and the upstream against the fetched main. A fetch that did not happen — never a verdict from the old local ref."""
    if not is_repo(project):
        return Start("norepo")
    deadline = time.monotonic() + timeout
    _LIMIT.deadline = deadline
    try:
        return _check(project, base, deadline)
    finally:
        _LIMIT.deadline = None


def is_repo(project: Path) -> bool:
    return project.is_dir() and git(project, "rev-parse", "--git-dir").returncode == 0


def _check(project: Path, base: str, deadline: float) -> Start:
    remotes = lines(git(project, "remote"))
    head, _, rest = base.partition("/")
    remote, br = (head, rest) if rest and head in remotes else ("origin", base)
    if remote not in remotes:
        return Start("unchecked", reason=f"no {remote} remote")
    br, why = main_branch(project, remote, br, deadline)
    if not br:
        return Start("unchecked", reason=why)
    ref = f"{remote}/{br}"
    cur = git(project, "branch", "--show-current").stdout.strip()
    up = git(project, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    upstream = up.stdout.strip() if up.returncode == 0 and up.stdout.strip().startswith(remote + "/") else ""
    if upstream == ref:
        upstream = ""
    specs = [f"+refs/heads/{br}:refs/remotes/{ref}"] + ([f"+refs/heads/{upstream[len(remote) + 1:]}:refs/remotes/{upstream}"]
                                                         if upstream else [])
    for attempt in (1, 2):
        f = net(project, deadline, "fetch", "--quiet", remote, *specs)
        err = f.stderr.lower()
        missing = set(re.findall(r"couldn't find remote ref (\S+)", f.stderr, re.I))  # exact names: `main-hotfix` is not `main`
        if f.returncode != 0 and upstream and missing and f"refs/heads/{br}" not in missing:
            upstream, specs = "", specs[:1]  # the upstream branch is gone on the remote: the main branch alone
            continue
        if f.returncode != 0 and attempt == 1 and ("cannot lock ref" in err or ".lock" in err) \
                and deadline - time.monotonic() > 1.5:
            time.sleep(1)  # another fetch holds the ref
            continue
        break
    if f.returncode == 124:
        return Start("unchecked", reason="timeout")
    if f.returncode != 0:
        if "cannot lock ref" in f.stderr.lower() or ".lock" in f.stderr.lower():
            return Start("unchecked", reason="repository busy with another fetch")
        return Start("unchecked", reason=f"fetch failed ({why_failed(f.stderr)})")
    sha = short(project, f"refs/remotes/{ref}")
    if not sha:
        return Start("unchecked", reason=f"no {ref} after the fetch")
    out = Start("ok", ref, sha)
    ranges: list[tuple[str, str, str]] = []  # (name, from, to)
    if has_ref(project, "HEAD"):
        ranges.append((f"HEAD ({cur or 'detached'})", "HEAD", ref))
    if has_ref(project, f"refs/heads/{br}") and cur != br:
        ranges.append((f"local {br}", f"refs/heads/{br}", ref))
    if upstream and has_ref(project, upstream) and has_ref(project, "HEAD"):
        ranges.append((f"{cur} against its upstream", "HEAD", upstream))
    for name, frm, to in ranges:
        n = len(lines(git(project, "rev-list", f"{frm}..{to}")))
        if n:
            out.state = "behind"
            out.count = max(out.count, n)
            out.behind.append(f"{name} is behind {to} by {n} commit{'s' * (n != 1)}")
            if not out.commits:
                out.commits = [c[:120] for c in lines(git(project, "log", "--format=%h %s", f"-{START_COMMITS}",
                                                          f"{frm}..{to}"))]
    return out


# the user's decision on a start check — one line in `{TASKS}/<key>/answers.md`, «Decisions»; only this file writes and reads it
RECORD = re.compile(r"start-check:\s*(update|origin|local)\s+(\S+)@([0-9a-f]+)")


def record_line(choice: str, ref: str, sha: str, day: str | None = None) -> str:
    """`- <YYYY-MM-DD>, start-check: <update|origin|local> <ref>@<sha>`; `ref` — `origin/<main>`, `none` — no check."""
    return f"- {day or date.today().isoformat()}, start-check: {choice} {ref}@{sha}"


def read_records(text: str) -> list[tuple[str, str, str]]:
    """(choice, ref, sha) of every record in a text, in order; a program's decisions table row has the same form."""
    return [m.groups() for m in (RECORD.search(x) for x in text.splitlines()) if m]


def load_records(answers: Path | None) -> list[tuple[str, str, str]]:
    """The records of a task's `answers.md`; no task or no file — []."""
    try:
        return read_records(answers.read_text(encoding="utf-8")) if answers else []
    except OSError:
        return []


def can_record(choice: str, res: Start) -> bool:
    """A choice that may be recorded for a verdict: not checked — only `local`."""
    return res.state != "unchecked" or choice == "local"


def accepted(recs: list[tuple[str, str, str]], res: Start) -> str:
    """The record text that accepts the verdict `res` of one repository: the last of its records `recs`, with the
    checked sha (`local` — also when not checked); up to date or none — ""."""
    if not recs or res.state not in ("behind", "unchecked"):
        return ""
    choice, _, sha = recs[-1]
    if res.state == "unchecked":
        return f"{choice} (answers.md, {sha})" if choice == "local" else ""
    return f"{choice} (answers.md, {sha})" if res.sha and (res.sha.startswith(sha) or sha.startswith(res.sha)) else ""


def record(repo: Path, answers: Path, key: str, choice: str, res: Start, label: str = "") -> int:
    """Writes the choice on the verdict `res` of the repository `repo` (`label` — its folder in a folder of
    repositories, the ref prefix); `origin` — also its copy. Exit code: 0, the copy failed — 3."""
    ref, sha = (res.ref, res.sha) if res.sha else ("none", short(repo, "HEAD") or "0")
    print("recorded: " + write_record(answers, key, choice, f"{label}:{ref}" if label else ref, sha).lstrip("- "))
    if choice != "origin":
        return 0
    path, err = make_copy(repo, key, sha)
    print(f"worktree: {path}" if not err else f"sync: {label + ': ' if label else ''}{err}")
    return 3 if err else 0


def release(repo: Path, key: str, recs: list[tuple[str, str, str]]) -> None:
    """Removes the copies of `origin` records `recs` of the repository `repo`, then prunes its worktree list."""
    for choice, _, sha in recs:
        path = copy_path(repo, key, sha)
        if choice == "origin" and path.exists():
            r = git(repo, "worktree", "remove", "--force", str(path))
            print(f"released: {path}" if r.returncode == 0 else f"release failed: {path} ({why_failed(r.stderr)})")
    git(repo, "worktree", "prune")


def write_record(answers: Path, key: str, choice: str, ref: str, sha: str) -> str:
    """Appends the record to the end of «Decisions» of `answers.md` (the file and the section are made); returns the line."""
    line = record_line(choice, ref, sha)
    try:
        text = answers.read_text(encoding="utf-8")
    except OSError:
        text = f"# Answers — {key}\n\n"
    rows = text.rstrip("\n").split("\n")
    start = next((i for i, x in enumerate(rows) if x.strip() == "## Decisions"), None)
    if start is None:
        rows += ["", "## Decisions", "", line]
    else:
        end = next((i for i in range(start + 1, len(rows)) if rows[i].startswith("## ")), len(rows))
        while end > start + 1 and not rows[end - 1].strip():
            end -= 1
        rows.insert(end, line)
    answers.parent.mkdir(parents=True, exist_ok=True)
    answers.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return line


def copy_path(project: Path, key: str, sha: str) -> Path:
    """The separate copy of `origin/<main>` for a task: outside the project tree (the IDE and `grep -r` do not see it)."""
    return Path(tempfile.gettempdir()) / f"jdi-start-{project.name}-{key}-{sha}"


def make_copy(project: Path, key: str, sha: str) -> tuple[Path, str]:
    """(path, error): `git worktree add --detach <path> <sha>`; the copy exists — reused, lost — pruned and made again."""
    path = copy_path(project, key, sha)
    if (path / ".git").exists() and git(path, "rev-parse", "--git-dir").returncode == 0:
        return path, ""
    git(project, "worktree", "prune")
    if path.exists():
        return path, f"{path} exists and is not a copy of this task"
    r = git(project, "worktree", "add", "--detach", str(path), sha)
    return path, "" if r.returncode == 0 else f"worktree add failed ({why_failed(r.stderr)})"


def render(res: Start, accepted: str = "") -> tuple[list[str], int]:
    """The CLI lines (at most 10) and the exit code of a start check; `accepted` — the record text that stops the stop."""
    if res.state == "norepo":
        return ["verdict: not a repository"], 5
    out = [f"checked: {res.ref} @ {res.sha}" if res.sha else "checked: none"]
    if accepted:
        return out + [f"verdict: accepted — {accepted}"], 0
    if res.state == "unchecked":
        return out + [f"verdict: not checked — {res.reason}; no conclusions about this repository until the user chooses "
                      "(local / retry)"], 4
    if res.state == "ok":
        return out + [f"verdict: up to date — {res.ref} @ {res.sha}"], 0
    out += [f"behind: {x}" for x in res.behind[:3]] + [f"  {c}" for c in res.commits[:START_COMMITS]]
    return out + [f"verdict: behind — {res.ref} @ {res.sha}; no conclusions about this repository until the user chooses "
                  "(update / origin / local)"], 1


def nested(project: Path) -> list[str]:
    """The repositories one level down in a project folder that is not one itself (paths from it); a repository — []."""
    return [r.relative_to(project).as_posix() for r in repo_roots(project, depth=1)[1:]]


def _check_until(project: Path, base: str, deadline: float) -> Start:
    left = deadline - time.monotonic()
    return start_check(project, base, left) if left > 0 else Start("unchecked", reason="timeout")


def start_many(project: Path, dirs: list[str], base: str = "", timeout: float = FETCH_TIMEOUT) -> list[tuple[str, Start]]:
    """The start check of each nested repository, in threads, within one deadline; in the order of `dirs`; not done by
    the deadline — «not checked — timeout». A thread's git calls end with the deadline, so the process exit does not wait."""
    from concurrent.futures import ThreadPoolExecutor, wait  # noqa: PLC0415 — only a folder of repositories needs it
    if not dirs:
        return []
    deadline = time.monotonic() + timeout
    pool = ThreadPoolExecutor(max_workers=min(WORKERS, len(dirs)))
    futures = [pool.submit(_check_until, project / d, base, deadline) for d in dirs]
    wait(futures, timeout=max(deadline - time.monotonic(), 0) + 0.25)  # a moment for the local steps after a late fetch
    pool.shutdown(wait=False, cancel_futures=True)
    out = []
    for d, f in zip(dirs, futures):
        if not f.done() or f.cancelled():
            out.append((d, Start("unchecked", reason="timeout")))
        elif f.exception() is not None:
            out.append((d, Start("unchecked", reason=type(f.exception()).__name__)))
        else:
            out.append((d, f.result()))
    return out


def significant(project: Path, dirs: list[str], task: str | None, repo: str | None) -> list[str]:
    """The nested repositories that count: `repo` — that one (not among `dirs` — ValueError); else `Paths from: <dir>` of
    the task's `plan.md` header — that folder or its first part, when it is among `dirs`; else all."""
    if repo:
        want = repo.strip().removeprefix("./").strip("/")
        if want not in dirs:
            raise ValueError(f"--repo {repo} is not a repository one level down in {project} "
                             f"(found: {', '.join(dirs) or 'none'})")
        return [want]
    if not task:
        return dirs
    try:
        text = (task_dir(project, task) / "plan.md").read_text(encoding="utf-8")
    except (OSError, ValueError):
        return dirs
    sys.path.insert(0, str(TOOLS / "context"))  # first: a same-named file elsewhere on the path must not load instead
    from pack import PATHS_FROM  # noqa: PLC0415 — the one reader of `Paths from:`; a route, not the hook
    m = PATHS_FROM.search("\n".join(text.splitlines()[:40]))
    if not m:
        return dirs
    base = m.group(1).removeprefix("./").strip("/")
    return next(([d] for d in (base, base.split("/")[0]) if d in dirs), dirs)


def accepted_for(recs: list[tuple[str, str, str]], d: str, res: Start) -> str:
    """The record text that accepts the verdict of the nested repository `d`: its last record (`ref` starts with `<d>:`)
    with the checked sha (`local` — also when not checked); none — ""."""
    return accepted(of_repo(recs, d), res)


def of_repo(recs: list[tuple[str, str, str]], d: str) -> list[tuple[str, str, str]]:
    """The records of the nested repository `d` (`ref` starts with `<d>:`)."""
    return [r for r in recs if r[1].startswith(d + ":")]


def _row(d: str, res: Start, accepted: str = "") -> str:
    """The line of one nested repository; up to date — ""."""
    if accepted:
        return f"{d}: accepted — {accepted}"
    if res.state == "behind":
        return f"{d}: behind — {res.ref} @ {res.sha} ({res.count} commit{'s' * (res.count != 1)})"
    if res.state == "unchecked":
        return f"{d}: not checked — {res.reason}"
    if res.state == "norepo":
        return f"{d}: not checked — not a repository"
    return ""


def _more(rows: list[str], keep: int) -> list[str]:
    """`rows` cut to `keep`, the rest named in one `… and K more: <dirs>` line."""
    if len(rows) <= keep:
        return rows
    names = ", ".join(r.split(":", 1)[0] for r in rows[keep:])
    return rows[:keep] + [f"… and {len(rows) - keep} more: {names[:200]}"]


def render_many(results: list[tuple[str, Start, str]], limit: int = 10) -> tuple[list[str], int]:
    """The CLI lines (at most `limit`) and the exit code of the start check of nested repositories: (folder, result,
    accepting record text) each; up to date — no line."""
    n = len(results)
    fresh = sum(res.state == "ok" for _, res, _ in results)
    rows = [r for r in (_row(d, res, acc) for d, res, acc in results) if r]
    out = [f"checked: {n} repositor{'y' if n == 1 else 'ies'} — {fresh} up to date", *_more(rows, limit - 3)]
    behind = [d for d, res, acc in results if res.state == "behind" and not acc]
    unchecked = [d for d, res, acc in results if res.state in ("unchecked", "norepo") and not acc]
    if behind:
        return out + [f"verdict: behind — {len(behind)} of {n}; no conclusions about these repositories until the user "
                      "chooses (update / origin / local)"], 1
    if unchecked:
        return out + [f"verdict: not checked — {len(unchecked)} of {n}; no conclusions about these repositories until the "
                      "user chooses (local / retry)"], 4
    accepted = n - fresh
    return out + ["verdict: " + (f"accepted — {accepted}, up to date — {fresh}" if accepted else f"up to date — {n}")], 0


def _nested_context(project: Path, dirs: list[str], timeout: float) -> str:
    rows = [r for r in (_row(d, res) for d, res in start_many(project, dirs, "", timeout)) if r]
    return "\n".join([START_HEADER, *_more(rows, HOOK_ROWS)]) if rows else ""


def start_context(project: Path, timeout: float = 3.0) -> str:
    """For the session-start hooks: at most 5 lines; empty — up to date or not a repository. Never raises. A folder of
    repositories (`nested`) — a line per repository behind or not checked, all within `timeout`."""
    try:
        res = start_check(project, "", timeout)
        if res.state == "norepo" and project.is_dir() and (dirs := nested(project)):
            return _nested_context(project, dirs, timeout)
    except Exception as e:  # noqa: BLE001 — the hook must not fail
        res = Start("unchecked", reason=type(e).__name__)
    if res.state in ("ok", "norepo"):
        return ""
    if res.state == "unchecked":
        verdict = f"verdict: not checked — {res.reason}"
    else:
        verdict = f"verdict: behind — {res.ref} @ {res.sha}"
    return "\n".join([START_HEADER, verdict, *[f"behind: {x}" for x in res.behind[:1]], *[f"  {c}" for c in res.commits[:2]]])


def start_main(a: argparse.Namespace, project: Path) -> int:
    if a.record and not a.task or a.release and not a.task or a.record and a.release:
        print("sync: --record and --release need --task KEY (and are not used together)")
        return 3
    if a.task:
        try:
            answers = task_dir(project, a.task) / "answers.md"
        except ValueError as e:
            print(f"sync: {e}")
            return 3
    if not is_repo(project):
        dirs = nested(project) if project.is_dir() else []
        if dirs:
            return many_main(a, project, dirs, answers if a.task else None)
        if a.repo:
            print(f"sync: --repo {a.repo} — no repositories one level down in {project}")
            return 3
    elif a.repo:
        print(f"sync: {project} is a repository — --repo is for a folder of repositories")
        return 3
    if a.release:
        release(project, a.task, load_records(answers))
        return 0
    res = start_check(project, a.base or "", a.timeout)
    if res.state == "norepo":
        print(f"sync: {project} is not a git repository")
        lines, code = render(res)
        print("\n".join(lines))
        return code
    if a.record:
        if not can_record(a.record, res):
            print(f"sync: not checked — {res.reason}: only «local» can be recorded")
            return 4
        return record(project, answers, a.task, a.record, res)
    lns, code = render(res, accepted(load_records(answers if a.task else None), res))
    print("\n".join(lns))
    return code


def many_main(a: argparse.Namespace, project: Path, dirs: list[str], answers: Path | None) -> int:
    """`--start` in a folder of repositories: the ones that count (`significant`), checked together; `--record` — a line
    per repository behind or not checked, `--release` — the copies of all."""
    recs = load_records(answers)
    if a.release:
        for d in dirs:
            release(project / d, a.task, of_repo(recs, d))
        return 0
    try:
        sig = significant(project, dirs, a.task, a.repo)
    except ValueError as e:
        print(f"sync: {e}")
        return 3
    results = start_many(project, sig, a.base or "", a.timeout)
    if a.record:
        todo = [(d, res) for d, res in results if res.state in ("behind", "unchecked")]
        blind = [d for d, res in todo if not can_record(a.record, res)]
        if blind:
            print(f"sync: not checked — {', '.join(blind)}: only «local» can be recorded (one repository — --repo)")
            return 4
        if not todo:
            print("sync: nothing to record — all up to date")
            return 0
        code = 0
        for d, res in todo:
            code = record(project / d, answers, a.task, a.record, res, d) or code
        return code
    lns, code = render_many([(d, res, accepted_for(recs, d, res)) for d, res in results])
    print("\n".join(lns))
    return code


def main() -> int:
    ap = argparse.ArgumentParser(description="How far the task branch is behind the base and the overlap with the task diff")
    ap.add_argument("project")
    ap.add_argument("--base", help="the task base: a branch (from origin) or remote/branch; required without --start")
    ap.add_argument("--task", help="task key: also the files of its plan.md / state.md")
    ap.add_argument("--start", action="store_true", help="the start check: HEAD, the local main branch and the upstream "
                    "against the fetched main branch (`approaches/process/git.md#start-check`)")
    ap.add_argument("--record", choices=("update", "origin", "local"), help="--start --task: write the user's choice")
    ap.add_argument("--release", action="store_true", help="--start --task: remove the separate copies of the task")
    ap.add_argument("--timeout", type=float, default=FETCH_TIMEOUT, help="--start: the common network time limit, seconds")
    ap.add_argument("--repo", help="--start in a folder of repositories: only this nested repository (a path from the folder)")
    try:
        a = ap.parse_args()
    except SystemExit as e:
        return 0 if e.code == 0 else 3
    project = Path(a.project).resolve()
    if a.start:
        return start_main(a, project)
    if not a.base or a.record or a.release or a.repo:
        print("sync: --base is required (and --record, --release, --repo, --timeout belong to --start)")
        return 3
    if not project.is_dir() or git(project, "rev-parse", "--git-dir").returncode != 0:
        print(f"sync: {project} is not a git repository")
        return 3
    ref, remote = resolve(project, a.base)
    if not ref:
        return 3
    fork = git(project, "merge-base", "HEAD", ref).stdout.strip()
    if not fork:
        print(f"sync: HEAD and {ref} have no common commit — check the base")
        return 3
    behind = len(lines(git(project, "rev-list", f"HEAD..{ref}")))
    if not behind:
        print(f"behind: 0 — up to date with {ref}")
        print("verdict: up to date — nothing to merge")
        return 0
    print(f"behind: {behind} commit{'s' * (behind != 1)} of {ref} since the fork point {fork[:10]}")
    for c in lines(git(project, "log", "--format=%h %s", f"-{SHOW}", f"HEAD..{ref}")):
        print(f"  {c[:120]}")
    if behind > SHOW:
        print(f"  … and {behind - SHOW} more")
    base_files = lines(git(project, "diff", "--name-only", fork, ref))
    own = set(lines(git(project, "diff", "--name-only", fork))) \
        | set(lines(git(project, "ls-files", "--others", "--exclude-standard")))
    own = {x for x in own if not x.startswith(SKIP)}
    pats = planned(project, a.task) if a.task else []
    shared = sorted(x for x in base_files if x in own or (pats and covers(x, pats)))
    manifests = [x for x in base_files if x.rsplit("/", 1)[-1] in MANIFESTS]
    migrations = [x for x in base_files if "/" in x and MIGRATION.search(x.rsplit("/", 1)[0])]
    more = lambda xs: f" (+{len(xs) - SHOW})" if len(xs) > SHOW else ""  # noqa: E731
    print(f"overlap: {len(shared)} of the base's {len(base_files)} files"
          + (" — " + ", ".join(shared[:SHOW]) + more(shared) if shared else ""))
    print("manifests: " + (", ".join(manifests[:SHOW]) or "none") + more(manifests))
    print("migrations: " + (", ".join(migrations[:SHOW]) or "none") + more(migrations))
    cur = git(project, "branch", "--show-current").stdout.strip()
    up = git(project, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    upstream = up.stdout.strip() if up.returncode == 0 else ""
    own_commits = git(project, "rev-list", "--count", f"{ref}..HEAD").stdout.strip() not in ("", "0")
    on_remote = [x.strip() for x in git(project, "branch", "-r", "--contains", "HEAD").stdout.splitlines()] if own_commits else []
    pushed = bool(cur and (remote and has_ref(project, f"{remote}/{cur}")  # same name on the base's remote
                           or upstream and upstream != ref  # tracked elsewhere (a fork, another name); tracking the base itself — not
                           or any(x and x != ref and "/HEAD" not in x for x in on_remote)))  # own commits on a remote branch
    print(f"pushed: {'yes — merge only, no rebase' if pushed else 'no'}")
    large = bool(shared or manifests or migrations)
    if large:
        print("files: — (overlap: the full run after the merge)")
        print("verdict: behind with overlap — mid-task: a question (merge now on a commit «yes», or at the end); "
              "after the merge — the full run")
        return 2
    if len(base_files) > FILES_MAX:
        print(f"files: — ({len(base_files)} base files: the full run after the merge)")
    else:
        alive = set(lines(git(project, "diff", "--name-only", "--diff-filter=d", fork, ref)))
        alive |= {x for x in own if (project / x).exists()}
        print("files: " + " ".join(sorted(alive)))
    print("verdict: behind, no overlap — merge at the end; after the merge — the full run, or the affected run over "
          "«files:» when the full run already passed")
    return 1


if __name__ == "__main__":
    sys.exit(main())
