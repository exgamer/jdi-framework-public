#!/usr/bin/env python3
"""Jira report check (slot `verify.commands` of module jira-reports, next to the data checks; rules — `checklist.md`).

  verify.py <project root> <task key>

Task folder `{TASKS}/<key>/`: report `data-analysis.md`, scripts `analysis/**/*.py`, snapshot
`analysis/data/jira-snapshot.json`. Findings, each with its checklist anchor:
- #snapshot — the snapshot exists; the «Reproduce:» line names its `meta.fetched_at`, the board (`meta.board` name or
  id), `meta.jql` and the sha256 of the snapshot file; a script reads Jira itself (`/rest/`, `urllib`, `requests`,
  `http.client`, `JIRA_…` variables) — `jira-live-in-analysis`;
- #token — a token in a script, the report or the snapshot: `JIRA_TOKEN=<value>` (not `$VAR`, `<…>`), an
  `Authorization: Basic|Bearer <value>` header — `jira-token-leak`;
- #period-margin — `meta.jql` narrowed by `resolved` (`resolved >=`, `resolutiondate >`, `resolved during`) —
  `jira-period-cut`;
- #history — `meta.changelog_incomplete` not empty: section «Limitations» names their count or their keys —
  `jira-incomplete-history`.
Russian line and section names are accepted too (tools/lang/terms.py). No network, no model, scripts are not run.
Exit: 0 — clean; 1 — findings as `file:line: message`; 2 — no report.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from terms import en, forms, is_term  # noqa: E402
import workdir  # noqa: E402 — the task folder

LIVE = re.compile(r"/rest/|\burllib\b|\brequests\b|\bhttp\.client\b|\bJIRA_[A-Z_]+")
TOKEN = re.compile(r"\bJIRA_TOKEN\s*[=:]\s*['\"]?(?![$<{'\"\s])\S+|Authorization['\"]?\s*[:=]\s*['\"]?(?:Basic|Bearer)\s+[\w+/=.-]{8,}", re.I)
CUT = re.compile(r"\b(?:resolved|resolutiondate|resolution\s*date)\s*(?:>=?|during\b)", re.I)
SNAP = "analysis/data/jira-snapshot.json"


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).resolve()
    try:
        task = workdir.task_dir(root, sys.argv[2])
    except ValueError as e:
        print(f"verify.py: {e}")
        return 2
    report = task / "data-analysis.md"
    if not report.is_file():
        print(f"no {report.relative_to(root)} — nothing to check")
        return 2
    rel = lambda p: p.relative_to(root).as_posix()  # noqa: E731
    out, lines = [], report.read_text(encoding="utf-8").split("\n")
    snap = task / SNAP
    meta, raw = {}, b""
    if not snap.is_file():
        out.append(f"{rel(report)}:1: no snapshot {SNAP} — analysis scripts read the snapshot, not Jira "
                   "(checklist.md#snapshot, jira-live-in-analysis)")
    else:
        raw = snap.read_bytes()
        try:
            meta = json.loads(raw.decode("utf-8")).get("meta") or {}
        except ValueError as e:
            out.append(f"{rel(snap)}:1: not JSON: {e}")
    if meta:
        at = next((i for i, ln in enumerate(lines, 1) for f in forms("data.reproduce") if ln.startswith(f)), None)
        if at is None:
            out.append(f"{rel(report)}:1: no line «{en('data.reproduce')}» — it names the snapshot time, board, JQL and "
                       "sha256 (checklist.md#snapshot)")
        else:
            line, board = lines[at - 1], meta.get("board") or {}
            need = [("snapshot time", str(meta.get("fetched_at", ""))), ("JQL", str(meta.get("jql", ""))),
                    ("sha256", hashlib.sha256(raw).hexdigest())]
            missing = [f"{what} «{v}»" for what, v in need if v and v not in line]
            names = [str(board.get(k)) for k in ("name", "id") if board.get(k) not in (None, "")]
            if names and not any(re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", line) for n in names):
                missing.append(f"board «{names[0]}»")
            if missing:
                out.append(f"{rel(report)}:{at}: «{en('data.reproduce')}» does not name the {', '.join(missing)} — "
                           "the line names the snapshot time, board, JQL and sha256 (checklist.md#snapshot)")
        jql = str(meta.get("jql", ""))
        if CUT.search(jql):
            out.append(f"{rel(snap)}:1: JQL «{jql}» narrowed by resolved — a snapshot narrowed by `resolved` loses "
                       "reopened and carried-over issues; take the period with a margin (`updated >= <start>`) "
                       "(checklist.md#period-margin, jira-period-cut)")
        cut = [str(k) for k in meta.get("changelog_incomplete") or []]
        if cut:
            sec, text, head = "", [], None
            for i, ln in enumerate(lines, 1):
                if ln.startswith("## "):
                    sec = ln[3:].strip()
                    head = i if is_term(sec, "data.section.limitations") else head
                elif is_term(sec, "data.section.limitations"):
                    text.append(ln)
            body = "\n".join(text)
            if head is None:
                out.append(f"{rel(report)}:1: {len(cut)} issues in meta.changelog_incomplete and no section "
                           f"«{en('data.section.limitations')}» — counted and named in the limitations "
                           "(checklist.md#history, jira-incomplete-history)")
            elif not (any(k in body for k in cut) or re.search(r"(?<![\w.])" + str(len(cut)) + r"(?![\w.])", body)):
                out.append(f"{rel(report)}:{head}: «{en('data.section.limitations')}» names neither the count "
                           f"({len(cut)}) nor the keys ({', '.join(cut[:5])}) of meta.changelog_incomplete "
                           "(checklist.md#history, jira-incomplete-history)")
    scripts = sorted(p for p in (task / "analysis").rglob("*.py")) if (task / "analysis").is_dir() else []
    for p in scripts:
        for i, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
            code = ln.split("#", 1)[0]
            m = LIVE.search(code)
            if m:
                out.append(f"{rel(p)}:{i}: «{m.group(0)}» — analysis scripts read {SNAP}, not Jira "
                           "(checklist.md#snapshot, jira-live-in-analysis)")
    for p in [report] + scripts + ([snap] if snap.is_file() else []):
        for i, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
            if TOKEN.search(ln):
                out.append(f"{rel(p)}:{i}: a token in the text — only in the environment or an `--env-file` outside "
                           "the task folder (checklist.md#token, jira-token-leak)")
    for x in out:
        print(x)
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
