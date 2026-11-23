#!/usr/bin/env python3
"""Review findings into an MR — slot `host.reply` of module gitlab (`approaches/process/review.md`, «Publishing to the MR»).

  python3 {DF}/modules/gitlab/review_post.py <iid> --findings FILE --project <project root> [--post]

FILE — JSON list of findings: `{"id": "R3", "level": "ERROR", "file": "a/b.go", "line": 42, "text": "…", "prefix": "nit"}`
(`level` — SECURITY, ERROR, WARNING, INFO or QUESTION; `file`, `line` (new version) or `old_line` (a deleted line),
`prefix` — optional). `@name` in the text gets a zero-width space after `@` — no notifications. Prefix: level → class
(SECURITY, ERROR — blocking; WARNING, INFO — suggestion; QUESTION — question); given — its class by slot `org.prefixes`
must match the level's; not given — the class name if it is a prefix there, else the first prefix of that class; no slot —
the class name. Body — `<prefix>: <text>`.
A finding on a line of the MR diff (added or context line, new side) — a thread on that line; the rest — one general MR
comment, a line per finding, most blocking first (a deleted line — `old line N`). Own earlier threads (root author —
the current `glab` user): a line finding with an own thread of the same text on the same line, or in the same file when
the thread was posted on an older head; a general finding already a line of an own general comment — «posted», skipped.
Without `--post` — the plan only (nothing written): a line per finding — `R3 → thread a/b.go:42 | general | posted <id>`.
`--post` (literal, on the command line; no abbreviation) — writes via `glab api` (stop `gitlab-review-post`: only on the user's «yes» to the plan) and prints the new
thread and note ids. Output — one line per finding, text cut to 160 characters.
Exit: 0; 1 — a finding is malformed or its prefix does not match the level (nothing written) or a write failed;
2 — glab failed or not authorized (`host.reply` is missing: the report stays a file).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from threads import glab, pages, prefixes  # noqa: E402

CLASS = {"SECURITY": "blocking", "ERROR": "blocking", "WARNING": "suggestion", "INFO": "suggestion", "QUESTION": "question"}
ORDER = ["blocking", "suggestion", "question"]
MENTION = re.compile(r"(?<![\w`])@(?=[\w.-])")
HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
SHOW = 160


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def cut(text: str) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    return t if len(t) <= SHOW else t[:SHOW] + " …"


def diff_lines(diffs: list[dict]) -> dict[str, dict]:
    """new path → {new line: (old path, old line or None)} — added and context lines of each hunk."""
    out: dict[str, dict] = {}
    for d in diffs:
        if d.get("deleted_file"):
            continue
        new, old = d.get("new_path"), d.get("old_path") or d.get("new_path")
        lines = out.setdefault(new, {})
        o = n = 0
        for ln in (d.get("diff") or "").splitlines():
            m = HUNK.match(ln)
            if m:
                o, n = int(m.group(1)), int(m.group(2))
            elif ln.startswith("+") and n:
                lines[n] = (old, None)
                n += 1
            elif ln.startswith("-") and n:
                o += 1
            elif ln.startswith(" ") and n:
                lines[n] = (old, o)
                o, n = o + 1, n + 1
    return out


def pick_prefix(f: dict, classes: dict[str, str]) -> tuple[str | None, str]:
    """(prefix, error)."""
    want = CLASS.get(str(f.get("level", "")).upper())
    if not want:
        return None, f"level «{f.get('level')}» — one of {', '.join(CLASS)}"
    given = str(f.get("prefix") or "").strip().rstrip(":").lower()
    if given:
        if not classes:
            return (given, "") if given == want else (None, f"prefix «{given}» — no slot org.prefixes: use «{want}»")
        got = classes.get(given)
        return (given, "") if got == want else (None, f"prefix «{given}» is {got or 'not in org.prefixes'}, level wants {want}")
    if not classes or classes.get(want) == want:
        return want, ""
    first = next((p for p, c in classes.items() if c == want), None)
    return (first, "") if first else (None, f"org.prefixes has no prefix of class {want}")


def quiet(text: str) -> str:
    """`@user`, `@all` — a zero-width space after `@`: no mention, no notification."""
    return MENTION.sub("@\u200b", text)


def own(discussions: list[dict], me: str) -> tuple[list, set]:
    """Own threads: [(id, path, line, head sha, normalized root body)], {normalized lines of own general notes}."""
    threads, general = [], set()
    for d in discussions:
        notes = [n for n in d.get("notes", []) if not n.get("system")]
        if not notes or (notes[0].get("author") or {}).get("username") != me:
            continue
        root, pos = notes[0], notes[0].get("position") or {}
        if pos:
            threads.append((d.get("id"), pos.get("new_path"), pos.get("new_line"), pos.get("head_sha"), norm(root.get("body"))))
        else:
            general.update(norm(x) for x in (root.get("body") or "").splitlines() if x.strip())
    return threads, general


def posted_thread(threads: list, path: str, line: int, head: str, body: str) -> str | None:
    """Own thread with the same text on the same line; posted on an older head — the same text anywhere in the file
    (the line may have moved). The same text on another line of the same head — another finding, not a repeat."""
    b = norm(body)
    return next((tid for tid, p, ln, h, tb in threads if p == path and tb == b and (ln == line or h != head)), None)


def post(project: Path, path: str, payload: dict) -> dict | None:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
        json.dump(payload, fh)
    try:
        raw = glab(project, "api", "-X", "POST", path, "-H", "Content-Type: application/json", "--input", fh.name)
    finally:
        Path(fh.name).unlink(missing_ok=True)
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    ap.add_argument("iid")
    ap.add_argument("--findings", required=True, help="JSON list of findings")
    ap.add_argument("--project", default=".")
    ap.add_argument("--post", action="store_true", help="write (only on the user's «yes» to the plan)")
    a = ap.parse_args(argv)
    a.post = a.post and "--post" in sys.argv[1:]  # only a literal --post on the command line writes (stop gitlab-review-post)
    project = Path(a.project).resolve()
    iid = re.sub(r"#.*$", "", a.iid).rstrip("/").rsplit("/", 1)[-1]
    try:
        findings = json.loads(Path(a.findings).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"findings file: {e}")
        return 1
    if not isinstance(findings, list):
        print("findings file: a JSON list is expected")
        return 1
    classes, bad = prefixes(project), []
    for i, f in enumerate(findings):
        fid = f.get("id") or f"#{i + 1}" if isinstance(f, dict) else f"#{i + 1}"
        if not isinstance(f, dict) or not str(f.get("text") or "").strip():
            bad.append(f"{fid}: no text")
            continue
        if any(f.get(k) is not None and not (isinstance(f[k], int) and f.get("file")) for k in ("line", "old_line")):
            bad.append(f"{fid}: line and old_line — an integer with a file")
            continue
        f["id"], (f["prefix"], err) = fid, pick_prefix(f, classes)
        if err:
            bad.append(f"{fid}: {err}")
    if bad:
        print("nothing written — fix the findings file:\n" + "\n".join(f"  {b}" for b in bad))
        return 1

    mr_raw = glab(project, "mr", "view", iid, "-F", "json")
    me_raw = glab(project, "api", "user")
    base = f"projects/:fullpath/merge_requests/{iid}"
    disc_raw = glab(project, "api", "--paginate", f"{base}/discussions?per_page=100")
    diff_raw = glab(project, "api", "--paginate", f"{base}/diffs?per_page=100")
    if diff_raw is None:  # GitLab before 15.7 — no /diffs
        ch = glab(project, "api", f"{base}/changes")
        diff_raw = json.dumps(json.loads(ch).get("changes", [])) if ch else None
    if None in (mr_raw, me_raw, disc_raw, diff_raw):
        print("glab failed or not authorized (glab auth status) — host.reply is missing: the report stays a file")
        return 2
    refs = json.loads(mr_raw).get("diff_refs") or {}
    me = json.loads(me_raw).get("username")
    lines = diff_lines(pages(diff_raw))
    threads, general = own(pages(disc_raw), me)

    plan = []  # (finding, kind, detail)
    for f in sorted(findings, key=lambda x: ORDER.index(CLASS[str(x["level"]).upper()])):
        text = quiet(f["text"].strip())
        body = f"{f['prefix']}: {text}"
        f["body"] = body
        where = f"{f.get('file')}:{f.get('line')}"
        hit = lines.get(f.get("file"), {}).get(f.get("line")) if f.get("line") is not None else None
        if hit and refs.get("head_sha"):
            dup = posted_thread(threads, f["file"], f["line"], refs["head_sha"], body)
            plan.append((f, "posted", dup) if dup else (f, "thread", where))
        else:
            loc = (f"`{where}` — " if f.get("line") is not None else f"`{f['file']}` old line {f['old_line']} — "
                   if f.get("old_line") is not None else f"`{f['file']}` — " if f.get("file") else "")
            f["line_text"] = f"{f['prefix']}: {loc}{text}"
            plan.append((f, "posted", "general") if norm(f["line_text"]) in general else (f, "general", ""))
    print(f"MR {iid}: findings {len(findings)} — threads {sum(k == 'thread' for _, k, _ in plan)}, "
          f"general {sum(k == 'general' for _, k, _ in plan)}, posted before {sum(k == 'posted' for _, k, _ in plan)}"
          + ("" if a.post else " (plan, nothing written)"))
    failed = 0
    for f, kind, detail in plan:
        res = ""
        if a.post and kind == "thread":
            new_path = f["file"]
            old_path, old_line = lines[new_path][f["line"]]
            pos = {"position_type": "text", "base_sha": refs.get("base_sha"), "start_sha": refs.get("start_sha"),
                   "head_sha": refs.get("head_sha"), "new_path": new_path, "old_path": old_path, "new_line": f["line"]}
            if old_line:
                pos["old_line"] = old_line
            r = post(project, f"{base}/discussions", {"body": f["body"], "position": pos})
            res = f" → {r['id']}" if r and r.get("id") else " → FAILED"
        print(f"{f['id']} → {kind} {detail}".rstrip() + res + f" | {cut(f.get('line_text') or f['body'])}")
        failed += res == " → FAILED"
    general_items = [f for f, k, _ in plan if k == "general"]
    if a.post and general_items:
        r = post(project, f"{base}/notes", {"body": "\n\n".join(f["line_text"] for f in general_items)})
        ok = r and r.get("id")
        print(f"general comment → {r['id']}" if ok else "general comment → FAILED")
        failed += not ok
    if failed:
        print("some writes failed — rerun after fixing: posted ones are skipped")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
