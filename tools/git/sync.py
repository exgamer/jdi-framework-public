#!/usr/bin/env python3
"""Sync with the base (`approaches/process/git.md#sync`): how far the task branch is behind the base and whether the base
touched the task's files. Read-only for the branch and the tree: only `git fetch` of the base branch.

  sync.py <project> --base <branch | remote/branch> [--task KEY]

`--base` — the task base (slot `org.git`; no slot — the main branch); a name without a remote — from `origin`. The ref
compared — `<remote>/<branch>` after `git fetch <remote> <branch>`; the fetch failed (network, no access) — one line
«fetch failed» and the local `<remote>/<branch>` as of the last fetch; no remote — the local branch. `--task` — also the
files the task plans (`docs/tasks/<key>/plan.md` «files», else the `Files:` line of `state.md` / `bug.md`): a later wave
edits them too.

Task files — changed since the fork point (committed and not), new untracked ones; the install folders and task
artifacts do not count. Output: the ref and the fetch, `behind: N`, the base commits (at most 10), `overlap:` (task files
the base changed too), `manifests:` and `migrations:` of the base diff, `pushed:` (the task branch on the remote — rebase
only while «no»), `files:` (task files with the base files — the `--files` of the affected run after the merge; an
overlap or a large base diff — not printed: the full run), `verdict:`.
Exit: 0 — up to date; 1 — behind, no overlap; 2 — behind with overlap (a shared file, the base changed a dependency
manifest or migrations); 3 — bad arguments, not a git repository, no such base.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plan"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))

SKIP = (".jdi/", ".claude/", ".opencode/", "docs/tasks/")  # install files and task artifacts — not the task's code
MANIFESTS = {"go.mod", "go.sum", "go.work", "composer.json", "composer.lock", "package.json", "package-lock.json",
             "yarn.lock", "pnpm-lock.yaml", "requirements.txt", "pyproject.toml", "poetry.lock", "Pipfile.lock",
             "Gemfile", "Gemfile.lock", "Cargo.toml", "Cargo.lock", "pom.xml", "build.gradle", "build.gradle.kts"}
MIGRATION = re.compile(r"(^|/)migrations?(/|$)", re.I)
SHOW = 10  # base commits and files printed
FILES_MAX = 60  # base files over this — no affected list, the full run
FETCH_TIMEOUT = 60


def git(project: Path, *args: str, timeout: int = 30) -> subprocess.CompletedProcess:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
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
    import plan as planmd  # noqa: PLC0415 — the one parser of plan.md
    from terms import forms  # noqa: PLC0415
    folder = project / "docs" / "tasks" / task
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
        err = [x.strip() for x in f.stderr.splitlines() if x.strip()]
        why = next((x for x in err if x.startswith(("fatal:", "error:"))), err[0] if err else "no reason given")[:200]
        print(f"sync: fetch failed ({why}) — the local {ref} as of the last fetch")
    if has_ref(project, ref):
        return ref, remote
    if has_ref(project, br):
        print(f"sync: no {ref} — the local branch {br}")
        return br, remote
    print(f"sync: no {ref} and no local {br} — check the base (slot org.git)")
    return None, remote


def main() -> int:
    ap = argparse.ArgumentParser(description="How far the task branch is behind the base and the overlap with the task diff")
    ap.add_argument("project")
    ap.add_argument("--base", required=True, help="the task base: a branch (from origin) or remote/branch")
    ap.add_argument("--task", help="task key: also the files of its plan.md / state.md")
    try:
        a = ap.parse_args()
    except SystemExit as e:
        return 0 if e.code == 0 else 3
    project = Path(a.project).resolve()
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
