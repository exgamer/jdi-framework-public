"""Paths a shell line stages with `git add` — by an allow list: the commit's file set (the workshop diff review, the
leak check before a commit) counts the untracked files these paths add.

`added(lines)` reads the original words of each line (`guard.split_commands` + `shlex.split`), not the normalized
commands of the stops. A line gives a path list only when every simple command in it is `git commit …`, a read-only
`git status|diff|log|show …` or `git add` with options from `ADD_OPTIONS` and literal paths; a command substitution may
only be a `cat` of a quoted here-document (the usual commit message). Anything else — `None` («not parsed»): the caller
counts every untracked file. Not parsed also: an assignment prefix (`GIT_INDEX_FILE=…`), a git option before the
subcommand (`-C`, `-c`, `--git-dir`…), an alias, a wrapper (`xargs`, `sh -c`, `find -exec`), `$` or a backquote in a
path, a glob (`*?[`), braces, a leading `~` or `:`, `.`, `-A`, `-u`, `--all`, `--pathspec-from-file`, a redirection,
an unquoted here-document with an expansion, a `shlex` error.
"""
from __future__ import annotations

import os
import re
import shlex
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from guard import split_commands  # noqa: E402 — the stops' own line splitter

READ_ONLY = {"status", "diff", "log", "show"}
ADD_OPTIONS = {"-f": True, "--force": True, "-v": False, "--verbose": False, "-N": False, "--intent-to-add": False}
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([\w.-]+)\1")


class GitAdd(NamedTuple):
    paths: list[str]
    force: bool


def expands(part: str) -> bool:
    """An unquoted here-document whose body has `$` or a backquote: the shell runs what it names."""
    m = HEREDOC.search(part)
    return bool(m) and not m.group(1) and bool(re.search(r"[$`]", part[m.end():]))


def literal(path: str) -> bool:
    """A path git takes as it is: no shell expansion left by `shlex`, no glob, no magic pathspec, not the whole tree."""
    return bool(path) and not re.search(r"[$`*?\[{}<>]", path) and not path.startswith(("~", ":")) \
        and path.rstrip("/") not in (".", "./.")


def message_sub(body: str) -> bool:
    """A command substitution that only prints a quoted here-document: `$(cat <<'EOF' … EOF)`."""
    parts, subs = split_commands(body)
    if subs:
        return False
    for part in parts:
        m = HEREDOC.search(part)
        if not part.startswith("cat") or not m or not m.group(1) or part[:m.start()].strip() != "cat":
            return False
    return True


def command(tokens: list[str]) -> tuple[list[str], bool] | None:
    """One simple command: `([], False)` — allowed, adds nothing; `(paths, force)` — `git add`; `None` — not parsed."""
    if len(tokens) < 2 or tokens[0] != "git":
        return None
    sub, args = tokens[1], tokens[2:]
    if sub == "commit" or sub in READ_ONLY:
        return [], False
    if sub != "add":
        return None
    paths, force, after = [], False, False
    for a in args:
        if not after and a == "--":
            after = True
        elif not after and a.startswith("-"):
            if a not in ADD_OPTIONS:
                return None
            force = force or ADD_OPTIONS[a]
        elif literal(a):
            paths.append(a)
        else:
            return None
    return paths, force


def line_added(line: str) -> GitAdd | None:
    parts, subs = split_commands(line)
    if not all(message_sub(s) for s in subs):
        return None
    paths, force = [], False
    for part in parts:
        if expands(part):
            return None
        try:
            tokens = shlex.split(part)
        except ValueError:
            return None
        got = command(tokens)
        if got is None:
            return None
        paths += got[0]
        force = force or got[1]
    return GitAdd(paths, force)


def from_root(paths: list[str], cwd, root) -> list[str] | None:
    """Paths as the shell in `cwd` gives them to git → paths from `root`; one outside `root` — None. Symlinks of the
    folders resolved on both sides (the session folder and the project root may be named through a link)."""
    base, top = Path(os.path.realpath(cwd)), Path(os.path.realpath(root))
    out = []
    for p in paths:
        full = Path(os.path.normpath(base / p))
        full = Path(os.path.realpath(full.parent)) / full.name if full.name else full
        if full == top:
            return None
        try:
            out.append(full.relative_to(top).as_posix())
        except ValueError:
            return None
    return out


def added(lines: list[str], cwd=None, root=None) -> GitAdd | None:
    """Paths the `git add` commands of the lines stage; `GitAdd([], False)` — no `git add`; `None` — not parsed (see
    the module docstring). `force` — `-f`/`--force` was given (ignored files are added too). `cwd` and `root` — the
    folder the line runs in (the runtime hook's `cwd`) and the project root: the paths are returned from the root, a path
    outside it or the root itself — None; no `cwd` — the line is taken as run in the root."""
    paths, force = [], False
    for line in lines:
        got = line_added(line)
        if got is None:
            return None
        paths += got.paths
        force = force or got.force
    if cwd is not None and root is not None and paths:
        paths = from_root(paths, cwd, root)
        if paths is None:
            return None
    return GitAdd(paths, force)
