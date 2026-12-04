#!/usr/bin/env python3
"""Role result check — the mechanical part of accepting a role result (`approaches/process/role-chain.md`, «Accepting
a role result»): an empty or failed model answer is an error, not a result.

  result.py check <role> <project root> <key> [--answer FILE] [--id T] [--model M] [--dry-run]
      — the agent's final answer: FILE, `-` or none — stdin; the outcome is an attempt row of `{TASKS}/<key>/checks.jsonl`
        (`--id` — plan task, `--model` — default the role's current model) for `tools/models/models.py next`: the
        orchestrator's acceptance call; a gated role (developer, `program` step performer) passing — no row: its
        acceptance row is written by `selfcheck.py gate --accept` (one acceptance — one row). `--dry-run` — an agent checking its own answer: the same checks, no row; an empty
        answer — a hint to pass it (`--answer FILE` or stdin), not a finding.
      `rules-log.md` format findings — printed (exit 1), not charged to the role: no attempt row of their own; the same
        for `brief.md:` (a report kind without the slot row `report.base`). Documents for people of the task folder
        (`report.kinds` files, `security-audit.md`): the section of unchecked claims (`claims.py`), no internal references,
        a spec `<stem>.json` beside a kind file, no html/pdf/docx without a spec (`people_problems`, any role)
  result.py mr <project root> <key> <number>
      — `{TASKS}/<key>/mr-<number>.md` of `/jdi-mr` (mr-threads.md, Step 4): `## ` headings only from the template. Exit 1 — fix; 2 — no `mr-<number>.md`
  result.py final <project root> <key>
      — the task's final report `{TASKS}/<key>/result.md` (`/jdi` Phase 7, `/jdi-fix`), before the report is shown:
        written; a «Not checked:» line; usage — `usage.md` or «spend not measured»; a `plan.md` with done rows — none left
        pending, in progress or blocked unless the report says «not finished»; a task handed to `/jdi-parallel` (a report of
        up to 3 lines naming it) — written only. Exit 1 — fix result.md

Checks: the final answer is empty or near-empty (under MIN_CHARS characters without spaces; empty while the artifact
passes, for a role with an artifact — the answer was not passed: exit 2, nothing recorded; empty with artifact problems —
the artifact's reason first); cut off — no «Not checked:» line among its last TAIL non-empty lines
(`core/principles.md#not-checked`); a repeated call on the same answer and artifacts with the same outcome — no second attempt row
(roles with a mandatory artifact: a new attempt rewrites it); the role's artifact in
`{TASKS}/<key>/` is missing or empty (ARTIFACTS; `?name` — checked only when present; a role not listed — a module's
own role — the answer only); the artifact's template (English and Russian forms — `tools/lang/terms.py`): mandatory
sections (SECTIONS), `## ` headings only from the template (HEADINGS: `design.md` — exact, plus the section a project
module names by `Section:` in its `design.questions` file (`headings`), `requirements.md` (not in a direction
chain without `code`), `bug.md`, `threats.md` — a form as the prefix), table columns
(COLUMNS, `threats.md`: each tag of a row's cell (comma-separated) in a catalog or named in `rules-log.md`, «Layer» without a file/function, a test file
named in «Test» exists and holds the named test), `qa.md` names every AC*, S*.a and I* defined in `requirements.md` (a line starting with the id, not a mention in text) and Th* of `threats.md`
(ids with a letter suffix `ACC1`, `ThC1` — their own; a cell may hold an escaped `\\|`),
`rules-log.md` header columns (LOG_COLS), rows with the header's cell count, an `L<n>` id, a Type from the list, no status set without the review
(`journal.py` `log_rows`: dated before 2026-11-16 or not later than the `Review: <date>` line; a proposal is not a decision), and a Proposal framework / project /
leave (`core/rules-evolution.md`); reports (REPORTS):
`review.md` — per round: Summary counts = rows of the Security/Errors/Warnings/Info tables, verdict recomputed from them
(`review.md`, «Report»), each finding row — an id `R<n>` in the `#` column, unique through the file, a tag kebab-case 2–5 words, its section = its catalog level (catalogs of the framework copy:
`review-tags.md`, security catalogs) or [WARNING] for an «inherited» finding or a security tag, a tag in no catalog —
a `rules-log.md` line naming it; `critique.md`/`factcheck.md` — `tag [LEVEL]` cells by the catalog, verdict from them;
any report — rounds ≤ 3 (`core/principles.md`, «Limit — 3 rounds»; more with «Review round N: yes» in
`answers.md`; a preamble before «Round 1» without findings or a verdict is part of round 1); a code review's last round 2+ —
a «State ref: <sha>» line, a commit of the project or a nested repository (review.md, «Repeat round»); a [SECURITY] row — «Confirmation» by reading / not
confirmed — <reason> / confirmed by a test <file>::<name> (the file — at the project root or in a nested repository — holds the test; security-audit.md#confirm-by-test) / confirmed by a run on the stand — <command>, <YYYY-MM-DD>;
review with `bug.md` — the last `prefix` row of `checks.jsonl` (through `journal.py`) code 0, the bug.md «Check on the
pre-fix copy» line «fails» or «did not run» with a reason (that line only; the template line as is — a finding) or a
`bugfix-no-failing-test` finding (bugfix.md, «Bug fix review»). Architect: `plan.py` findings of `plan.md` without the «Now»
line, the migration approval before the Phase 2 answers and the per-row findings of rows already done (the header size — while no row has started), `delta.md` lines not
closed and section names missing from design.md (planning.md#delta); a note to the orchestrator, not the role's fail — a
delta run inside a stage with no `contract` line naming a row not started (`plan.py delta_early`); a direction performer
(a module's own role of a chain without `code` and `factcheck`) — facts in the result or changed project `.md`
(`facts.py scan --any --changed`): add the `factcheck:critic` step (role-chain.md#facts-step).
Gates of the developer — `tools/selfcheck/selfcheck.py gate`, not here. Output — up to 5 lines, the reason.
An answer over ANSWER_LINES (15) non-empty lines — a finding of its own (`length_problem`, after the empty/cut one; not in the hooks).
Also a library: `answer_problem(text)`, `cut_problem(text)` — for runtime hooks (empty or cut last answer of a role agent).
Exit: 0 — accepted by this check; 1 — empty or failed result (the reason); 2 — bad arguments, an unknown role (the list:
core roles of `core/contract.md#chain` and modules' own roles), no task folder or (`--dry-run`) no answer.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "lang"))
sys.path.insert(0, str(DF / "tools" / "journal"))
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.insert(0, str(DF / "tools" / "guard"))
import claims  # noqa: E402
from journal import LOG_TYPES  # noqa: E402
from workdir import task_dir  # noqa: E402
from terms import TERMS, en, forms, is_term, rx, starts, which  # noqa: E402

MIN_CHARS = 20
OPTIONAL = ["?rules-log.md"]  # any role may write a deviation log line
ARTIFACTS = {
    "analyst": ["requirements.md"],
    "architect": ["design.md", "plan.md"],
    "security": ["threats.md"],
    "qa-cases": ["qa.md"],
    "qa-tests": ["qa.md"],
    "review": ["review.md"],
    "factcheck": ["factcheck.md"],
    "critic": ["critique.md"],
    "code": ["?bug.md"],
}
SECTIONS = {  # file → heading terms that must be present
    "requirements.md": ["result.section.criteria"],
    "design.md": ["design.section.concurrency"],
    "bug.md": [f"bug.section.{k}" for k in ("symptom", "test", "cause", "fix", "data", "out")],
}
CONCEPT_SECTIONS = [f"design.section.{k}" for k in ("boundaries", "entities", "contracts", "adr")]  # planning.md#concept
HEADINGS = {  # `## ` headings only from these: design.md — exact, the rest — a form + a non-word character or the end
    "design.md": [k for k in TERMS if k.startswith("design.section.")],
    "requirements.md": ["result.section.criteria"] + [k for k in TERMS if k.startswith("req.section.")],
    "bug.md": [k for k in TERMS if k.startswith("bug.section.")],
    "threats.md": ["threats.section.decisions"],
    "mr.md": [k for k in TERMS if k.startswith("mr.section.")],  # mr-<number>.md (`result.py mr`)
}
TEMPLATE = {"design.md": "planning.md, «design.md format»", "requirements.md": "analysis.md, «requirements.md format»",
            "bug.md": "bugfix.md, «bug.md»", "threats.md": "security.md, threats.md", "mr.md": "mr-threads.md, Step 4"}
LOG_COLS = [k for k in TERMS if k.startswith("rlog.col.")]  # rules-log.md header columns (prefix)
COLUMNS = {"threats.md": [k for k in TERMS if k.startswith("threats.col.")]}  # a table header with these columns
SHOW = 5
LEVELS = ("level.security", "level.error", "level.warning", "level.info")
SECTION_LEVEL = {"report.sec.security": "level.security", "report.sec.errors": "level.error",
                 "report.sec.warnings": "level.warning", "report.sec.info": "level.info"}
SUMMARY_LEVEL = {"report.row.security": "level.security", "report.row.errors": "level.error",
                 "report.row.warnings": "level.warning", "report.row.info": "level.info"}
VERDICTS = {"review.md": ("report.v.changes", "report.v.critical", "report.v.passed"),
            "critique.md": ("report.v.not_accepted", "report.v.accepted"),
            "factcheck.md": ("report.v.not_verified", "report.v.verified")}
PROPOSAL = re.compile(r"(?i)framework|project|leave|фреймворк|проект|остав|^\W*[FPLФПО]\b")
TEST_FILE = re.compile(r"[\w./-]+\.(?:go|php|py|ts|tsx|js|java|kt|swift|dart)\b")
TEST_NAME = re.compile(r"\b(?:Test[A-Z_]\w*|test_\w+|test[A-Z]\w*)\b")
TAG = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+){1,4}$")
CAT_ROW = re.compile(r"^\|\s*`([a-z0-9][a-z0-9-]+)`\s*\|\s*([^|]*)\|")
ROUND = re.compile(rf"^#{{1,6}}\s*{rx('report.round')}\s+(\d+)", re.I)
TAG_LEVEL = re.compile(r"`([a-z0-9][a-z0-9-]*)`\s*(\[[^\]]+\])")
MAX_ROUNDS = 3
FINDING_ID = re.compile(r"R\d+")
# the approval right after the number («Review round 4: yes», «Круг ревью 4 — да»): «not approved», «no — ok after R3» do not count
EXTRA_ROUND = re.compile(rf"{rx('answers.review-round')}\s*(\d+)[\s:—–\-]*(?<!\w){rx('answers.yes')}(?!\w)", re.I)
STATE_REF = re.compile(rf"^\W*{rx('report.state-ref')}\W*:\s*`?([0-9a-f]{{7,40}})\b", re.I | re.M)


def extra_round(answers: str) -> int:
    """The last round of a report (review, critique, factcheck) the user approved past the limit: `Review round 4: yes` in
    answers.md; none — MAX_ROUNDS."""
    return max([MAX_ROUNDS] + [int(m.group(1)) for m in EXTRA_ROUND.finditer(answers)])


def state_ref_problems(lines: list[str], where: str, project: Path | None) -> list[str]:
    """Round 2+ of review.md: the `State ref: <sha>` line — the state before the fix the brief passed (review.md, «Repeat
    round»); with the project — the ref is a commit of the project or a nested repository (`git stash create` gives one)."""
    m = STATE_REF.search("\n".join(lines))
    if not m:
        return [f"{where}: no «{en('report.state-ref')}: <sha>» line — the reviewed state before the fix from the brief "
                f"(review.md, «Repeat round»); the brief has none — ask the orchestrator for it"]
    if project is None:
        return []
    import subprocess  # noqa: PLC0415
    sys.path.insert(0, str(DF / "tools" / "context"))
    from pack import nested_repos  # noqa: PLC0415
    repos = [project] * (project / ".git").exists() + [project / r for r in nested_repos(project)]
    if not repos:  # not a git project — nothing to resolve against
        return []
    for repo in repos:
        r = subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{m.group(1)}^{{commit}}"], capture_output=True)
        if r.returncode == 0:
            return []
    return [f"{where}: {en('report.state-ref')} {m.group(1)} — not a commit of the project or its nested repositories "
            f"(`git stash create` before the fix, review.md, «Repeat round»)"]


def answer_problem(text: str | None) -> str | None:
    """Reason the final answer is empty, or None. None input — answer unknown: not judged."""
    if text is None:
        return None
    n = len(re.sub(r"\s", "", text))
    if n == 0:
        return "the final answer is empty"
    if n < MIN_CHARS:
        return f"the final answer is near-empty ({n} characters)"
    return None


TAIL = 10  # the «Not checked» line among the answer's last non-empty lines: a summary cut before it lacks it


def cut_problem(text: str | None) -> str | None:
    """Reason the answer looks cut off — no `Not checked:` line among its last TAIL non-empty lines
    (core/principles.md#not-checked), or None. None or empty input — not judged here (answer_problem)."""
    if not text or not text.strip():
        return None
    tail = [line for line in text.splitlines() if line.strip()][-TAIL:]
    if any(claims.is_not_checked(line) for line in tail):
        return None
    return (f"the answer does not end with «{en('result.not-checked')}: <what and the risk>» (nothing — «"
            f"{en('result.not-checked')}: —»): cut off or incomplete (core/principles.md#not-checked)")


ANSWER_LINES = 15  # the summary to the orchestrator — up to this many non-empty lines (subagent.md, «Summary to the orchestrator»)


def length_problem(text: str | None) -> str | None:
    """Reason the answer is longer than ANSWER_LINES non-empty lines, or None. None or empty input — not judged."""
    if not text or not text.strip():
        return None
    n = len([line for line in text.splitlines() if line.strip()])
    if n <= ANSWER_LINES:
        return None
    return (f"the answer has {n} non-empty lines, over {ANSWER_LINES} (approaches/process/subagent.md, "
            f"«Summary to the orchestrator»)")


def level_key(text: str) -> str | None:
    found = [(text.find(f), k) for k in LEVELS for f in forms(k) if f in text]
    return min(found)[1] if found else None


def catalog() -> dict[str, tuple[set[str], bool]]:
    """Tag → (levels allowed by its catalog row, security tag) from the catalogs of this framework copy."""
    out = {}
    tags = [DF / "approaches" / "process" / "review-tags.md"] + sorted(DF.glob("modules/*/review-tags.md"))
    sec = [DF / "approaches" / "process" / "security.md"] + sorted(DF.glob("modules/*/security.md"))
    for path in tags + sec:
        if not path.is_file():
            continue
        inside = path in tags
        for line in path.read_text(encoding="utf-8", errors="ignore").split("\n"):
            if path in sec and line.startswith("## "):
                inside = line.startswith(forms("tags.security_catalog"))
            m = inside and CAT_ROW.match(line)
            if m:
                levels = {k for k in LEVELS for f in forms(k) if f in m.group(2)}
                out[m.group(1)] = (levels, path in sec)
    return out


def cells(line: str) -> list[str]:
    """Cells of a table row; an escaped `\\|` (Markdown) stays inside its cell as `|`."""
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def is_sep(line: str) -> bool:
    return bool(re.fullmatch(r"\s*\|[\s|:-]+\|?\s*", line))


def heading_key(text: str, keys) -> str | None:
    h = re.sub(r"^[^\w\[]+", "", text).strip().casefold()
    return next((k for k in keys for f in forms(k) if h.startswith(f.casefold())), None)


def rounds(text: str) -> list[tuple[int, list[str]]]:
    """[(round, lines)] — the report split by «Round N» headings; the first part is round 1. A preamble before the first
    heading «Round 1» with no findings section and no verdict (a title, the scope) — part of round 1, not a round of its own."""
    out = [(1, [])]
    for line in text.split("\n"):
        m = ROUND.match(line)
        if m:
            out.append((int(m.group(1)), []))
        out[-1][1].append(line)
    if len(out) > 1 and out[1][0] == 1 and verdict(out[0][1], tuple(k for ks in VERDICTS.values() for k in ks))[1] == "" and not any(
            x.startswith("#") and heading_key(x.lstrip("#"), SECTION_LEVEL) for x in out[0][1]):
        out[1] = (out[1][0], out[0][1] + out[1][1])
        out.pop(0)
    return out


def verdict_raws(lines: list[str], keys) -> list[str]:
    """The verdict values of a round: `| Verdict | … |` rows and `Verdict: …` lines, then lines that are only a verdict
    (`**NOT ACCEPTED**`, `## ACCEPTED`)."""
    out = []
    for line in lines:
        c = cells(line) if line.lstrip().startswith("|") else None
        if c and len(c) > 1 and is_term(c[0].strip("*"), "report.verdict"):
            out.append(c[1])
            continue
        m = re.match(rf"^\W*{rx('report.verdict')}\W*:\W*(.+)", line.strip(), re.I)
        if m:
            out.append(m.group(1))
    bare = {f.casefold() for k in keys for f in forms(k)}
    return out + [x.strip() for x in lines if x.strip() and x.strip(" *_#>`.:").casefold() in bare]


def verdict(lines: list[str], keys) -> tuple[str | None, str]:
    """(verdict key | None, raw value) of the round's first verdict (`verdict_raws`)."""
    for raw in verdict_raws(lines, keys)[:1]:
        rest, found = raw, []
        for k in keys:  # longest first: «NOT ACCEPTED» before «ACCEPTED»
            for f in forms(k):
                if f in rest:
                    found.append(k)
                    rest = rest.replace(f, " ")
                    break
        return (found[0] if len(found) == 1 else None), raw.strip()
    return None, ""


def verdict_twice(lines: list[str], keys, where: str) -> list[str]:
    """Two verdicts in one round — a later round written without its «Round N» heading: its rows would be counted here."""
    n = len(verdict_raws(lines, keys))
    return [f"{where}: {n} verdicts in one round — each next round under its heading «## Round N» "
            f"(role-chain.md, «Direction chain»)"] if n > 1 else []


def tag_problems(tag: str, level: str, row: str, cat: dict, log: str, where: str) -> list[str]:
    if tag not in cat and not TAG.match(tag):  # catalog tags of one word (ssrf, xss) are valid
        return [f"{where}: tag «{tag}» — kebab-case, 2–5 English words (review.md, «Tags»)"]
    if tag not in cat:
        return [] if re.search(rf"`?{re.escape(tag)}`?", log) else \
            [f"{where}: tag `{tag}` is in no catalog — a rules-log.md line proposing it (review-tags.md, intro)"]
    allowed, security = cat[tag]
    if not allowed or level in allowed:
        return []
    if level == "level.warning" and (security or re.search(rx("report.inherited", "selfcheck.inherited"), row, re.I)):
        return []
    return [f"{where}: `{tag}` as {en(level)}, catalog — {' / '.join(en(k) for k in LEVELS if k in allowed)} "
            f"(inherited — [WARNING] with «inherited»)"]


def confirm_problems(cell: str | None, tag: str, where: str, project: Path | None) -> list[str]:
    """A [SECURITY] finding's «Confirmation»: by reading / not confirmed — <reason> / confirmed by a test <file>::<name> /
    confirmed by a run on the stand — <command, date> (core/principles.md#env-runs),
    the test file exists and holds the test (review.md, «Report»; security-audit.md#confirm-by-test)."""
    statuses = (f"{en('report.conf.reading')} / {en('report.conf.not')} — <reason> / {en('report.conf.test')} <file>::<name> / "
                f"{en('report.conf.stand')} — <command, date>")
    if cell is None:
        return [f"{where}: [SECURITY] `{tag}` — no «{en('report.col.confirmation')}» column: {statuses} (security-audit.md#confirm-by-test)"]
    v = cell.strip("*` ")
    test = re.match(rf"(?i){rx('report.conf.test')}\W*([\w./-]+)::(\w+)", v)
    known = {"report.conf.reading", "report.conf.rechecked", "report.conf.not", "report.conf.test", "report.conf.stand"}
    if claims.confirmation(v) not in known:  # `by a source`, `by a calculation` are statuses of report kinds, not of code findings
        return [f"{where}: [SECURITY] `{tag}` — «{en('report.col.confirmation')}» «{v[:40]}», need {statuses} (security-audit.md#confirm-by-test)"]
    if test and project is not None:
        sys.path.insert(0, str(DF / "tools" / "context"))
        from pack import nested_repos  # noqa: PLC0415 — the nested repositories of a multi-repo project (as check_journals)
        f = next((p for p in [project / test.group(1)] + [project / r / test.group(1) for r in nested_repos(project)]
                  if p.is_file()), None)  # the project root or any nested repository
        if f is None:
            return [f"{where}: [SECURITY] `{tag}` — test file {test.group(1)} does not exist (the project root and its nested repositories)"]
        if test.group(2) not in read(f):
            return [f"{where}: [SECURITY] `{tag}` — {test.group(1)} has no test {test.group(2)}"]
    return []


def review_problems(name: str, text: str, cat: dict, log: str, project: Path | None = None) -> list[str]:
    out, seen = [], set()
    for rnd, lines in rounds(text):
        where = f"{name} round {rnd}" if rnd > 1 else name
        counts, summary, section, tag_col, id_col, conf_col = {k: 0 for k in LEVELS}, {}, None, None, None, None
        for line in lines:
            if line.startswith("#"):
                section, tag_col = heading_key(line.lstrip("#"), SECTION_LEVEL), None
                continue
            if not line.lstrip().startswith("|") or is_sep(line):
                continue
            c = cells(line)
            key = which(c[0].strip("*"), *SUMMARY_LEVEL)
            if key and len(c) > 1 and re.fullmatch(r"\d+", c[1]):
                summary[SUMMARY_LEVEL[key]] = int(c[1])
                continue
            if section is None:
                continue
            if tag_col is None:  # the table header
                tag_col = next((i for i, h in enumerate(c) if is_term(h, "report.col.category", "report.col.vulnerability")), 2)
                conf_col = next((i for i, h in enumerate(c) if is_term(h, "report.col.confirmation")), None)
                id_col = next((i for i, h in enumerate(c) if h in ("#", "№")), None)
                if id_col is None:
                    out.append(f"{where}: {line.strip()[:40]}… — no `#` column: findings get ids R1, R2… (review.md, «Report»)")
                continue
            tag = c[tag_col].strip("`* ") if tag_col < len(c) else ""
            if tag in ("", "—", "-"):
                continue
            if id_col is not None:
                fid = c[id_col].strip("`* ") if id_col < len(c) else ""
                if not FINDING_ID.fullmatch(fid):
                    out.append(f"{where}: finding `{tag}` — id «{fid}», need R<n> (review.md, «Report»)")
                elif fid in seen:
                    out.append(f"{where}: finding id {fid} repeats — ids go through the file, a round goes on from the last")
                seen.add(fid)
            level = SECTION_LEVEL[section]
            counts[level] += 1
            if level == "level.security":
                out += confirm_problems(c[conf_col] if conf_col is not None and conf_col < len(c) else None, tag, where, project)
            out += tag_problems(tag, level, line, cat, log, where)
        out += [f"{where}: Summary {en(k)} = {summary[k]}, table rows — {counts[k]}" for k in LEVELS
                if k in summary and summary[k] != counts[k]]
        got, raw = verdict(lines, VERDICTS[name])
        s, e = counts["level.security"], counts["level.error"]
        want = ("report.v.critical",) if s or e >= 4 else ("report.v.changes", "report.v.critical") if e else ("report.v.passed",)
        if got is None:
            out.append(f"{where}: no verdict — {' / '.join(en(k) for k in VERDICTS[name])}" + (f" («{raw[:40]}»)" if raw else ""))
        elif got not in want:
            out.append(f"{where}: verdict {en(got)}, but [SECURITY] {s}, [ERROR] {e} → {en(want[0])} (review.md, «Report»)")
    last, code = rounds(text)[-1], any(x.startswith("#") and heading_key(x.lstrip("#"), {"report.sec.security": 1})
                                       for x in text.split("\n"))  # a codeless review (no Security section) has no git state
    if name == "review.md" and last[0] > 1 and code:
        out += state_ref_problems(last[1], f"{name} round {last[0]}", project)
    return out


def table_report_problems(name: str, text: str, cat: dict, log: str, project: Path | None = None) -> list[str]:
    """critique.md / factcheck.md: `tag [LEVEL]` cells by the catalog; verdict negative iff an [ERROR]/[SECURITY] row."""
    out = []
    for rnd, lines in rounds(text):
        where = f"{name} round {rnd}" if rnd > 1 else name
        errors = 0
        for line in lines:
            if not line.lstrip().startswith("|") or is_sep(line):
                continue
            for tag, lvl in TAG_LEVEL.findall(line):
                level = level_key(lvl)
                if level is None:
                    out.append(f"{where}: `{tag}` {lvl} — not a level")
                    continue
                errors += level in ("level.security", "level.error")
                out += tag_problems(tag, level, line, cat, log, where)
        out += verdict_twice(lines, VERDICTS[name], where)
        got, raw = verdict(lines, VERDICTS[name])
        neg, pos = VERDICTS[name]
        if got is None:
            out.append(f"{where}: no verdict — {en(pos)} / {en(neg)}" + (f" («{raw[:40]}»)" if raw else ""))
        elif (got == neg) != bool(errors):
            out.append(f"{where}: verdict {en(got)} with [ERROR] rows: {errors} → {en(neg if errors else pos)}")
    return out


REPORTS = {"review.md": review_problems, "critique.md": table_report_problems, "factcheck.md": table_report_problems}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore") if path.is_file() else ""


def threats_problems(text: str, folder: Path) -> list[str]:
    """threats.md rows: tag in a catalog (or a rules-log.md line), «Layer» — no file or function, a named test exists."""
    out, cols, cat, log = [], None, None, read(folder / "rules-log.md")
    project = folder.parents[2]
    for line in text.split("\n"):
        if not line.lstrip().startswith("|") or is_sep(line):
            cols = None if not line.lstrip().startswith("|") else cols
            continue
        c = cells(line)
        if cols is None:
            cols = {k: next((i for i, h in enumerate(c) if starts(h, f"threats.col.{k}")), None) for k in ("tag", "layer", "test")}
            continue
        if not re.fullmatch(r"Th[A-Z]{0,3}\d+", c[0]):
            continue
        get = lambda k: c[cols[k]] if cols[k] is not None and cols[k] < len(c) else ""  # noqa: E731
        tags, layer, test = get("tag"), get("layer"), get("test")
        for tag in (t.strip("`* ") for t in re.split(r"[,;/]|\s+\+\s+", tags)):  # several tags of one threat — each
            if not tag or tag in ("—", "-"):
                continue
            cat = catalog() if cat is None else cat
            if tag not in cat and (not TAG.match(tag) or not re.search(rf"\b{re.escape(tag)}\b", log)):
                out.append(f"threats.md {c[0]}: tag «{tag}» is in no catalog — a catalog tag or a rules-log.md line "
                           f"proposing it (security.md, «New vulnerability classes»)")
        if re.search(r"/|::|\(\)|\.\w{2,4}\b", layer):
            out.append(f"threats.md {c[0]}: layer «{layer[:40]}» — only the layer, no file or function (security.md, threats.md)")
        names = TEST_NAME.findall(TEST_FILE.sub(" ", test))
        for f in TEST_FILE.findall(test):
            p = project / f
            if not p.is_file():
                out.append(f"threats.md {c[0]}: test file {f} does not exist — name an existing test or describe the case")
            elif names and not any(n in read(p) for n in names):
                out.append(f"threats.md {c[0]}: {f} has no test {', '.join(names)}")
    return out


def coverage_problems(text: str, folder: Path) -> list[str]:
    """qa.md names every AC*, negative S*.a and invariant I* of requirements.md and every Th* of threats.md (testing.md, jdi-qa Step 2).
    AC and S*.a — only definitions (a line starting with the id: `- AC1 …`, `1. AC1 …`, `### AC1 …`, `| AC1 |`, `  - S1.a …`), not
    references to other stages' or tasks' ids in text or a «Sources» line (`[MVP] S1.c`); ids with a letter suffix (`ACC1`, `ThC1`) — their own."""
    req, th = read(folder / "requirements.md"), read(folder / "threats.md")
    want = list(dict.fromkeys([p + n for p, n in re.findall(r"^[\s>*|#-]*(?:\d+[.)]\s*)?\**(AC[A-Z]{0,3})-?(\d+)\b", req, re.M)]
                              + re.findall(r"^[\s>*|#-]*(?:\d+[.)]\s*)?\**(S\d+\.[a-z])\b", req, re.M)
                              + re.findall(r"^[\s>*|#-]*(?:\d+[.)]\s*)?\**(I\d+)\b", req, re.M)
                              + re.findall(r"^\|\s*(Th[A-Z]{0,3}\d+)\s*\|", th, re.M)))
    have = {x.replace("-", "") for x in re.findall(r"\b(?:AC[A-Z]{0,3}-?\d+|S\d+\.[a-z]|I\d+|Th[A-Z]{0,3}\d+)\b", text)}
    lost = [x for x in want if x not in have]
    return [f"qa.md: no case for {', '.join(lost[:8])}{' …' if len(lost) > 8 else ''} (jdi-qa, Step 2)"] if lost else []


SECTION_LINE = re.compile(r"^Section:\s*(.+?)\s*$", re.M)


def headings(name: str, project: Path | None) -> list[str]:
    """`## ` headings the file's template allows: the forms of HEADINGS[name]; for `design.md` also the section a module
    of the project names in its `design.questions` file (a line `Section: <heading>`; `core/modules.md`)."""
    out = [f for k in HEADINGS[name] for f in forms(k)]
    if name != "design.md" or project is None:
        return out
    try:
        sys.path.insert(0, str(DF / "tools" / "route"))
        from route import slot_files  # noqa: PLC0415 — the files of a slot over the project's modules
        for f in slot_files(project, "design.questions"):
            if f.is_file():
                out += [s for s in SECTION_LINE.findall(f.read_text(encoding="utf-8", errors="ignore")) if s not in out]
    except Exception:  # noqa: BLE001 — modules not parsed: the core template only
        pass
    return out


def template_heading(name: str, heading: str, allowed: list[str] | None = None) -> bool:
    """A `## ` heading is the template's (`allowed` — `headings`, else the core template's): design.md — a form exactly
    (plan.md refers to it); other files — a form followed by a non-word character or the end («Invariants (none —
    omit)», «Decisions needed from the product»)."""
    h = heading.strip("*_ ").casefold()
    fs = [f.casefold() for f in (headings(name, None) if allowed is None else allowed)]
    if name == "design.md":
        return h in fs
    return any(h == f or h.startswith(f) and not h[len(f)].isalnum() for f in fs)


def code_route(folder: Path) -> bool:
    """The task is not a direction chain without `code` — the analyst's requirements.md follows analysis.md (a direction
    without code — its own sections, e.g. «Questions», «Scope»)."""
    project = folder.parents[2] if len(folder.parents) > 2 else None
    if not project:
        return True
    try:
        sys.path.insert(0, str(DF / "tools" / "metrics"))
        from stats import route_of  # noqa: PLC0415
        if route_of(project, folder) != "chain":
            return True
        steps = role_chain(project, "analyst")
        return not steps or "code" in steps
    except Exception:  # noqa: BLE001 — unknown route: the template applies
        return True


def template_problems(name: str, text: str, folder: Path, sections: list[str] | None = None) -> list[str]:
    out = []
    heads = [h.strip() for h in re.findall(r"^#{1,6}\s+(.*)$", text, re.M)]
    for key in SECTIONS.get(name, []) if sections is None else sections:
        if not any(h.startswith(f) for h in heads for f in forms(key)):
            out.append(f"{name}: no section «{forms(key)[0]}»")
    if name in HEADINGS and (name != "requirements.md" or code_route(folder)):
        allowed = headings(name, folder.parents[2] if len(folder.parents) > 2 else None)
        out += [f"{name}: heading «## {h}» is not in the template — verbatim names ({TEMPLATE[name]})"
                for h in re.findall(r"^##\s+(.*?)\s*$", text, re.M) if not template_heading(name, h, allowed)]
    if name in COLUMNS:
        heads = [cells(line) for line in text.split("\n") if line.lstrip().startswith("|") and not is_sep(line)]
        if not any(all(any(starts(c, k) for c in row) for k in COLUMNS[name]) for row in heads):
            out.append(f"{name}: no table with columns {', '.join(en(k) for k in COLUMNS[name])}")
    if name == "rules-log.md":
        width = None
        for line in text.split("\n"):
            if not line.lstrip().startswith("|"):
                width = None
                continue
            if is_sep(line):
                continue
            c = cells(line)
            if width is None:
                width, head = len(c), [h.casefold() for h in c]
                col = {k: next((i for i, h in enumerate(head) if starts(h, k)), None) for k in LOG_COLS}
                t_col, p_col = col["rlog.col.type"], col["rlog.col.proposal"]
                if None in col.values():
                    out.append(f"{name}: header «{line.strip()[:60]}» — columns # | Type | Where | What happened | Rule / decision "
                               f"| What was done | Who decided | Proposal (core/rules-evolution.md, entry format)")
            elif len(c) != width or not re.fullmatch(r"L\d+", c[0]):
                out.append(f"{name}: row «{line.strip()[:50]}» — {len(c)} cells and id «{c[0]}», need {width} and L<n> "
                           f"(core/rules-evolution.md, entry format)")
            else:
                kind = re.split(r"[\s:,;(]", c[t_col].strip("`* "))[0].strip("`") if t_col is not None else ""
                if kind and not re.search("[а-яё]", kind, re.I) and kind not in LOG_TYPES:
                    out.append(f"{name}: {c[0]} type «{kind}» — one of {', '.join(sorted(LOG_TYPES))} (core/rules-evolution.md)")
                if p_col is not None and not PROPOSAL.search(c[p_col]):
                    out.append(f"{name}: {c[0]} proposal «{c[p_col][:30]}» — framework / project / leave (core/rules-evolution.md)")
    if name == "rules-log.md":
        sys.path.insert(0, str(DF / "tools" / "journal"))
        from journal import log_rows  # noqa: PLC0415 — one rule of «reviewed» for the journal, status.py and here
        for rid, has, ok, bare in log_rows(folder / name):
            if has and not ok and bare:
                out.append(f"{name}: {rid} — «Proposal» is a bare status letter: write the proposal as a word (framework / project / "
                           f"leave) with its reason; the status — only by the review (core/rules-evolution.md)")
            elif has and not ok:
                out.append(f"{name}: {rid} — a status in «Proposal» without the log review: a role and the coordinator write only "
                           f"the proposal (framework / project / leave); the status and «{en('rlog.review')}: <date>» — only by the "
                           f"user's answer at the review (core/rules-evolution.md); do not invent a review line — remove the status mark, keep the proposal")
    if name == "threats.md":
        out += threats_problems(text, folder)
    if name == "qa.md":
        out += coverage_problems(text, folder)
    if name in REPORTS:
        cat, log = catalog(), (folder / "rules-log.md")
        log = log.read_text(encoding="utf-8", errors="ignore") if log.is_file() else ""
        n = max(r for r, _ in rounds(text))
        if n > extra_round(read(folder / "answers.md")):
            out.append(f"{name}: round {n} > {MAX_ROUNDS} — stop, show the user what remains (core/principles.md, "
                       f"«Limit — 3 rounds»); a round the user approved — «{en('answers.review-round')} {n}: "
                       f"{en('answers.yes')}» in answers.md")
        out += REPORTS[name](name, text, cat, log, folder.parents[2] if len(folder.parents) > 2 else None)
    return out


def checked_hash(answer: str, role: str, folder: Path) -> str | None:
    """Hash of what the check saw — the answer and the role's artifacts: a repeated call on the same result is one attempt.
    A role without a mandatory artifact (developer) or an empty answer — None: two real attempts that both failed the same
    way (an empty answer, the artifact untouched) are not told apart from one call repeated, so both are counted."""
    import hashlib
    if not answer.strip() or not any(not n.startswith("?") for n in ARTIFACTS.get(role, [])):
        return None
    h = hashlib.sha256(answer.encode("utf-8", "ignore"))
    for name in ARTIFACTS.get(role, []):
        p = folder / name.lstrip("?")
        h.update(p.read_bytes() if p.is_file() else b"\0")
    return h.hexdigest()[:12]


def plan_problems(folder: Path) -> list[str]:
    """Architect: `plan.py` findings of `plan.md` without the «Now» line (the orchestrator writes it later, planning.md) and
    without «DB schema: yes» before the Phase 2 answers (`now=False`);
    `delta.md` lines not closed and section names not in `design.md` (planning.md#delta)."""
    sys.path.insert(0, str(DF / "tools" / "plan"))
    import plan  # noqa: PLC0415 — tools/plan/plan.py
    out = []
    if (folder / "plan.md").is_file():
        found = plan.problems(folder / "plan.md", now=False, skip_done=True)  # rows already done — old content, not this result
        out += [f"plan.md: {x}" for x in found[:SHOW]] + ([f"plan.md: … +{len(found) - SHOW} (plan.py check)"] if len(found) > SHOW else [])
    left = plan.delta_open(folder)
    if left:
        out.append(f"delta.md: {len(left)} line(s) without «— {en('plan.status.done')} (<sections, rows>)» ({', '.join(left[:3])}) — "
                   f"mark each applied line; not applied — say why in the answer (planning.md#delta)")
    out += [f"delta.md: {x}" for x in plan.delta_sections(folder)[:SHOW]]
    return out


def jdi(name: str) -> str:
    return name if name.startswith("jdi-") else f"jdi-{name}"


def role_chain(project: Path, role: str) -> list[str]:
    """Step roles (`jdi-` form for module roles, as `selfcheck.gated_roles`) of the one direction chain of the project's
    modules (slot `chain`, `core/contract.md#chain`) that has the role; none — []."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from manifest import chain, manifests, project_modules  # noqa: PLC0415
    core = set(chain_spec_roles())
    try:
        allm = manifests()
        names, _ = project_modules(project, allm)
        for c in dict.fromkeys(c for n in names if n in allm for c in chain(n, allm)):
            steps = [st.partition(":")[0] for st in allm[c].get("slots", {}).get("chain", [])]
            steps = [s if s in core else jdi(s) for s in steps]
            if (role if role in core else jdi(role)) in steps:
                return steps
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return []


def facts_note(role: str, folder: Path) -> str | None:
    """A chain without `code` whose own performer step (not a core role) just finished, no `factcheck` step: facts in the
    task result or changed project `.md` (`facts.py scan --any --changed`) — the `factcheck:critic` step is needed
    (role-chain.md#facts-step)."""
    project = folder.parents[2] if len(folder.parents) > 2 else None
    if not project or role in chain_spec_roles():
        return None
    steps, mine = role_chain(project, role), jdi(role)
    if not steps or "code" in steps or "factcheck" in steps:
        return None
    if re.search(r"factcheck", read(folder / "state.md")):  # the step already added (role-chain.md#facts-step)
        return None
    sys.path.insert(0, str(DF / "tools" / "facts"))
    import facts  # noqa: PLC0415 — tools/facts/facts.py
    found = facts.scan([folder] + facts.changed(project), True, project)
    if not found:
        return None
    after = steps[steps.index(mine) + 1:]
    where = next((f"before «{x}»" for x in after if x in ("critic", "review")), f"after «{mine}»")
    return (f"{len(found)} fact(s) in the result ({found[0][:80]}) and no factcheck step in the chain — add «factcheck:critic» "
            f"{where}, a line in state.md (role-chain.md#facts-step)")


def system_step(folder: Path) -> str | None:
    """The step of slot `chain.system-step` when the task runs a direction chain without `code` (role-chain.md#system-step):
    the analyst then writes `Subject:`; no slot, a chain with `code` or not this task's route — None. The route is the
    task's, not the project's (`stats.route_of`): a direction chain has `state.md` from its first step, the full path does
    not, the short path's `state.md` has the kind line `short` (it stays when the task goes up to the full path)."""
    project = folder.parents[2] if len(folder.parents) > 2 else None
    if not project:
        return None
    sys.path.insert(0, str(DF / "tools" / "metrics"))
    from stats import route_of  # noqa: PLC0415 — one reader of the task route
    if route_of(project, folder) != "chain":
        return None
    steps = role_chain(project, "analyst")
    if not steps or "code" in steps:
        return None
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from manifest import project_slot  # noqa: PLC0415
    vals = project_slot(project, "chain.system-step")
    return vals[0] if vals else None


SUBJECT = re.compile(rf"^\W*{rx('req.subject')}\W*:\W*(\w+)", re.I | re.M)


def subject(folder: Path) -> str | None:
    """`Subject:` of requirements.md: «system», «other», another word as is; no line — None."""
    m = SUBJECT.search(read(folder / "requirements.md"))
    if not m:
        return None
    word = m.group(1).casefold()
    return next((k.rsplit(".", 1)[1] for k in ("req.subject.system", "req.subject.other")
                 if word in {f.casefold() for f in forms(k)}), word)


def is_concept(folder: Path) -> bool:
    """design.md of the architect's concept mode: a line `Mode: concept` and no plan.md — a later `feature` with its plan is
    checked in full (planning.md#concept)."""
    return not (folder / "plan.md").is_file() and bool(re.search(rf"^\W*{rx('design.mode')}\W*:\W*concept\b", read(folder / "design.md"), re.I | re.M))


def system_note(folder: Path) -> str | None:
    """Analyst accepted, `Subject: system`, the slot's step not yet in state.md — add it before the questions."""
    step = system_step(folder)
    if not step or subject(folder) != "system" or re.search(rf"\b{re.escape(step.partition(':')[0])}\b", read(folder / "state.md")):
        return None
    return (f"Subject: system — add «{step}» right after the analyst, before the questions (Phase 1); a line in state.md "
            f"(role-chain.md#system-step)")


def chain_spec_roles() -> list[str]:
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from manifest import chain_spec  # noqa: PLC0415
    return chain_spec()[0]


def role_notes(role: str, folder: Path, accepted: bool = True) -> list[str]:
    """Notes for the orchestrator, not the role's fail (no attempt outcome, exit code unchanged): architect — a delta run
    inside a stage without a `contract` line (`plan.py delta_early`; planning.md#delta); a direction performer — the
    `factcheck` step needed (`facts_note`; only for an accepted result, not a dry run)."""
    if role == "analyst":
        try:
            note = system_note(folder) if accepted else None
        except Exception as e:  # noqa: BLE001 — a note must not break acceptance
            note = f"system step check not run ({type(e).__name__}) — see role-chain.md#system-step yourself"
        return [f"note (orchestrator, not the role's fail): {note}"] if note else []
    if role != "architect":
        if not accepted:
            return []
        try:
            note = facts_note(role, folder)
        except Exception as e:  # noqa: BLE001 — a note must not break acceptance
            note = f"facts check not run ({type(e).__name__}) — run facts.py scan --any yourself (role-chain.md#facts-step)"
        return [f"note (orchestrator, not the role's fail): {note}"] if note else []
    sys.path.insert(0, str(DF / "tools" / "plan"))
    import plan  # noqa: PLC0415 — tools/plan/plan.py
    early = plan.delta_early(folder)
    return [f"note (orchestrator, not the role's fail): {early}"] if early else []


PREFIX_VALUES = ("bug.prefix.fails", "bug.prefix.passes", "bug.prefix.not-run")


def prefix_line(bug: str) -> tuple[str | None, str]:
    """bug.md «Check on the pre-fix copy: fails / passes / did not run (why)» (bugfix.md, «bug.md»): (the first value term
    on the line — `bug.prefix.*`, «template» for the template line as is, None — no line or no value; the rest after it)."""
    m = re.search(rf"(?im)^[\s>*_-]*{rx('bug.prefix.line')}[*_]*\s*[^\n:]*?:(.*)$", bug)
    if not m:
        return None, ""
    v = m.group(1)
    hits = sorted((h.start(), h.end(), k) for k in PREFIX_VALUES for h in re.finditer(rf"(?i)(?<!\w){rx(k)}", v))
    if len({k for _, _, k in hits}) == 3 and re.search(rf"(?i){rx('bug.prefix.fails')}\s*/\s*{rx('bug.prefix.passes')}", v):
        return "template", v
    return (hits[0][2], v[hits[0][1]:]) if hits else (None, v)


def fix_review_problems(folder: Path, review: str) -> list[str]:
    """Review of a fix (`bug.md` in the folder): the last `prefix` run of `checks.jsonl` is code 0, or the review has
    `bugfix-no-failing-test`, or the bug.md «Check on the pre-fix copy» line says «fails» (a manual run) or «did not
    run» with a reason (bugfix.md, «Bug fix review»); the template line copied as is — a finding."""
    bug = folder / "bug.md"
    if not bug.is_file() or "bugfix-no-failing-test" in review:
        return []
    value, rest = prefix_line(read(bug))
    if value == "bug.prefix.fails":
        return []
    reason = re.sub(r"(?i)\((?:why|почему)\)", "", rest).strip(" *_`.—–-:()")
    if value == "bug.prefix.not-run" and len(reason) >= 3:
        return []
    sys.path.insert(0, str(DF / "tools" / "journal"))
    from journal import check_rows  # noqa: PLC0415 — the owner of checks.jsonl
    last = next((r for r in reversed(check_rows(folder)) if r.get("mode") == "prefix"), None)
    if last is not None and last.get("code") == 0:
        return []
    why = "no `selfcheck.py prefix` run" if last is None else f"the last `selfcheck.py prefix` run — code {last.get('code')}"
    line = en("bug.prefix.line")
    said = {"template": f"«{line}» is the template line as is — one value", "bug.prefix.not-run":
            f"«{line}: {en('bug.prefix.not-run')}» without a reason", "bug.prefix.passes": f"«{line}: {en('bug.prefix.passes')}»",
            None: f"no «{line}: {en('bug.prefix.fails')} / {en('bug.prefix.not-run')} (why)» line"}[value]
    return [f"review.md: {why}, bug.md — {said}, no `bugfix-no-failing-test` finding (bugfix.md, «Bug fix review»)"]


PEOPLE = ("security-audit.md",)  # core files for people besides the report kinds (slot `report.kinds`): the section only
DOC_SUFFIXES = (".html", ".pdf", ".docx")
BASE_SLOT = re.compile(r"`report\.base`")


def people_files(project: Path, folder: Path) -> list[Path]:
    """Files of the task folder for people: the report kinds (slot `report.kinds` over the project modules) and PEOPLE."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from manifest import project_slot  # noqa: PLC0415
    try:
        kinds = [k for k in project_slot(project, "report.kinds") if isinstance(k, str)]
    except (OSError, ValueError, KeyError, TypeError):
        kinds = []
    return [folder / n for n in dict.fromkeys(kinds + list(PEOPLE)) if (folder / n).is_file()]


def people_problems(project: Path, folder: Path) -> list[str]:
    """Documents for people in the task folder: each report-kind file — the section of unchecked claims, no internal
    references, the block «How obtained» in the card, the forms of conditional and «Confirmation» tables, a spec
    `<stem>.json` beside it built from the Markdown (`"report": true`); `security-audit.md` — the section only; a top-level html/pdf/docx without a
    spec — not built through `report.base`; a report kind without the slot row `report.base` in the brief's table
    (`brief.md:` lines, like `rules-log.md:`, are not the role's fail)."""
    out, kinds = [], []
    for f in people_files(project, folder):
        text = read(f)
        if not text.strip():
            continue
        out += claims.problems(text, f.name)
        if f.name in PEOPLE:
            continue
        kinds.append(f)
        out += claims.self_contained(text, f.name, claims.task_labels(folder), folder=folder)
        lines = text.splitlines()
        a, b = claims.card(lines)
        out += claims.how_problems(lines[a:b], f.name, a)
        out += claims.form_problems(text, f.name)
        spec = f.with_suffix(".json")
        if not spec.is_file():
            out.append(f"{f.name}: no {f.stem}.json beside it — build it from this Markdown by slot `pdf.render` "
                       f"(`from-md`)")
        else:
            try:
                built = json.loads(read(spec))
            except ValueError:
                built = None
            if not (isinstance(built, dict) and built.get("report") is True):
                out.append(f"{spec.name}: not built from {f.name} — the spec of a report kind is built from its Markdown "
                           f"(slot pdf.render)")
    for f in sorted(folder.iterdir()) if folder.is_dir() else []:
        if f.suffix.lower() in DOC_SUFFIXES and f.is_file() and not f.with_suffix(".json").is_file():
            out.append(f"{f.name}: document for people not through `report.base` (spec `{f.stem}.json`, slot `pdf.render`)")
    brief = folder / "brief.md"
    if kinds and brief.is_file() and not BASE_SLOT.search(read(brief)):
        out.append(f"brief.md: report file {kinds[0].name} but no row `report.base` in the slot table — rebuild the table "
                   f"(`slots.py`) until the slot `report.base` is in it")
    return out


def artifact_problems(role: str, folder: Path) -> list[str]:
    out = []
    concept = role == "architect" and is_concept(folder)
    for name in (["design.md"] if concept else ARTIFACTS.get(role, [])) + OPTIONAL:
        optional, name = name.startswith("?"), name.lstrip("?")
        p = folder / name
        text = p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else None
        if text is None:
            out += [] if optional else [f"no artifact {name}"]
            continue
        if not text.strip():
            out += [] if optional else [f"artifact {name} is empty"]
            continue
        out += template_problems(name, text, folder, CONCEPT_SECTIONS if concept and name == "design.md" else None)
    if role == "architect" and not concept:
        out += plan_problems(folder)
    if role == "analyst" and (folder / "requirements.md").is_file() and subject(folder) not in ("system", "other"):
        step = system_step(folder)
        if step:
            out.append(f"requirements.md: no line «{en('req.subject')}: {en('req.subject.system')} | {en('req.subject.other')}» — "
                       f"a chain without code with slot chain.system-step ({step}) (approaches/process/analysis.md, format)")
    if role == "review":
        out += fix_review_problems(folder, read(folder / "review.md"))
    if len(folder.parents) > 2:
        out += people_problems(folder.parents[2], folder)
    return out


def final_problems(folder: Path) -> list[str]:
    """The task's final report `result.md` (skills/jdi/SKILL.md, Phase 7; jdi-fix): written; a «Not checked:» line
    (core/principles.md#not-checked); usage — `usage.md` or «spend not measured»; a `plan.md` with done rows — no row left
    pending, in progress or blocked, unless the report says the task is «not finished» (no row done — a plan-only task;
    a status off the list — not judged). A task handed to `/jdi-parallel` (up to 3 lines naming it) — written only."""
    text = read(folder / "result.md")
    if not text.strip():
        return [f"no result.md in {folder} — the final report is copied there (skills/jdi/SKILL.md, Phase 7)"]
    if "/jdi-parallel" in text and len([x for x in text.splitlines() if x.strip()]) <= 3:  # «handed to /jdi-parallel: parts …»
        return []
    out = []
    if not any(claims.is_not_checked(line) for line in text.splitlines()):
        out.append(f"result.md: no «{en('result.not-checked')}: <what and the risk>» line (nothing — «"
                   f"{en('result.not-checked')}: —»; core/principles.md#not-checked)")
    out += claims.problems(text, "result.md")
    if not (folder / "usage.md").is_file() and not re.search(rx("result.spend-none"), text, re.I):
        out.append(f"result.md: no usage — `session.py spend` writes usage.md; no runtime.usage slot or it failed — "
                   f"«{en('result.spend-none')}» with the reason (skills/jdi/SKILL.md, Phase 7)")
    if (folder / "plan.md").is_file() and not re.search(rx("result.unfinished"), text, re.I):
        sys.path.insert(0, str(DF / "tools" / "plan"))
        import plan  # noqa: PLC0415 — tools/plan/plan.py
        try:
            rows = [(tid, k) for st in plan.stage_rows(plan.parse(read(folder / "plan.md"), full=True)).values() for tid, k, _ in st]
        except (IndexError, KeyError, ValueError) as e:  # a broken table — plan.py check names it
            rows = []
            out.append(f"plan.md: the task table does not parse ({type(e).__name__}) — `plan.py check` names the row")
        left = [tid for tid, k in rows if k in ("plan.status.pending", "plan.status.progress", "plan.status.blocked")]
        if left and any(k == "plan.status.done" for _, k in rows):  # none done — a plan-only task; a status off the list — not judged
            out.append(f"plan.md: row(s) {', '.join(left[:8])}{' …' if len(left) > 8 else ''} not «{en('plan.status.done')}» "
                       f"or «{en('plan.status.deferred')}» — set each row's status (deferred — the reason in the report), or "
                       f"the task is «{en('result.unfinished')}» — say so in result.md (role-chain.md, «cut off»)")
    return out


def known_roles(project: Path) -> list[str]:
    """Core roles (`core/contract.md#chain`) + own roles of framework and project modules (slot `roles`)."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from manifest import chain_spec, manifests, project_modules, role_names  # noqa: E402
    roles, allm = list(chain_spec()[0]), manifests()
    try:
        project_modules(project, allm)  # adds the project's own modules to allm
    except (OSError, ValueError, KeyError, TypeError):
        pass
    for m in allm.values():
        roles += [r for r in dict.fromkeys(r for r, _, _ in role_names(m.get("slots", {}).get("roles", []))) if r and r not in roles]
    return roles


def gated(project: Path, role: str) -> bool:
    """The role's acceptance ends with `selfcheck.py gate --accept` (developer, `program` step performer): that call writes
    the pass attempt, not this one."""
    name = role if role.startswith("jdi-") else f"jdi-{role}"
    try:
        sys.path.insert(0, str(DF / "tools" / "selfcheck"))
        from selfcheck import DEVELOPER, ModuleListError, gated_roles  # noqa: E402
    except Exception:  # noqa: BLE001 — the gate tool not importable: write the row as before
        return False
    try:
        return name in gated_roles(project)
    except ModuleListError:  # the module list not parsed: the developer is gated in any project
        return name == DEVELOPER


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="a role's result: answer and artifacts")
    c.add_argument("role")
    c.add_argument("project")
    c.add_argument("key")
    c.add_argument("--answer", default="-")
    c.add_argument("--id", help="plan.md task id of the attempt")
    c.add_argument("--model", help="the model the role ran on (default — its current model: models.py)")
    c.add_argument("--dry-run", action="store_true", help="check only, no attempt row (an agent on its own answer)")
    f = sub.add_parser("final", help="the task's final report result.md")
    f.add_argument("project")
    f.add_argument("key")
    m = sub.add_parser("mr", help="the MR threads document mr-<number>.md: headings of the template")
    m.add_argument("project")
    m.add_argument("key")
    m.add_argument("number")
    a = ap.parse_args()
    if a.cmd == "mr":
        path = task_dir(Path(a.project).resolve(), a.key) / f"mr-{a.number}.md"
        if not path.is_file():
            print(f"no {path}")
            return 2
        found = [x.replace("mr.md:", f"{path.name}:", 1) for x in template_problems("mr.md", read(path), path.parent)]
        for line in found[:SHOW]:
            print(f"mr: {line}")
        print(f"mr: fix {path.name} and repeat" if found else f"mr: {path.name} accepted by result.py")
        return 1 if found else 0
    if a.cmd == "final":
        folder = task_dir(Path(a.project).resolve(), a.key)
        if not folder.is_dir():
            print(f"no task folder {folder}")
            return 2
        found = final_problems(folder)
        for line in found[:SHOW]:
            print(f"final: {line}")
        print("final report: fix result.md and repeat" if found else "final report: accepted by result.py")
        return 1 if found else 0
    roles = known_roles(Path(a.project).resolve())
    if a.role not in roles:
        print(f"unknown role «{a.role}» — roles: {', '.join(roles)} (role-chain.md, «Accepting a role result»)")
        return 2
    folder = task_dir(Path(a.project).resolve(), a.key)
    if not folder.is_dir():
        print(f"no task folder {folder}")
        return 2
    try:
        answer = sys.stdin.read() if a.answer == "-" else Path(a.answer).read_text(encoding="utf-8", errors="ignore")
    except OSError as e:
        print(f"cannot read the answer: {e.strerror}")
        return 2
    if a.dry_run and not answer.strip():
        print(f"result {a.role} (dry run): no answer given — pass your final answer: --answer FILE or on stdin; nothing recorded")
        return 2
    art = artifact_problems(a.role, folder)
    if not a.dry_run and not answer.strip() and not art and any(not n.startswith("?") for n in ARTIFACTS.get(a.role, [])):
        print(f"result {a.role}: no answer given and the artifact passes — pass the agent's final answer (stdin, "
              "a heredoc, or --answer FILE) and repeat; nothing recorded")
        return 2
    found = art + [x for x in [answer_problem(answer)] if x] if not answer.strip() else \
        [x for x in [answer_problem(answer) or cut_problem(answer), length_problem(answer)] if x] + art
    log = [x for x in found if x.startswith(("rules-log.md:", "brief.md:"))]  # anyone may write the log: not the role's fail
    mine = [x for x in found if x not in log]
    if not a.dry_run and not mine and not log and gated(Path(a.project).resolve(), a.role):
        for line in role_notes(a.role, folder):
            print(f"result {a.role}: {line}")
        print(f"result {a.role}: accepted by result.py — the attempt is recorded by selfcheck.py gate --accept "
              "(one acceptance — one row)")
        return 0
    if not a.dry_run and (mine or not log):
        sys.path.insert(0, str(DF / "tools" / "models"))
        from models import record_attempt  # noqa: E402
        record_attempt(Path(a.project).resolve(), a.key, a.role, not mine, mine[0] if mine else "accepted by result.py",
                       a.id, a.model, "result.py", same=checked_hash(answer, a.role, folder))
    tag = " (dry run, not recorded)" if a.dry_run else ""
    for line in (found[:SHOW] + role_notes(a.role, folder, accepted=not found and not a.dry_run))[:SHOW + 1]:
        print(f"result {a.role}{tag}: {line}")
    if log and not mine:
        print("rules-log.md format — fix the line (whoever wrote it, the orchestrator by default) and repeat; "
              "not the role's fail, no attempt recorded")
        return 1
    if found:
        print("not a result" + ("" if a.dry_run else f": next step — models.py next --task {a.key} --role {a.role}"
              f"{f' --id {a.id}' if a.id else ''} (role-chain.md, «Accepting a role result»)"))
        return 1
    print(f"result {a.role}{tag}: accepted by result.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
