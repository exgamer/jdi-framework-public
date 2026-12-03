#!/usr/bin/env python3
"""Project task journal between tasks: the status of each `{TASKS}/<key>/` is derived from its artifacts, nobody keeps
the journal by hand. Decisions between tasks are not stored here — they go to «Project rules» of `AGENTS.md` through Phase 8.

  journal.py status <project>   — project summary (`/jdi` without a task): the backlog (open rows by level, top 5), tasks
                                  done in 14 days, the task table — status, where it stopped, red base, date
  journal.py brief <project>    — up to 8 lines: unfinished tasks (SessionStart hook — `tools/resume/resume.py hook`)

Task status:
- "Done" — the task is finished: `result.md` exists, for `/jdi-mr` — a non-empty «Result» section in `mr-<n>.md` (or the
  folder holds only `rules-log.md` — a role without a task); no resume mark, no rows without a status in `rules-log.md`;
- "Waiting for decision" — "yes" to commit (task finished and a `/jdi`, `/jdi-fix` or `/jdi-mr` mark is set, or «Now» is
  the final phase), log review (task finished, rows without a status in `rules-log.md`), answers («Now: Phase 2»; no
  line — no `answers.md`, but `requirements.md`, `design.md`, `state.md` or `bug.md` exists);
- "Interrupted" — the task is not finished and the last agent of the task in the metrics journal `.jdi/metrics.jsonl`
  is "cut", or there is no resume mark (removed or older than 14 days — `tools/resume/resume.py`) while a «Now» line,
  `state.md` or `mr-<n>.md` exists;
- "In progress" — a mark is set, otherwise;
- no status — anything else (old tasks, files of one-off roles `/jdi-analyst`, `/jdi-qa`, `/jdi-review`): not a journal
  task — `status` shows it as "no status", `brief` hides it.
The `/jdi-mr` mark is set on the MR number — its task is the folder with `mr-<n>.md`.
Where — the «Now» line from `plan.md`, `state.md` or `bug.md` (format — `NOW_RE`, `approaches/process/role-chain.md`,
«Session restart»); off-format — said so. Red base — the last run of the task's `checks.jsonl`
(`tools/selfcheck/selfcheck.py`): failures in the base, new ones in the last run.
Russian forms of the parsed tokens are still accepted (`tools/lang/terms.py`).

`finish_now(task_dir, note)` — the writer of the final «Now» form, used by `resume.py done`: a finished task (`result.md`
exists) gets the first «Now» line of `plan.md`, `state.md` or `bug.md` rewritten to `<label as in the file> done — <note>`
(the project's language label stays); no `result.md`, no «Now» line or the line already final «done» — nothing is written.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "resume"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
import resume  # noqa: E402 — resume puts tools/modules (workdir) on the path
from terms import en, forms, rx, starts  # noqa: E402
from workdir import (TASK_REF, TASKS_REL, journal_row, journal_text, old_tasks_line, repo_roots, task_dir as folder_of,  # noqa: E402
                     tasks_root, work_path)

PHASE, STEP = rx("now.phase"), rx("now.step")
NOW_RE = re.compile(rf"{rx('now.label')}: ({PHASE} [0-8]|(?i:{STEP}) [\w-]+), {rx('now.next')} — (\S.*)")
# the final forms a coordinator writes: «Now: Phase 8 — rules-log review …», «Now: done — committed …»
NOW_FINAL = re.compile(rf"{rx('now.label')}: (?:({PHASE} [0-8])|(?i:done|finished|завершен\w*|задача завершена|готово))"
                       r"\s*[—–:-]\s*(\S.*)")
NOW_LINE = re.compile(rf"^[\s>*_-]*{rx('now.label')}(?: \([^)]*\))?[*_]*:")  # "Now the tariffs…" — not it
STATE_FILES = ("plan.md", "state.md", "bug.md")
ANSWERS, COMMIT, LOG_REVIEW = "answers to questions", '"yes" to commit', "log review"
# «Now» phase → what the task waits for; in `bug.md` (/jdi-fix) the final phase is 5
WAITS = {"bug.md": {"Phase 2": ANSWERS, "Phase 5": COMMIT},
         "": {"Phase 2": ANSWERS, "Phase 7": COMMIT, "Phase 8": LOG_REVIEW}}
LOG_STATUS = re.compile(
    rf"^(?:{'|'.join(re.escape(f) for k in ('rlog.framework_proposed', 'rlog.framework', 'rlog.project', 'rlog.leave') for f in forms(k))})"
    r"\b[\s,—-]*(\d{4}-\d{2}-\d{2})?$")
LOG_TYPES = {"dispute", "gap", "contradiction", "project-outside-rules", "deviation", "decision-on-the-way", "style",
             "review", "sdk", "model", "framework"}
LEGACY_LOG_TYPES = {
    "спор": "dispute", "пробел": "gap", "противоречие": "contradiction",
    "проект-вне-правил": "project-outside-rules", "отступление": "deviation", "отклонение": "deviation",
    "решение-по-рекомендации": "decision-on-the-way", "решение (а)": "decision-on-the-way",
    "стиль": "style", "ревью": "review", "sdk": "sdk", "модель": "model", "фреймворк": "framework",
}
FRAMEWORK_PROPOSAL = re.compile(r"^(?:framework\b|фреймворк\b)", re.IGNORECASE)
# the status written at the end of the «Proposal» cell: «… — **F proposed** (2026-11-13)» (core/rules-evolution.md)
LOG_STATUS_MARK = re.compile(
    rf"\*\*\s*(?:{'|'.join(re.escape(f) for k in ('rlog.framework_proposed', 'rlog.framework', 'rlog.project', 'rlog.leave') for f in forms(k))})(?:\s*[—–:,-][^*]*)?\s*\*\*")  # «**L — a separate task**» too
CHECK_FIELD_MAX = 300  # a check row's reason fields are cut to this — after the machine paths are replaced
CHECK_CUT_FIELDS = ("reason", "affected_why")
BRIEF_MAX = 8
STATUS_MAX = 20
BACKLOG_TOP = 5  # backlog rows in the status summary
TEXT_MAX = 90
DONE = "Done"
IN_WORK = "In progress"
NO_STATUS = "no status"
MR_FILE = re.compile(r"mr-(\d+)\.md")
MR_DONE = re.compile(rf"^{rx('mr.result')}[ \t]*\n(.*?)(?=^## |\Z)", re.M | re.S)


def place(raw: str) -> str:
    """Place of the «Now» line in English: `Phase N` or `step <role>`."""
    word, _, rest = raw.partition(" ")
    return f"{en('now.phase')} {rest}" if starts(word, "now.phase") else f"{en('now.step')} {rest}"


def now_line(text: str):
    """First «Now» line of a file: (place, next step) | "broken" | None."""
    for line in text.splitlines():
        if NOW_LINE.match(line):
            m = NOW_RE.fullmatch(line.strip())
            if m:
                return place(m.group(1)), m.group(2)
            f = NOW_FINAL.fullmatch(line.strip())
            if f:
                return (place(f.group(1)) if f.group(1) else "done"), f.group(2)
            return "broken"
    return None


def finish_now(task_dir: Path, note: str) -> Path | None:
    """Rewrite the first «Now» line of the finished task to `<label> done — <note>`; the file written, None — nothing to do."""
    if not (task_dir / "result.md").is_file():
        return None
    for name in STATE_FILES:
        path = task_dir / name
        if not path.is_file():
            continue
        raw = path.read_bytes().decode("utf-8", errors="surrogateescape")
        if not now_line(raw):
            continue
        lines = raw.splitlines(keepends=True)
        i = next(n for n, line in enumerate(lines) if NOW_LINE.match(line))
        final = NOW_FINAL.fullmatch(lines[i].strip())
        if final and not final.group(1):
            return None
        body = lines[i].rstrip("\r\n")
        eol = lines[i][len(body):]
        text = " ".join(note.split()) or "done"
        lines[i] = f"{NOW_LINE.match(body).group(0)} done — {text}{eol}"
        tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        try:
            tmp.write_bytes("".join(lines).encode("utf-8", errors="surrogateescape"))
            shutil.copymode(path, tmp)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
        return path
    return None


# the log review line `Review: <date>` after the table (core/rules-evolution.md); several — the latest counts
REVIEW_RE = re.compile(rf"^\s*{rx('rlog.review')}\s*:\s*(\d{{4}}-\d{{2}}-\d{{2}})", re.M)
LEGACY_BEFORE = "2026-11-16"  # statuses dated earlier — set before the review line existed: taken as reviewed
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def review_date(text: str) -> str | None:
    return max(REVIEW_RE.findall(text), default=None)


def framework_log_rows(path: Path):
    """Yield deviation references for modern and legacy task log tables."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return
    type_col, proposal_col = 1, 7
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] in ("#", "№"):
            type_col = next((i for i, cell in enumerate(cells) if starts(cell, "rlog.col.type")), 1)
            proposal_col = next((i for i, cell in enumerate(cells)
                                 if starts(cell, "rlog.col.proposal") or cell.casefold() == "куда предлагается"), None)
        if proposal_col is None or not re.fullmatch(r"L\d+", cells[0]) or len(cells) <= max(type_col, proposal_col):
            continue
        kind = cells[type_col].casefold()
        kind = LEGACY_LOG_TYPES.get(kind, kind)
        if kind == "framework" or FRAMEWORK_PROPOSAL.match(cells[proposal_col].lstrip("*")):
            yield cells[0], kind if kind in LOG_TYPES else "framework"


def log_rows(path: Path) -> list[tuple[str, bool, bool, bool]]:
    """(row id, has a status, the status counts, a bare status letter — the whole cell) of `rules-log.md`. An older log with a separate «Status» column — its
    status counts as before. The current format — the status at the end of «Proposal» (or the cell is a bare status):
    counts when dated before LEGACY_BEFORE (set before the review line existed) or not later than the latest review line
    (undated — when a review line exists); otherwise it was set without the review and the row stays open. Rows of other
    tables (a review summary) — not the log."""
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    review = review_date(text)
    out, status_col, in_log = [], False, False
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue  # a blank line or text between log rows does not end the log: only another table header does
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not re.fullmatch(r"L\d+", cells[0]):
            if cells and cells[0] in ("#", "№"):  # a header row: the log table has «Proposal» or «Status» last
                status_col = bool(re.match(r"(?i)status|статус", cells[-1]))
                in_log = status_col or bool(re.match(r"(?i)proposal|предлож", cells[-1]))
            continue
        if not in_log:
            continue
        mark = LOG_STATUS_MARK.search(cells[-1])
        full = cells[-1] if LOG_STATUS.match(cells[-1]) else None  # a bare status — only in «Proposal» / «Status»
        if not mark and full is None:
            out.append((cells[0], False, False, False))
            continue
        if status_col:
            out.append((cells[0], True, True, False))
            continue
        d = DATE.search(cells[-1][mark.start():] if mark else full)
        d = d.group(0) if d else None
        ok = (d is not None and d < LEGACY_BEFORE) or (review is not None and (d is None or d <= review))
        out.append((cells[0], True, ok, not mark))
    return out


LOG_HEADER = ("| # | Type | Where | What happened | Rule / decision (link) | What was done | Who decided | Proposal |\n"
              "|---|------|-------|---------------|------------------------|---------------|-------------|----------|")


def append_log_row(path: Path, cells: list[str], once: str | None = None) -> str | None:
    """Append a row `| L<n> | <cells> |` to the log table of `rules-log.md` (core/rules-evolution.md, entry format) right
    after its last row — text after the table (the review line) stays below; no file — the header first. `once` — a mark
    already in the file: nothing is written. Returns the new row id or None. The log is committed: every cell goes through
    `workdir.journal_text` (the project root of `<project>/{TASKS}/<key>/rules-log.md` → `.`, temp and home folders)."""
    up = Path(os.path.abspath(path)).parents
    cells = [journal_text(up[3] if len(up) > 3 else path.parent, c) for c in cells]
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    if once and once in text:
        return None
    lines = text.splitlines()
    ids = [int(m.group(1)) for ln in lines if (m := re.match(r"\s*\|\s*L(\d+)\s*\|", ln))]
    rid = f"L{max(ids, default=0) + 1}"
    row = "| " + " | ".join([rid] + [c.replace("|", "/").replace("\n", " ").strip() or "—" for c in cells]) + " |"
    at = max((i for i, ln in enumerate(lines) if re.match(r"\s*\|\s*L\d+\s*\|", ln)), default=None)
    if at is None:  # no row yet: after the log header's separator, else a new table at the end
        head = next((i for i, ln in enumerate(lines) if re.match(r"\s*\|\s*(?:#|№)\s*\|", ln)
                     and re.search(r"(?i)proposal|предлож|status|статус", ln.rstrip(" |").rsplit("|", 1)[-1])), None)
        at = head + 1 if head is not None and head + 1 < len(lines) and re.match(r"\s*\|[\s|:-]+\|\s*$", lines[head + 1]) else None
    if at is None:
        lines += ([""] if lines and lines[-1].strip() else []) + LOG_HEADER.splitlines() + [row]
    else:
        lines.insert(at + 1, row)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rid


def open_log_rows(path: Path) -> int:
    """Rows without a status that counts (`log_rows`): no status, or one set without the review."""
    return sum(1 for _, _, ok, _ in log_rows(path) if not ok)


def stale_framework_rows(path: Path, days: int) -> int:
    """Open rows (`log_rows`) for the framework — type `framework` or a proposal starting with «framework» — over `days` days
    old: by the latest date in the row, an undated row — by the log file's last change."""
    open_ids = {rid for rid, _, ok, _ in log_rows(path) if not ok}
    if not open_ids:
        return 0
    edge = time.time() - days * 86400
    edge_day = time.strftime("%Y-%m-%d", time.gmtime(edge))
    file_old = path.stat().st_mtime < edge
    n = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0] not in open_ids:
            continue
        if not (cells[1].lower() == "framework" or re.match(r"(?i)\**framework", cells[-1])):
            continue
        dates = DATE.findall(line)
        n += (max(dates) < edge_day) if dates else file_old
    return n


def jsonl(path: Path) -> list[dict]:
    rows = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


CHECKS = "checks.jsonl"  # a task's check journal: runs, role attempts, model decisions — read and written only here


def check_path(task_dir: Path) -> Path:
    """The task's own check journal (the folder it runs in: the project root or a service repository)."""
    return task_dir / CHECKS


def check_row(task_dir: Path, row: dict) -> dict:
    """The row as `append_check` writes it — the check journal is committed: every text through `workdir.journal_row` (the
    project root of `<project>/{TASKS}/<key>` → `.`, temp and home folders), the reason fields cut to `CHECK_FIELD_MAX`
    after the replacement — callers do not cut; a caller comparing with a written row compares with this form."""
    up = Path(os.path.abspath(task_dir)).parents  # the given form, not resolved: `journal_text` adds the resolved one
    return journal_row(up[2] if len(up) > 2 else task_dir, row, dict.fromkeys(CHECK_CUT_FIELDS, CHECK_FIELD_MAX))


def append_check(task_dir: Path, row: dict) -> bool:
    """One row (`check_row`) into the task's own check journal (`check_path`); False — not written (no folder, a write
    error)."""
    if not task_dir.is_dir():
        return False
    row = check_row(task_dir, row)
    try:
        with check_path(task_dir).open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False


def project_check_journals(tasks_dir: Path) -> list[Path]:
    """Every task's own check journal under a `{TASKS}` folder."""
    return sorted(tasks_dir.glob(f"*/{CHECKS}"))


def check_journals(task_dir: Path) -> list[Path]:
    """`checks.jsonl` of a task: in the project's `{TASKS}/<key>/` and — a project of several repositories (its folder is
    not one, up to 3 levels deep, `workdir.repo_roots`) — in each nested repository's `{TASKS}/<key>/`: `selfcheck.py`
    runs from the service repository and writes there, role acceptance — at the project root."""
    project, key = task_dir.parents[2], task_dir.name  # <project>/{TASKS}/<key>
    out = [check_path(task_dir)] + [check_path(folder_of(r, key)) for r in repo_roots(project)]
    return [p for p in dict.fromkeys(out) if p.is_file()]


def check_rows(task_dir: Path) -> list[dict]:
    """Rows of every check journal of the task (`check_journals`): one journal — in its written order; several — merged by
    time, each journal's own order kept among equal times (rows without one — first)."""
    js = [jsonl(p) for p in check_journals(task_dir)]
    if len(js) <= 1:
        return js[0] if js else []
    return sorted([r for rows in js for r in rows], key=lambda r: str(r.get("time") or ""))


def check_rows_by_journal(task_dir: Path) -> list[list[dict]]:
    """The rows of each check journal apart: «the base», «the last run» are per repository — one repository's red is not
    hidden by a later green run of another."""
    return [jsonl(p) for p in check_journals(task_dir)]


NOT_RUNS = ("baseline", "attempt", "next", "time-base")  # attempts, escalations — models.py; not a check run


def red_base(task_dir: Path) -> str:
    red, new_red = set(), None
    for rows in check_rows_by_journal(task_dir):
        base = [r for r in rows if r.get("mode") == "baseline"]
        red |= set(base[-1].get("failures") or []) if base else set()
        red |= {f for r in rows for f in r.get("inherited") or []}  # lazy base: compared with a copy of the base per failure
        last = [r for r in rows if r.get("mode") not in NOT_RUNS]
        if last and last[-1].get("code") == 1:
            new_red = (new_red or 0) + len(last[-1].get("new") or [])
    parts = [f"base red — {len(red)}"] if red else []
    if new_red is not None:
        parts.append(f"last run red — {new_red}")
    return ", ".join(parts)


def mark_key(task: str) -> str:
    m = re.search(TASK_REF + "/", task)  # both layouts
    return m.group(1) if m else task


def mr_done(path: Path) -> bool:
    """Non-empty «Result» section in `mr-<n>.md` — `/jdi-mr` finished (`approaches/process/mr-threads.md`)."""
    m = MR_DONE.search(path.read_text(encoding="utf-8", errors="replace"))
    return bool(m and m.group(1).strip())


def task_info(task_dir: Path, marks: dict, cut: set) -> dict:
    files = {p.name for p in task_dir.iterdir() if p.is_file()}
    now, src = None, ""
    for name in STATE_FILES:
        if name in files:
            now = now_line((task_dir / name).read_text(encoding="utf-8", errors="replace"))
            if now:
                src = name
                break
    phase = now[0] if isinstance(now, tuple) else None
    waits = WAITS.get(src, WAITS[""])
    commands = set(marks.get(task_dir.name, set()))
    mrs = [MR_FILE.fullmatch(f).group(1) for f in files if MR_FILE.fullmatch(f)]
    if any(n in marks.get("jdi-mr", set()) for n in mrs):
        commands.add("jdi-mr")
    log_open = open_log_rows(task_dir / "rules-log.md")
    done = "result.md" in files or files == {"rules-log.md"} or any(mr_done(task_dir / f"mr-{n}.md") for n in mrs)
    if done:
        if commands & {"jdi", "jdi-fix", "jdi-mr"} or waits.get(phase) == COMMIT:
            status = f"Waiting for decision ({COMMIT})"
        elif log_open:
            status = f"Waiting for decision ({LOG_REVIEW} — rows {log_open})"
        else:
            status = DONE
    elif task_dir.name in cut:
        status = "Interrupted (agent cut off)"
    elif not commands:
        status = "Interrupted (no resume mark)" if now or "state.md" in files or mrs else NO_STATUS
    elif waits.get(phase) == ANSWERS or (
            now is None and "answers.md" not in files and files & {"requirements.md", "design.md", "state.md", "bug.md"}):
        status = f"Waiting for decision ({ANSWERS})"
    else:
        status = IN_WORK
    if now == "broken":
        where = f"«Now» in {src} is off-format"
    elif now:
        where = f"{now[0]}, next step — {now[1]}"
    else:
        where = "no artifacts" if not files else "no «Now» line"
    if len(where) > TEXT_MAX:
        where = where[:TEXT_MAX - 1] + "…"
    mtime = max([task_dir.stat().st_mtime] + [(task_dir / f).stat().st_mtime for f in files])
    return {"key": task_dir.name, "status": status, "where": where, "red": red_base(task_dir), "mtime": mtime}


def collect(project: Path) -> list[dict]:
    root = tasks_root(project)
    if not root.is_dir():
        return []
    marks = {}  # task key → commands; for `/jdi-mr` — "jdi-mr" → MR numbers
    for e in resume.load(project):
        if e["command"] == "jdi-mr":
            marks.setdefault("jdi-mr", set()).add(str(e["task"]).lstrip("!#"))
        else:
            marks.setdefault(mark_key(e["task"]), set()).add(e["command"])
    last = {}
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "metrics"))
    import metrics as mj  # noqa: PLC0415 — the metrics journal's owner
    for r in mj.project_rows(project):
        if r.get("kind") == "agent" and isinstance(r.get("key"), str) and r.get("role") != "orchestrator":
            last[r["key"]] = r.get("outcome")
    cut = {k for k, v in last.items() if v in forms("metrics.cut")}
    tasks = [task_info(d, marks, cut) for d in root.iterdir() if d.is_dir() and not d.name.startswith(".")]
    return sorted(tasks, key=lambda t: (t["status"] in (DONE, NO_STATUS), -t["mtime"]))


def brief_lines(project: Path) -> list[str]:
    tasks = [t for t in collect(project) if t["status"] not in (DONE, NO_STATUS)]
    shown = tasks if len(tasks) <= BRIEF_MAX else tasks[:BRIEF_MAX - 1]
    lines = [f"{t['key']} — {t['status']}: {t['where']}" + (f"; {t['red']}" if t["red"] else "") for t in shown]
    if len(shown) < len(tasks):
        lines.append(f"… {len(tasks) - len(shown)} more — `journal.py status`")
    return lines


def backlog_lines(project: Path, top: int = BACKLOG_TOP) -> list[str]:
    """The project backlog in two lines and its top open rows — its owner `tools/backlog/backlog.py`."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backlog"))
    import backlog  # noqa: PLC0415
    rows = [r for r in backlog.load(project) if (r["status"] or "open") == "open"]
    if not rows:
        return ["backlog: no open rows" + ("" if backlog.path_of(project).is_file() else " (no docs/backlog.md)")]
    counts = ", ".join(f"{lv} {n}" for lv in backlog.LEVELS if (n := sum((r["level"] or "—") == lv for r in rows)))
    return [f"backlog: {len(rows)} open ({counts}); top:"] + [f"- {backlog.brief(r)}" for r in rows[:top]] + \
        ([f"- … {len(rows) - top} more — `backlog.py list`"] if len(rows) > top else [])


def cmd_status(args):
    project = Path(args.project).resolve()
    tasks = collect(project)
    week = time.time() - 14 * 86400
    done = [t["key"] for t in tasks if t["status"] == DONE and t["mtime"] >= week]
    print("\n".join(backlog_lines(project)))
    print(f"done in 14 days: {', '.join(done[:10]) + (f' … +{len(done) - 10}' if len(done) > 10 else '') if done else 'none'}\n")
    old = old_tasks_line(project)
    if old:
        print(old + "\n")
    if not tasks:
        print(f"no tasks in {TASKS_REL}/")
        return
    print("| task | status | where | red | date |\n|---|---|---|---|---|")
    for t in tasks[:STATUS_MAX]:
        day = datetime.fromtimestamp(t["mtime"]).strftime("%Y-%m-%d")
        print(f"| {t['key']} | {t['status']} | {t['where'].replace('|', '/')} | {t['red'] or '—'} | {day} |")
    if len(tasks) > STATUS_MAX:
        rest = tasks[STATUS_MAX:]
        print(f"… {len(rest)} more, of them \"{DONE}\" — {sum(t['status'] == DONE for t in rest)}, "
              f"{NO_STATUS} — {sum(t['status'] == NO_STATUS for t in rest)}")


def cmd_brief(args):
    for line in brief_lines(Path(args.project).resolve()):
        print(line)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, func in (("status", cmd_status), ("brief", cmd_brief)):
        s = sub.add_parser(name)
        s.add_argument("project")
        s.set_defaults(func=func)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
