#!/usr/bin/env python3
"""Findings — one schema and one place to read and write them (`approaches/process/review.md`, «Findings file»): review,
scanners (`tools/guard/leaks.py --history`, `tools/deps/audit.py`), audits and health read and write findings only here.

A finding — a JSON object, one per line (`.jsonl`):
  id          stable across runs: a hash of the tag, the file, the code line's text (not its number — lines move) and
              `key` (a package and advisory, `file:line:rule` of a history secret)
  tag, level  a catalog tag and its level ([SECURITY], [ERROR], [WARNING], [INFO])
  file, line  where (line — for people; not part of the id)
  key         what exactly, part of the id (a package and advisory, `file:line:rule` of a history secret)
  commit      the checked state (`core/principles.md#checked-state`)
  source      who found it: `review`, `scanner:<tool>`, `audit`
  confirmation  for [SECURITY] — as `security-audit.md#confirm-by-test`
  what        one line for people, no secret value (`core/principles.md#results-masked`)
  fix         optional: how to fix it, one line for people (an audit's recommendation; not part of the id)
  invariant   optional: the id of the business invariant a system audit finding breaks (`system.yaml` `invariants`)
  aliases     optional: ids of rows merged into this one (`audit.py merge` — a map's and an agent's finding of one problem);
              an exception or the last run naming one of them applies to this row
  status      `open`; set by `apply` — `suppressed` (with `suppression`) or `open` with `expired`
  owner       optional, set by `apply` from an exception's `owner`: who fixes it when not the component's team —
              `devops`, `platform` (the cause is in a shared package or the organization's kit, outside the repository),
              `product` (the fix is a choice of behaviour, not a defect); the reason — `owner_note`

  findings.py apply <project> <file.jsonl>      — the project's exceptions applied, the findings printed back as JSONL
  findings.py delta <before.jsonl> <after.jsonl> — new / fixed / still open, by id or an alias
  findings.py suppress <project> --id ID (--status false-positive|accepted-risk|wont-fix --until YYYY-MM-DD |
                       --owner devops|platform|product) --reason TEXT --by WHO
                                                — writes one exception into `.jdi/suppressions.json` (committed: the team
                                                  sees who accepted what and until when)

Exceptions — `.jdi/suppressions.json`: `{"suppressions": [{"id", "status", "reason", "by", "until", "owner"}]}`; past
`until` — the finding is open again with `expired`; a record with `owner` and no `status` — the finding stays open with
that owner, no date. Exit: 0; 1 — bad input; 2 — bad arguments.
Library: `make`, `finding_id`, `read`, `write`, `apply`, `delta`, `suppressions`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

LEVELS = ("[SECURITY]", "[ERROR]", "[WARNING]", "[INFO]")
STATUSES = ("false-positive", "accepted-risk", "wont-fix")
OWNERS = ("devops", "platform", "product")
SUPPRESSIONS = Path(".jdi") / "suppressions.json"


def code_line(project: Path | None, file: str, line: int) -> str:
    """The text of the code line (whitespace collapsed) — the id survives the line moving; no file — empty."""
    if not project or not file or not line:
        return ""
    try:
        lines = (project / file).read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError:
        return ""
    return re.sub(r"\s+", " ", lines[line - 1]).strip() if 0 < line <= len(lines) else ""


def finding_id(tag: str, file: str = "", text: str = "", key: str = "") -> str:
    """Stable id: tag + file + the code line's text + key (a package and advisory, a commit) — two findings in one
    file differ by their line text or key."""
    return hashlib.sha256("\0".join([tag, file, text, key]).encode()).hexdigest()[:12]


def make(tag: str, level: str, source: str, what: str, file: str = "", line: int = 0, key: str = "",
         commit: str = "", project: Path | None = None, confirmation: str = "", fix: str = "") -> dict:
    """A finding in the schema; `project` — to take the code line for the id."""
    if level not in LEVELS:
        raise ValueError(f"level {level} — one of {', '.join(LEVELS)}")
    out = {"id": finding_id(tag, file, code_line(project, file, line), key), "tag": tag, "level": level,
           "file": file, "line": line, "key": key, "commit": commit, "source": source, "what": what, "status": "open"}
    if confirmation:
        out["confirmation"] = confirmation
    if fix:
        out["fix"] = fix
    return out


def read(path: Path) -> list[dict]:
    """Findings of a JSONL file; a missing file — []; a bad line — ValueError (a partial read would turn into «fixed»)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for i, x in enumerate(text.splitlines(), 1):
        if x.strip():
            try:
                f = json.loads(x)
            except ValueError as e:
                raise ValueError(f"{path}:{i}: not JSON ({e.msg})") from None
            if not isinstance(f, dict) or not f.get("id"):
                raise ValueError(f"{path}:{i}: not a finding (no id)")
            out.append(f)
    return out


def write(findings: list[dict], out=sys.stdout) -> None:
    for f in findings:
        out.write(json.dumps(f, ensure_ascii=False) + "\n")


def suppressions(project: Path) -> list[dict]:
    try:
        return json.loads((project / SUPPRESSIONS).read_text(encoding="utf-8")).get("suppressions", [])
    except (OSError, ValueError, AttributeError):
        return []


def apply(findings: list[dict], project: Path, today: dt.date | None = None) -> list[dict]:
    """Exceptions applied: an active one — `suppressed` with it; past `until` — `open` with `expired`; no valid date or
    an unknown status — `open` with `invalid_suppression`."""
    today = today or dt.date.today()
    by_id = {s.get("id"): s for s in suppressions(project)}
    out = []
    for f in findings:
        f = dict(f)
        s = by_id.get(f.get("id")) or next((by_id[a] for a in f.get("aliases", []) if a in by_id), None)
        if s and s.get("owner") in OWNERS:
            f["owner"], f["owner_note"] = s["owner"], {k: s[k] for k in ("reason", "by") if s.get(k)}
        if s and (s.get("status") or not s.get("owner")):
            try:
                until = dt.date.fromisoformat(str(s.get("until", "")))
            except ValueError:
                until = None
            if until is None or s.get("status") not in STATUSES:  # a broken record never hides a finding
                f["status"], f["invalid_suppression"] = "open", s
            elif until < today:
                f["status"], f["expired"] = "open", s
            else:
                f["status"], f["suppression"] = "suppressed", s
        out.append(f)
    return out


def delta(before: list[dict], after: list[dict]) -> dict[str, list[dict]]:
    """By id or an alias (`aliases` — ids of rows merged into it): new (only after), fixed (only before), open (both)."""
    ids = lambda f: {f["id"], *f.get("aliases", [])}  # noqa: E731
    b_ids = set().union(*map(ids, before)) if before else set()
    a_ids = set().union(*map(ids, after)) if after else set()
    return {"new": [f for f in after if not ids(f) & b_ids], "fixed": [f for f in before if not ids(f) & a_ids],
            "open": [f for f in after if ids(f) & b_ids]}


def suppress(project: Path, fid: str, status: str, reason: str, by: str, until: str, owner: str = "") -> None:
    """One exception: a status with a date, or an owner (the finding stays open), or both; replaces the id's record."""
    if not status and not owner:
        raise ValueError("--status or --owner needed")
    if status and status not in STATUSES:
        raise ValueError(f"status {status} — one of {', '.join(STATUSES)}")
    if owner and owner not in OWNERS:
        raise ValueError(f"owner {owner} — one of {', '.join(OWNERS)}")
    if status:
        dt.date.fromisoformat(until)
    path = project / SUPPRESSIONS
    items = [s for s in suppressions(project) if s.get("id") != fid]
    items.append({"id": fid, **({"status": status, "until": until} if status else {}), **({"owner": owner} if owner else {}),
                  "reason": reason, "by": by})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"suppressions": items}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("apply")
    a.add_argument("project")
    a.add_argument("file")
    d = sub.add_parser("delta")
    d.add_argument("before")
    d.add_argument("after")
    s = sub.add_parser("suppress")
    s.add_argument("project")
    s.add_argument("--id", required=True)
    s.add_argument("--status", default="")
    s.add_argument("--owner", default="")
    s.add_argument("--reason", required=True)
    s.add_argument("--by", required=True)
    s.add_argument("--until", default="")
    o = ap.parse_args()
    try:
        return run(o)
    except ValueError as e:
        print(f"findings: {e}", file=sys.stderr)
        return 1


def run(o) -> int:
    if o.cmd == "apply":
        write(apply(read(Path(o.file)), Path(o.project)))
    elif o.cmd == "delta":
        res = delta(read(Path(o.before)), read(Path(o.after)))
        for k in ("new", "fixed", "open"):
            print(f"{k}: {len(res[k])}" + "".join(f"\n  {f['id']} {f['tag']} {f.get('file') or f.get('key')}" for f in res[k][:20]))
    else:
        suppress(Path(o.project), o.id, o.status, o.reason, o.by, o.until, o.owner)
        print(f"{o.id}: " + ", ".join(x for x in (f"{o.status} until {o.until}" if o.status else "",
                                                  f"owner {o.owner}" if o.owner else "") if x))
    return 0


if __name__ == "__main__":
    sys.exit(main())
