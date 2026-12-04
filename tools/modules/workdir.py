"""JDI work directory in a project — `.jdi/` (`core/contract.md`): module list, model config, marks,
metrics journal, map. The project's `.claude/` is only for the Claude Code runtime itself.

Transition: old paths `.claude/df-*` (and `.claude/dev-rules.md`, `.claude/models/`) are read when the new file is
missing — with one stderr line «old path … — move it: install.sh <project>» (`install.sh` moves them).
Tools always write the new path. Same for model address variables: `JDI_MODEL_*`, fallback `DF_MODEL_*`.
"""
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path, PurePosixPath

WORK = ".jdi"
TASK_TMP = "tmp/tasks/{key}"  # a task's run files under `.jdi/`: check logs, context packs, squeeze logs — never committed
TASK_KEY = re.compile(r"[\w.-]+")
TASKS = "tasks"  # task folders under `.jdi/`
TASKS_REL = f"{WORK}/{TASKS}"  # `.jdi/tasks` from the repository root, posix
LEGACY_TASKS = "docs/tasks"  # the old layout — only recognized and moved
TASK_SIGNS = frozenset({"spec.md", "requirements.md", "design.md", "plan.md", "brief.md", "answers.md", "result.md",
                        "state.md", "bug.md", "checks.jsonl", "rules-log.md", "usage.md"})  # a JDI task folder holds one
TASK_FILES = frozenset({  # every file the core roles and /jdi write into a task folder (`core/contract.md#task-folder`)
    "requirements.md", "design.md", "plan.md", "qa.md", "review.md", "threats.md", "critique.md", "factcheck.md",
    "bug.md", "delta.md", "answers.md", "brief.md", "result.md", "rules-log.md", "state.md", "spec.md", "issue.md",
    "usage.md", "checks.jsonl", "review-design.md", "review-state.json", "legacy-diff.md", "tracker-comment.md",
    "opinion.md", "security-audit.md", "ab.json"})
TASK_NUMBERED = frozenset({"requirements.md", "design.md", "plan.md", "rules-log.md", "answers.md"})  # define R/T/L/Q/I/S labels; ⊆ TASK_FILES
TASK_COMMON = frozenset({"spec.md", "design.md", "plan.md", "requirements.md", "state.md", "result.md"})  # a project's docs folder uses them too; ⊆ TASK_FILES
TASK_JOURNALS = ("checks.jsonl", "usage.md")  # files only the framework writes — a sign without the header check
TASK_REF = "(?:" + re.escape(TASKS_REL) + "|" + re.escape(LEGACY_TASKS) + ")/([A-Za-z0-9._-]+)"  # group 1 — the key
PARALLEL_REL = f"{WORK}/parallel"  # programs of `/jdi-parallel`, in the main copy
LEGACY_PARALLEL = "docs/parallel"
PROGRAM_SIGNS = frozenset({"program.md", "decisions.md"})
SKIP_DIRS = ("vendor", "node_modules")  # nested repositories under these (and hidden folders) are not the project's
LEGACY = {  # name in .jdi/ → old path from the project root
    "modules.json": ".claude/df-modules.json",
    "models.json": ".claude/df-models.json",
    "models.local.json": ".claude/df-models.local.json",
    "models": ".claude/models",
    "rules.md": ".claude/dev-rules.md",
    "metrics.jsonl": ".claude/df-metrics.jsonl",
    "resume.json": ".claude/df-resume.json",
    "map": ".claude/df-map",
    "intro-shown": ".claude/df-intro-shown",
}
# local state of .jdi/ — never committed: install.py writes these lines to `.jdi/.gitignore`
LOCAL = ["resume.json", "session.json", "metrics.jsonl", "guard.log", "stops.jsonl", "models.local.json", "settings.local.json", "systems-sources.json", "map/", "tmp/", "state/", "logs/", "sdk-ref/", "intro-shown", "__pycache__/", "*.pyc"]
STATE = "state"  # `.jdi/state/` — state a later run reads (not one-off, so not in `tmp/`)
STATE_FILES = (  # what lives in `.jdi/state/`
    "parallel-prompt.md", "parallel-restart.md", "restart-requested.json", "restart-ready.json", "system-context.log",
    "facts-<key>.json", "codex-session-*",
    "codex-usage/<task>/<thread>.json",
)
_told = set()
# the first line of `.gitignore` in a folder a run made under `.jdi/` of a project without the framework (`own_dir`)
UNMANAGED_MARK = "# jdi: made by a run in a project without the framework — delete this folder to clean up"
RACE_WAIT = 5.0  # seconds a run that lost the folder race waits for the winner's marked `.gitignore`


def _marked(f: Path):
    """`.gitignore` `f`: missing — None; its whole first line is `UNMANAGED_MARK` — True; no mark — False. A link, not a
    plain file, or the mark elsewhere than the whole first line — OSError (a look-alike is not the framework's)."""
    try:
        fd = os.open(f, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        return None
    with os.fdopen(fd, encoding="utf-8", errors="replace") as h:
        if not stat.S_ISREG(os.fstat(h.fileno()).st_mode):
            raise OSError(f"no own place: {f} is not a plain file")
        lines = h.read(1 << 16).splitlines()
    if lines and lines[0] == UNMANAGED_MARK:
        return True
    if any(UNMANAGED_MARK in x for x in lines):
        raise OSError(f"no own place: {f} carries the mark not as its whole first line")
    return False


def _plain_dir(d: Path, project: Path) -> bool:
    """The folder exists and is a real folder; missing — False; a link or not a folder — OSError."""
    try:
        st = os.lstat(d)
    except FileNotFoundError:
        return False
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise OSError(f"no own place: {d.relative_to(project).as_posix()} is a link or not a folder")
    return True


def _tracked(project: Path) -> bool:
    """Something under `.jdi/` is tracked by git — a repository may commit a «marked» folder; not a repository — False."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    try:
        r = subprocess.run(["git", "--no-pager", "-c", "core.fsmonitor=false", "ls-files", "-z", "--", WORK],
                           cwd=project, capture_output=True, text=True, env=env)
    except OSError:
        if (project / ".git").exists():
            raise OSError("no own place: git is not available to check what .jdi tracks") from None
        return False
    if r.returncode == 0:
        return bool(r.stdout)
    if "not a git repository" in r.stderr:
        return False
    raise OSError(f"no own place: git ls-files failed — {r.stderr.strip()[:200]}")


def _write_mark(d: Path) -> None:
    """`<d>/.gitignore` = the mark and `*` (it ignores itself too), through a temporary file: a parallel run writes the same."""
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".gitignore.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as h:
            h.write(UNMANAGED_MARK + "\n*\n")
        os.replace(tmp, d / ".gitignore")
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _wait_mark(d: Path, project: Path) -> bool:
    """A parallel run made `d` first: its marked `.gitignore` appears within `RACE_WAIT`."""
    end = time.monotonic() + RACE_WAIT
    while time.monotonic() < end:
        if _plain_dir(d, project) and _marked(d / ".gitignore"):
            return True
        time.sleep(0.02)
    return False


def own_dir(project, rel: str) -> Path:
    """The folder `<project>/<rel>` (`rel` — under `.jdi/`, posix; absolute or with `..` — ValueError), made if missing,
    in a place of the framework's own (`core/principles.md#own-place`). `.jdi/.gitignore` without `UNMANAGED_MARK` or a
    link (not followed) — an installed project: made with its parents. Otherwise the project is not the framework's: nothing under `.jdi` may be
    tracked by git; the first missing folder from `.jdi` down to `rel` is made alone and gets `.gitignore` = the mark and
    `*` before anything else is made (git status of the project stays the same); then the rest. Every existing part of
    the path is a real folder, not a link. No own place — OSError «no own place: …», nothing written: `rel` exists with no
    marked `.gitignore` on its path, a link on the path, something under `.jdi` tracked."""
    parts = PurePosixPath(rel).parts if isinstance(rel, str) and "\\" not in rel else ()
    if len(parts) < 2 or parts[0] != WORK or ".." in parts:
        raise ValueError(f"own_dir: {rel!r} is not a relative path under {WORK}/")
    project = Path(project)
    chain = [project.joinpath(*parts[:i]) for i in range(1, len(parts) + 1)]  # .jdi … rel
    missing, owned = None, False
    for i, d in enumerate(chain):
        if not _plain_dir(d, project):
            missing = i
            break
        ignore = d / ".gitignore"
        # `.jdi/.gitignore` a link — an installed project (install.py `write_local_ignore` leaves it): the mark counts
        # only in a plain file, the link is not opened; below `.jdi` a link stays refused
        mark = False if i == 0 and ignore.is_symlink() else _marked(ignore)
        if i == 0 and mark is False:  # an installed project: the old place
            chain[-1].mkdir(parents=True, exist_ok=True)
            return _inside(project, chain[-1])
        owned = owned or mark is True
    if _tracked(project):
        raise OSError(f"no own place: {WORK} has files tracked by git and no {WORK}/.gitignore of an installed project "
                      "(install.sh --update <project> writes it)")
    if missing is None and not owned:
        raise OSError(f"no own place: {rel} exists and is not the framework's")
    for d in chain[missing:] if missing is not None else ():
        try:
            os.mkdir(d)  # without parents: the folder above is checked — a link there is refused, not followed
        except FileExistsError:
            if not owned and not _wait_mark(d, project):
                raise OSError(f"no own place: {d.relative_to(project).as_posix()} appeared and is not the framework's") from None
            owned = True
            _plain_dir(d, project)
            continue
        if not owned:
            _write_mark(d)
            owned = True
    return _inside(project, chain[-1])


def _inside(project: Path, path: Path) -> Path:
    try:
        path.resolve().relative_to(project.resolve())
    except ValueError:
        raise OSError(f"no own place: {path} leads outside the project") from None
    return path


def state_path(project, name: str, write: bool = False) -> Path:
    """Path of state file `.jdi/state/<name>`. `write` — that path, its folder is made. Reading — the new path if the file
    exists, else the old `.jdi/tmp/<name>` if it exists, else the new path (no hint: hooks read on every start)."""
    new = Path(project) / WORK / STATE / name
    if write:
        new.parent.mkdir(parents=True, exist_ok=True)
        return new
    old = Path(project) / WORK / "tmp" / name
    return old if not new.exists() and old.exists() else new


def state_paths(project, name: str) -> list:
    """Both paths of a state file (new, old) — for deleting."""
    return [Path(project) / WORK / STATE / name, Path(project) / WORK / "tmp" / name]


def journal_text(root, text: str, limit=None) -> str:
    """A journal text (committed) without machine paths: the project root → `.`, the temp folder → `$TMPDIR`, the home
    folder → `~` (plain and resolved form, the longer first); then cut to `limit` — the cut after the replacement cannot
    leave a head of a path."""
    for real, mark in ((Path(root), "."), (Path(tempfile.gettempdir()), "$TMPDIR"), (Path.home(), "~")):
        for p in sorted({str(real), str(real.resolve())}, key=len, reverse=True):
            if len(p) > 1:
                text = text.replace(p, mark)
    return text if limit is None else text[:limit]


def journal_row(root, row, limits=None):
    """`journal_text` for every string in a row (`dict`/`list`, recursive); `limits` — a cut per top-level key."""
    limits = limits or {}
    if isinstance(row, dict):
        return {k: _clean(root, v, limits.get(k)) for k, v in row.items()}
    return _clean(root, row, None)


def _clean(root, v, limit):
    if isinstance(v, str):
        return journal_text(root, v, limit)
    if isinstance(v, dict):
        return {k: _clean(root, x, None) for k, x in v.items()}
    if isinstance(v, list):
        return [_clean(root, x, None) for x in v]
    return v


def check_key(key) -> str:
    """The key itself, or ValueError: only letters, digits, `_`, `.`, `-` (not `.` or `..`) — a key from the command line,
    a brief or a transcript must not lead a write elsewhere."""
    if not isinstance(key, str) or not TASK_KEY.fullmatch(key) or key in (".", ".."):
        raise ValueError(f"task key {key!r}: only letters, digits, `_`, `.`, `-` (not `.` or `..`)")
    return key


def tasks_root(root) -> Path:
    """`<root>/.jdi/tasks` — not created."""
    return Path(root) / WORK / TASKS


def task_dir(root, key, make: bool = False) -> Path:
    """The task folder `<root>/.jdi/tasks/<key>`; the key is checked before anything else; `make` — the folder is made."""
    d = tasks_root(root) / check_key(key)
    if make:
        d.mkdir(parents=True, exist_ok=True)
    return d


def task_prefixes() -> tuple:
    """Path prefixes of task folders, new and old — for «not task code» lists and leak scans."""
    return (TASKS_REL + "/", LEGACY_TASKS + "/")


def is_task_folder(path) -> bool:
    """A real folder (not a link) of a JDI task: it holds a framework journal (`checks.jsonl`, `usage.md`) or another sign
    file whose first line is the template header `# <Title> — <folder name>` — a project's own documents in the same
    place do not match."""
    d = Path(path)
    if d.is_symlink() or not d.is_dir():
        return False
    for name in sorted(TASK_SIGNS):
        f = d / name
        if f.is_symlink() or not f.is_file():
            continue
        if name in TASK_JOURNALS:
            return True
        try:
            with open(f, encoding="utf-8") as h:
                first = h.readline().strip()
        except (OSError, UnicodeDecodeError):
            continue
        if first.startswith("# ") and first.endswith(f" \u2014 {d.name}"):
            return True
    return False


def _folders(base: Path, signs) -> list:
    if not base.is_dir() or base.is_symlink():
        return []
    return sorted(d.name for d in base.iterdir() if d.is_dir() and not d.is_symlink() and signs(d))


def old_tasks(root) -> list:
    """Keys of JDI task folders in `<root>/docs/tasks`, sorted; no folder — []."""
    return _folders(Path(root) / LEGACY_TASKS, is_task_folder)


def old_programs(root) -> list:
    """Names of `/jdi-parallel` program folders in `<root>/docs/parallel` (a sign file inside), sorted."""
    return _folders(Path(root) / LEGACY_PARALLEL, lambda d: any((d / n).is_file() for n in PROGRAM_SIGNS))


def old_tasks_line(root):
    """One line about the old layout, or None: «old layout: N task(s) in docs/tasks — move them: install.sh --update <project>»."""
    t, g = old_tasks(root), old_programs(root)
    if not t and not g:
        return None
    parts = []
    if t:
        parts.append(f"{len(t)} task(s) in {LEGACY_TASKS}")
    if g:
        parts.append(f"{len(g)} program(s) in {LEGACY_PARALLEL}")
    return f"old layout: {' and '.join(parts)} \u2014 move them: install.sh --update <project>"


def repo_roots(project, depth: int = 3) -> list:
    """The project and its nested repositories (`*/.git` … down to `depth` levels, default 3; not under `.jdi`, `vendor/`,
    `node_modules/` or a hidden folder) — only when the project is not itself a repository (the rule of the journal
    reader). The one source of nested repositories: `pack.nested_repos`, the start check (`depth=1`)."""
    project = Path(project)
    out = [project]
    if not (project / ".git").exists():
        for level in range(1, depth + 1):
            for g in sorted(project.glob("*/" * level + ".git")):
                rel = g.parent.relative_to(project).parts
                if any(x.startswith(".") or x in SKIP_DIRS for x in rel) or g.parent.is_symlink():
                    continue
                if g.parent not in out:
                    out.append(g.parent)
    return out


def ignore_lines(task_artifacts: str) -> list:
    """Lines of `.jdi/.gitignore`: the local state, and `/tasks/` (anchored to `.jdi/`) when task artifacts are `local`."""
    return list(LOCAL) + ([f"/{TASKS}/"] if task_artifacts == "local" else [])


def parallel_dir(root, name) -> Path:
    """The program folder `<root>/.jdi/parallel/<name>`; the name is checked like a task key, before anything else."""
    return Path(root) / PARALLEL_REL / check_key(name)


def task_tmp(project, key: str) -> Path:
    """The task's run files folder `.jdi/tmp/tasks/<key>/` (made if missing): logs and packs a run writes stay out of the
    task folder (`task_dir`), which a project may commit. A key other than letters, digits, `_`, `.`, `-` (or `.`,
    `..`) — ValueError before anything is written: a key from the command line must not lead the write elsewhere."""
    check_key(key)
    d = Path(project) / WORK / TASK_TMP.format(key=key)
    d.mkdir(parents=True, exist_ok=True)
    return d


def hint(old: str):
    """One line per process and path — to stderr: stdout of hooks and tools is parsed."""
    if old not in _told:
        _told.add(old)
        print(f"old path `{old}` — move it: install.sh <project>", file=sys.stderr)


def work_path(project, name: str) -> Path:
    """Path of work file `.jdi/<name>`; missing but the old one exists — the old one (with a hint)."""
    new = Path(project) / WORK / name
    if new.exists() or name not in LEGACY:
        return new
    old = Path(project) / LEGACY[name]
    if old.exists():
        hint(LEGACY[name])
        return old
    return new


def env(name: str):
    """Environment variable `JDI_…`; unset — the old `DF_…` (with a hint)."""
    v = os.environ.get(name)
    if v or not name.startswith("JDI_"):
        return v
    old = "DF_" + name[4:]
    v = os.environ.get(old)
    if v and old not in _told:
        _told.add(old)
        print(f"old variable {old} — rename it to {name}", file=sys.stderr)
    return v
