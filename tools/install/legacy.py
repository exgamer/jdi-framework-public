#!/usr/bin/env python3
"""Old files of earlier framework versions in a project — listed, removed only on the user's «yes»
(`core/principles.md#irreversible-delete`).

  legacy.py list <project>          — the summary line, per pattern count and size, up to 20 paths and the rest counted
  legacy.py clean <project> [--yes] — every path first; then, in a terminal, the question «… not restored [y/N]»
                                      (only y/yes is a yes); not a terminal without --yes — the list and exit 2

Patterns — exact names at an exact depth, regular files only (not symlinks), never followed through a symlinked folder:
`checks-<kind>-<hash8>.log`, `pack-<task>-context.md` right in a task folder `{TASKS}/<key>/` (`workdir.task_dir`; not
deeper; `install.sh` moves the old layout there first), `.jdi/logs/<n>.log` (an empty `.jdi/logs/` goes too). A file in git (`git ls-files`: the index — staged files
too) is counted «tracked in git, kept» and never removed; a git failure in a working copy (anything but «not a git
repository») — nothing removed, the reason in one line. `clean` removes only the paths it printed, each checked again
right before the unlink.
`install.py sync --update` calls `find`/`describe` after the copy (in a terminal — `clean` with the question).
Exit: 0; 1 — git failure; 2 — bad project, or `clean` not in a terminal without --yes.
"""
from __future__ import annotations

import argparse
import os
import re
import shlex
import stat
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
from workdir import TASKS_REL, tasks_root  # noqa: E402 — the task folder (the path registry)

TASK_FILES = {  # shown pattern → exact name right in a task folder
    f"{TASKS_REL}/<key>/checks-<kind>-<hash8>.log": re.compile(r"checks-[a-z+-]+-[0-9a-f]{8}\.log"),
    f"{TASKS_REL}/<key>/pack-<task>-context.md": re.compile(r"pack-[A-Za-z0-9]+-context\.md"),
}
OLD_LOGS = ".jdi/logs/<n>.log"
LOG_NAME = re.compile(r"[0-9]+\.log")
SHOWN = 20  # paths in `list`; `clean` prints every path


class GitError(Exception):
    """`git ls-files` failed in a working copy: what is tracked is unknown — nothing is removed."""


def _real_dir(p: Path) -> bool:
    """A folder itself, not a symlink to one."""
    try:
        return stat.S_ISDIR(os.lstat(p).st_mode)
    except OSError:
        return False


def _files(folder: Path, name: re.Pattern) -> list[tuple[Path, int]]:
    """Regular files of `folder` (no symlinks) whose whole name matches."""
    out = []
    with os.scandir(folder) as it:
        for e in it:
            if name.fullmatch(e.name) and e.is_file(follow_symlinks=False):
                out.append((Path(e.path), e.stat(follow_symlinks=False).st_size))
    return out


def _candidates(project: Path) -> dict[str, list[tuple[Path, int]]]:
    """Pattern → [(path, size)]: only under real folders of the project, the file's real path strictly inside it."""
    found: dict[str, list[tuple[Path, int]]] = {k: [] for k in (*TASK_FILES, OLD_LOGS)}
    tasks = tasks_root(project)
    if _real_dir(tasks.parent) and _real_dir(tasks):
        with os.scandir(tasks) as it:
            keys = sorted(Path(e.path) for e in it if e.is_dir(follow_symlinks=False))
        for key in keys:
            for pattern, name in TASK_FILES.items():
                found[pattern] += _files(key, name)
    logs = project / ".jdi" / "logs"
    if _real_dir(project / ".jdi") and _real_dir(logs):
        found[OLD_LOGS] += _files(logs, LOG_NAME)
    root = os.path.realpath(project)
    return {k: sorted(x for x in v if os.path.realpath(x[0]).startswith(root + os.sep)) for k, v in found.items()}


def _tracked(project: Path) -> set[str]:
    """Project-relative paths git knows (`ls-files`, the index) under the patterns' folders; no git repository — empty."""
    try:
        r = subprocess.run(["git", "-C", str(project), "ls-files", "-z", "--", TASKS_REL, ".jdi/logs"],
                           capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        if any((p / ".git").exists() for p in (project, *project.parents)):
            raise GitError("git is not installed, the project is a git working copy — what is tracked is unknown") from None
        return set()
    except (OSError, subprocess.TimeoutExpired) as e:
        raise GitError(f"git ls-files failed ({type(e).__name__})") from None
    if r.returncode:
        if "not a git repository" in r.stderr:
            return set()
        why = (r.stderr.strip().splitlines() or [f"exit {r.returncode}"])[-1][:200]
        raise GitError(f"git ls-files failed: {why}")
    return {x for x in r.stdout.split("\0") if x}


def _scan(project: Path) -> tuple[dict[str, list[tuple[Path, int]]], list[Path]]:
    found = _candidates(project)
    if not any(found.values()):
        return found, []
    tracked = _tracked(project)
    kept = []
    for k, rows in found.items():
        mine = [x for x in rows if x[0].relative_to(project).as_posix() in tracked]
        kept += [p for p, _ in mine]
        found[k] = [x for x in rows if x not in mine]
    return found, sorted(kept)


def find(project: Path) -> tuple[list[Path], list[Path]]:
    """(to remove, kept as tracked in git); raises GitError when git fails in a working copy."""
    found, kept = _scan(Path(project).resolve())
    return sorted(p for rows in found.values() for p, _ in rows), kept


def _mb(n: int) -> str:
    return f"{n / 2**20:.1f} MB"


def _by_pattern(paths: list[Path]) -> dict[str, list[tuple[Path, int]]]:
    out: dict[str, list[tuple[Path, int]]] = {}
    for p in paths:
        pattern = OLD_LOGS if p.parent.name == "logs" and p.parent.parent.name == ".jdi" \
            else next(k for k, name in TASK_FILES.items() if name.fullmatch(p.name))
        try:
            size = os.lstat(p).st_size
        except OSError:
            size = 0
        out.setdefault(pattern, []).append((p, size))
    return out


def describe(found: tuple[list[Path], list[Path]]) -> str:
    """One line: «old files of earlier versions: N (X MB): <patterns>; tracked in git, kept: M»; nothing — ''."""
    remove, kept = found
    if not remove and not kept:
        return ""
    groups = _by_pattern(remove)
    total = sum(s for rows in groups.values() for _, s in rows)
    pats = ", ".join(f"{k} {len(v)}" for k, v in groups.items()) or "none to remove"
    return f"old files of earlier versions: {len(remove)} ({_mb(total)}): {pats}; tracked in git, kept: {len(kept)}"


def command(project: Path) -> str:
    """The clean command the user runs (or tells the agent to run) on their «yes»."""
    return f"python3 .jdi/framework/tools/install/legacy.py clean {shlex.quote(str(project))} --yes"


def _report(project: Path, found: tuple[list[Path], list[Path]], limit: int | None) -> list[str]:
    lines = [describe(found)]
    for k, rows in _by_pattern(found[0]).items():
        lines.append(f"  {k}: {len(rows)} ({_mb(sum(s for _, s in rows))})")
    paths = found[0] if limit is None else found[0][:limit]
    lines += [f"  remove {p.relative_to(project).as_posix()}" for p in paths]
    if limit is not None and len(found[0]) > limit:
        lines.append(f"  … {len(found[0]) - limit} more (all of them: legacy.py clean prints every path)")
    lines += [f"  kept   {p.relative_to(project).as_posix()} — tracked in git" for p in found[1][:SHOWN]]
    return lines


def interactive() -> bool:
    """A question only when both stdin and stdout are a terminal."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def _yes(prompt: str) -> bool:
    try:
        return input(prompt).strip().lower() in ("y", "yes")
    except EOFError:
        print()
        return False


def _remove(project: Path, paths: list[Path]) -> list[str]:
    root = os.path.realpath(project)
    done, size, changed = 0, 0, []
    for p in paths:
        try:
            st = os.lstat(p)
            if not stat.S_ISREG(st.st_mode) or not os.path.realpath(p).startswith(root + os.sep):
                changed.append(p)
                continue
            os.unlink(p)
            done, size = done + 1, size + st.st_size
        except FileNotFoundError:
            continue
        except OSError:
            changed.append(p)
    logs = project / ".jdi" / "logs"
    if _real_dir(project / ".jdi") and _real_dir(logs):
        try:
            logs.rmdir()  # only when empty
        except OSError:
            pass
    out = [f"removed {done} old files ({_mb(size)})"]
    out += [f"  kept   {p.relative_to(project).as_posix()} — no longer a regular file inside the project" for p in changed]
    return out


def clean(project: Path, yes: bool) -> int:
    """Every path, then the «yes» (terminal question or --yes); not a terminal without --yes — exit 2, nothing removed."""
    project = Path(project).resolve()
    try:
        found = find(project)
    except GitError as e:
        print(f"old files of earlier versions: nothing removed — {e}")
        return 1
    if not found[0]:
        print(describe(found) or "old files of earlier versions: none")
        return 0
    print("\n".join(_report(project, found, None)))
    if not yes:
        if not interactive():
            print(f"not a terminal: nothing removed; on the user's «yes» (removed files are not restored): {command(project)}")
            return 2
        total = sum(s for rows in _by_pattern(found[0]).values() for _, s in rows)
        if not _yes(f"remove {len(found[0])} files ({_mb(total)})? removed files are not restored [y/N] "):
            print("nothing removed")
            return 0
    print("\n".join(_remove(project, found[0])))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").add_argument("project")
    c = sub.add_parser("clean")
    c.add_argument("project")
    c.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    if not _real_dir(project):
        print(f"not a folder: {project}")
        return 2
    if a.cmd == "clean":
        return clean(project, a.yes)
    try:
        found = find(project)
    except GitError as e:
        print(f"old files of earlier versions: not listed — {e}")
        return 1
    print("\n".join(_report(project, found, SHOWN)) if any(found) else "old files of earlier versions: none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
