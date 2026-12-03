#!/usr/bin/env python3
"""How similar work was done before: a local search over the project's past tasks — `{TASKS}/*/`
requirements, design, threats, answers, rules-log, result — by the words of the new task. Prints links, not retellings:
the analyst and the architect read the sections they need instead of exploring the code again. Read-only, no external
services, nothing kept outside the repository.

  history.py <project> --text TEXT | --text -  [--task KEY] [--limit N] [--file answers.md]…

`--task` — the current task, left out; `--limit` — sections printed (default 8); `--file` — only these artifacts
(`answers.md` — past answers to the questions of a new list, `skills/jdi/SKILL.md`, Phase 2). A section — a `## `/`### ` heading of an
artifact with its text, a long one — in pieces of 30 lines; score — distinct query words found in it (a word — 4+ letters, matched by its first 5 letters, a
4-letter word with a Russian ending vowel by 3: «тариф» ≈ «тарифы», «цена» ≈ «цены»; generic words of any task do not count), a heading match counts
twice; one task — at most 3 sections. Output, best first:
`{TASKS}/<key>/<file>:<line> «<heading>» — <date> — <words>`; the date — the file's last commit (`git log`), no
git — its modification date. Nothing found — one line. Exit 0; 2 — bad arguments.
"""
from __future__ import annotations

import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
import workdir  # noqa: E402 — the task folder

FILES =("requirements.md", "design.md", "threats.md", "answers.md", "rules-log.md", "result.md")
WORD = re.compile(r"[^\W\d_]{4,}", re.U)
HEADING = re.compile(r"^(#{2,3})\s+(.+?)\s*$")
STOP = {stem for w in (  # generic words of any task — by stem, so every form counts
    "this that with from have will should must when then into only also each which their there these those would could "
    "task tasks user users need needs make made value values field fields "
    "задача чтобы нужно надо после перед через между который будет может можно если тогда также только этот этого есть "
    "свой свои свою своего должен пользователь видеть сделать добавить нужен работа данные список списка значение поле поля случай")
    .split() for stem in [w[:3] if len(w) == 4 and w[-1] in "аяыиоеуюьйё" else w[:5]]}
LINE_MAX = 200
LIMIT = 8  # sections printed (`--limit`)
CHUNK = 30  # lines of a section piece
PER_TASK = 3  # sections of one task at most: other tasks get a place


def stem(word: str) -> str:
    """First 5 letters; a 4-letter word with a Russian ending vowel — first 3 («цена», «цены» ≈ «цен»), other 4-letter
    words whole («card» ≠ «cart»)."""
    w = word.lower()
    return w[:3] if len(w) == 4 and w[-1] in "аяыиоеуюьйё" else w[:5]


def stems(text: str) -> set[str]:
    return {stem(w) for w in WORD.findall(text)} - STOP


def sections(path: Path) -> list[tuple[int, str, str]]:
    """[(line, heading, body)] — `## `/`### ` sections, a long one in pieces of `CHUNK` lines (the link points into it);
    text before the first heading — under the file name."""
    try:
        lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return []
    out, start, head, body = [], 1, path.name, []

    def flush():
        for k in range(0, max(len(body), 1 if head != path.name else 0), CHUNK):  # a heading without text — itself
            line = start + k + 1 if k and head != path.name else start + k  # the first piece — the heading line
            out.append((line, head, "\n".join(body[k:k + CHUNK])))
    for i, line in enumerate(lines, 1):
        m = HEADING.match(line)
        if m:
            flush()
            start, head, body = i, m.group(2), []
        else:
            body.append(line)
    flush()
    return out


def file_date(project: Path, path: Path) -> str:
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%cs", "--", str(path)], cwd=project, capture_output=True, text=True)
    except OSError:  # no git
        r = None
    if r and r.returncode == 0 and r.stdout.strip():
        return r.stdout.strip()
    return datetime.date.fromtimestamp(path.stat().st_mtime).isoformat()


def search(project: Path, text: str, task: str | None, limit: int, files=FILES) -> list[str]:
    query = stems(text)
    if not query:
        return []
    found = []
    for task_dir in sorted(workdir.tasks_root(project).glob("*/")):
        if task_dir.name == task:
            continue
        for name in files:
            path = task_dir / name
            if not path.is_file():
                continue
            for line, head, body in sections(path):
                hs, bs = stems(head) & query, stems(body) & query
                score = 2 * len(hs) + len(bs - hs)
                if score >= 2:
                    found.append((score, path, line, head, sorted(hs | bs)))
    found.sort(key=lambda x: (-x[0], str(x[1]), x[2]))
    dates: dict[Path, str] = {}
    out, per_task = [], {}
    for score, path, line, head, words in found:
        if len(out) >= limit or per_task.get(path.parent, 0) >= PER_TASK:
            continue
        per_task[path.parent] = per_task.get(path.parent, 0) + 1
        date = dates.setdefault(path, file_date(project, path))
        row = f"{path.relative_to(project).as_posix()}:{line} «{head}» — {date} — {', '.join(words)}"
        out.append(row if len(row) <= LINE_MAX else row[:LINE_MAX - 1] + "…")
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Past tasks of the project similar to this one")
    ap.add_argument("project")
    ap.add_argument("--text", required=True)
    ap.add_argument("--task")
    ap.add_argument("--limit", type=int, default=LIMIT)
    ap.add_argument("--file", action="append", choices=FILES, help="only these artifacts (answers.md — past answers)")
    a = ap.parse_args(argv)
    project = Path(a.project).resolve()
    if not project.is_dir() or a.limit < 1:
        print(f"history.py: no directory {project}" if not project.is_dir() else "history.py: --limit must be 1+")
        return 2
    text = sys.stdin.read() if a.text == "-" else a.text
    rows = search(project, text, a.task.strip("/") if a.task else None, a.limit, tuple(a.file or FILES))
    print("\n".join(rows) if rows else f"history: no similar past tasks ({workdir.TASKS_REL}/*)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
