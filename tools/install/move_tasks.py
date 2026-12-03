#!/usr/bin/env python3
"""Moves the old layout into `.jdi/`: task folders `docs/tasks/<key>` → `.jdi/tasks/<key>`, `/jdi-parallel` program
folders `docs/parallel/<name>` → `.jdi/parallel/<name>` (`core/contract.md#task-folder`). `install.sh` calls it after the
file migration; nothing is committed, `git mv` stages the move.

  move_tasks.py <project>   — prints the lines (nothing to move — nothing printed); exit 0; 2 — not a project folder

Per repository (`workdir.repo_roots`: the project and its nested repositories; programs — the project root only):
- a folder is JDI's only with a sign (`workdir.is_task_folder`; programs — a file of `PROGRAM_SIGNS`); another one —
  the line `skipped …`, untouched; a symlink (the folder, a file in it, the target) is never followed or written through;
  `.jdi`, `.jdi/tasks`, `.jdi/parallel` resolving outside the repository — the repository is not moved, a warning line;
- the key is not in the new place — one operation for the folder (`git mv` when git tracks files in it, else a rename);
- the key is in both places — file by file: missing in the new place — moved; identical — the old one removed; a journal
  (`*.jsonl`) — the old lines absent from the new one are appended through a temporary file and `os.replace`, then the old
  one is removed; different — stays in the old place, counted in the `conflict` line; the new file is never overwritten;
- emptied folders are removed with `os.rmdir` only, never `docs/`; a failure on a key — a line, the key stays for a rerun.
A second run changes nothing and prints no `moved` line (`skipped` and `conflict` repeat while their cause is there).
"""
from __future__ import annotations

import filecmp
import os
import stat
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "resume"))
import workdir  # noqa: E402
import resume  # noqa: E402

SHOWN = 10  # conflict lines and skipped lines each; the rest is counted
GIT_TIMEOUT = 60


def _clean(text: str) -> str:
    """No control, format (bidi) or line-separator characters in a printed line."""
    return "".join("?" if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") else c for c in str(text))


def _git(repo: Path, *args: str) -> bool:
    try:
        r = subprocess.run(["git", "--literal-pathspecs", "-C", str(repo), *args], capture_output=True,
                           timeout=GIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def _tracked(repo: Path) -> set[str]:
    """Repository-relative paths in the index under the old folders; no git or no repository — empty."""
    try:
        r = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", workdir.LEGACY_TASKS, workdir.LEGACY_PARALLEL],
                           capture_output=True, text=True, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return {x for x in r.stdout.split("\0") if x} if r.returncode == 0 else set()


def _regular(p: Path) -> bool:
    try:
        return stat.S_ISREG(os.lstat(p).st_mode)
    except OSError:
        return False


def _inside(path: Path, repo: Path) -> bool:
    try:
        path.resolve().relative_to(repo.resolve())
        return True
    except (ValueError, OSError):
        return False


def _rel(repo: Path, p: Path) -> str:
    return p.relative_to(repo).as_posix()


class Mover:
    """One repository: moves, counts, collects lines."""

    def __init__(self, repo: Path, prefix: str = ""):
        self.repo = repo
        self.prefix = prefix  # the repository's place under the project, for printed paths
        self.tracked = _tracked(repo)
        self.git_failed = False

    def _is_tracked(self, p: Path) -> bool:
        return _rel(self.repo, p) in self.tracked

    def _has_tracked(self, folder: Path) -> bool:
        prefix = _rel(self.repo, folder) + "/"
        return any(t.startswith(prefix) for t in self.tracked)

    def _place(self, src: Path, dst: Path, folder: bool = False) -> None:
        """Move `src` to the missing `dst`: `git mv` when git tracks it (a folder: any file in it), else a rename."""
        if (self._has_tracked(src) if folder else self._is_tracked(src)):
            if _git(self.repo, "mv", "--", _rel(self.repo, src), _rel(self.repo, dst)):
                return
            self.git_failed = True
        os.rename(src, dst)

    def _remove(self, p: Path) -> None:
        if self._is_tracked(p):
            _git(self.repo, "rm", "-q", "-f", "--", _rel(self.repo, p))
        if os.path.lexists(p):
            os.unlink(p)

    def _append_journal(self, src: Path, dst: Path) -> None:
        a, b = dst.read_bytes(), src.read_bytes()
        have = set(a.splitlines())
        extra = []
        for line in b.splitlines():
            if line.strip() and line not in have:
                have.add(line)
                extra.append(line)
        if extra:
            tmp = dst.with_name(f".{dst.name}.move-{os.getpid()}")
            try:
                tmp.write_bytes(a + (b"" if not a or a.endswith(b"\n") else b"\n") + b"".join(x + b"\n" for x in extra))
                os.replace(tmp, dst)
            finally:
                if tmp.exists():
                    tmp.unlink()
        self._remove(src)

    def _merge(self, old: Path, new: Path) -> tuple[bool, int]:
        """The key is in both places: (changed anything, files left in the old place)."""
        changed, conflicts, dirs = False, 0, []
        for dirpath, dirnames, filenames in os.walk(old):
            d = Path(dirpath)
            dirs.append(d)
            for name in list(dirnames):
                if (d / name).is_symlink():
                    conflicts += 1
                    dirnames.remove(name)
            for name in sorted(filenames):
                src = d / name
                dst = new / d.relative_to(old) / name
                if not _regular(src):
                    conflicts += 1
                    continue
                parent = dst.parent
                if os.path.lexists(parent) and (parent.is_symlink() or not parent.is_dir()
                                                or not _inside(parent, new)):
                    conflicts += 1
                    continue
                if not os.path.lexists(dst):
                    parent.mkdir(parents=True, exist_ok=True)
                    self._place(src, dst)
                    changed = True
                elif not _regular(dst):
                    conflicts += 1
                elif filecmp.cmp(src, dst, shallow=False):
                    self._remove(src)
                    changed = True
                elif name.endswith(".jsonl"):
                    self._append_journal(src, dst)
                    changed = True
                else:
                    conflicts += 1
        for d in sorted(dirs, key=lambda x: len(x.parts), reverse=True):
            try:
                os.rmdir(d)
            except OSError:
                pass
        return changed, conflicts

    def group(self, legacy: str, new_dir, is_sign, new_base: str) -> dict:
        """Moves the folders of `<repo>/<legacy>`; `new_dir(repo, key)` — the new place. Result: moved keys, conflicts
        `[(key, n)]`, skipped lines, failed lines, warnings."""
        out = {"moved": [], "conflicts": [], "skipped": [], "failed": [], "warn": []}
        base = self.repo / legacy
        if base.is_symlink():
            out["skipped"].append(f"skip    {self.prefix}{legacy} — symlink to another place: {_clean(os.readlink(base))}")
            return out
        if not base.is_dir():
            return out
        for guard in (self.repo / workdir.WORK, self.repo / new_base):
            if os.path.lexists(guard) and not _inside(guard, self.repo):
                out["warn"].append(f"warning {_clean(_rel(self.repo, guard))} — points outside the repository; "
                                   f"{legacy} not moved")
                return out
        for name in sorted(os.listdir(base)):
            old = base / name
            shown = f"{self.prefix}{legacy}/{name}"
            if old.is_symlink():
                out["skipped"].append(f"skip    {_clean(shown)} — symlink to another place: {_clean(os.readlink(old))}")
                continue
            if not old.is_dir():
                continue
            try:
                workdir.check_key(name)
            except ValueError:
                out["skipped"].append(f"skipped {_clean(repr(shown))} — not a valid folder name")
                continue
            new = new_dir(self.repo, name)
            # a remnant after a partial merge (its sign file already moved) belongs to the JDI key in the new place
            if not is_sign(old) and not (new.is_dir() and not new.is_symlink() and is_sign(new)):
                out["skipped"].append(f"skipped {_clean(shown)} — not a JDI {'program' if 'parallel' in legacy else 'task'} folder")
                continue
            try:
                if not os.path.lexists(new):
                    new.parent.mkdir(parents=True, exist_ok=True)
                    self._place(old, new, folder=True)
                    out["moved"].append(name)
                elif new.is_symlink() or not new.is_dir() or not _inside(new, self.repo):
                    out["conflicts"].append((name, 1))
                else:
                    changed, n = self._merge(old, new)
                    if changed:
                        out["moved"].append(name)
                    if n:
                        out["conflicts"].append((name, n))
            except FileNotFoundError:
                continue  # another run moved it meanwhile
            except OSError as e:
                out["failed"].append(f"failed  {_clean(name)}: {_clean(type(e).__name__)} — rerun install.sh --update")
        try:
            os.rmdir(base)  # only when empty
        except OSError:
            pass
        return out


def _in_work(project: Path) -> tuple[set[str], set[str]]:
    """(task keys, program names) the resume mark points at."""
    tasks, programs = set(), set()
    for e in resume.raw_marks(project):
        if isinstance(e.get("task"), str):
            (programs if e.get("command") == "jdi-parallel" else tasks).add(e["task"])
    return tasks, programs


def _limited(lines: list[str], what: str) -> list[str]:
    return lines[:SHOWN] + ([f"… {len(lines) - SHOWN} more {what}"] if len(lines) > SHOWN else [])


def move(project: Path) -> list[str]:
    """The output lines; [] — nothing to move."""
    project = Path(project)
    work_tasks, work_programs = _in_work(project)
    moved_t, moved_p, conflict, skipped, other = [], [], [], [], []
    git_failed = False
    for repo in workdir.repo_roots(project):
        prefix = "" if repo == project else _rel(project, repo) + "/"
        mover = Mover(repo, _clean(prefix))
        groups = [(workdir.LEGACY_TASKS, workdir.task_dir, workdir.is_task_folder, workdir.TASKS_REL, moved_t)]
        if repo == project:
            groups.append((workdir.LEGACY_PARALLEL, workdir.parallel_dir,
                           lambda d: any((d / n).is_file() for n in workdir.PROGRAM_SIGNS), workdir.PARALLEL_REL, moved_p))
        for legacy, new_dir, is_sign, new_base, bucket in groups:
            r = mover.group(legacy, new_dir, is_sign, new_base)
            bucket += r["moved"]
            for key, n in r["conflicts"]:
                conflict.append(f"conflict {_clean(key)}: {n} file(s) differ — compare by hand: "
                                f"{_clean(prefix)}{legacy}/{_clean(key)}/")
            skipped += r["skipped"]
            other += r["failed"] + r["warn"]
        git_failed = git_failed or mover.git_failed
    lines = []
    if moved_t:
        mark = sorted(set(moved_t) & work_tasks)
        lines.append(f"moved   {len(moved_t)} task(s): {workdir.LEGACY_TASKS} -> {workdir.TASKS_REL}"
                     + (f" (in work: {', '.join(map(_clean, mark))} — restart the session)" if mark else ""))
    if moved_p:
        mark = sorted(set(moved_p) & work_programs)
        lines.append(f"moved   {len(moved_p)} program(s): {workdir.LEGACY_PARALLEL} -> {workdir.PARALLEL_REL}"
                     + (f" (in work: {', '.join(map(_clean, mark))} — restart the coordinator)" if mark else ""))
    docs = project / "docs"
    if lines and docs.is_dir() and not docs.is_symlink() and not os.listdir(docs):
        lines[-1] += "; docs/ is empty"
    if git_failed:
        lines.append("git mv failed — git status shows delete + new")
    return lines + _limited(conflict, "conflict(s)") + _limited(skipped, "skipped") + other


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not Path(argv[1]).is_dir():
        print("usage: move_tasks.py <project>", file=sys.stderr)
        return 2
    for line in move(Path(argv[1])):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
