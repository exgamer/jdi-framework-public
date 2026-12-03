#!/usr/bin/env python3
"""A result file → Jira issues (slot `tracker.publish`, `publish.md` of module jira).

  publish.py create <task.md | tech-task.md | decomposition.md | docs/backlog.md --rows B1,B2> --project ABC [--type Task]
                  [--epic-type Epic] [--parent KEY] [--epic-field customfield_N] [--field NAME=VALUE]… [--epic-set NAME=VALUE]…
                  [--link-type Blocks] [--story KEY [--story-link Implements]] [--ai-label NAME] [--apply] [--env-file <path>]
  publish.py update <task.md | tech-task.md | decomposition.md | docs/backlog.md [--rows …]> [--apply] [--env-file <path>]
  publish.py link <KEY> <KEY> [--type Blocks] [--apply] [--env-file <path>]
  publish.py result <KEY> <file> [--to STATUS] [--apply] [--env-file <path>]

Without `--apply` — the plan only: what would be created, updated or linked; nothing is written — neither the tracker
(searches are GET) nor the backlog.
`--apply` — the writes, one by one, each result printed; a failed one does not stop the rest (exit 1).
`task.md`, `tech-task.md` — one issue: summary from «# Task: <title>» / «# Tech task: <title>», the rest of the file —
the description. `decomposition.md` — an epic from «# Decomposition: <epic>» (its header sections and the table — the
description; not with `--parent`: the rows go under that issue) and an issue per table row (task, result, criterion,
size, kind), the row's «depends on» — a link from the dependency of type `--link-type` (default «Blocks»).
`--story KEY` — each created issue but the epic gets a link of type `--story-link` (default «Implements», the name as on
the site) to that story; `--ai-label NAME` — one more label on each created issue (a model-created mark). Issues are
created in the initial status, without a sprint and an assignee: people set those.
`docs/backlog.md --rows B1,B2` — those backlog rows (`tools/backlog/backlog.py`): a row with children (`Part of`) — the
epic, «Depends on» — links. A result file of `{TASKS}/<key>/` is published as its project backlog rows: with
`--apply` it is first imported (slot `backlog.source` — a module of the project reads its form, `product` for these
two; a renamed item — the same row, the new title), the plan shows the rows the import would give (`new T1` — not in
the backlog yet). The issue key of each row — in its «Tracker» column, the one place (no `tracker.json`). No duplicates: a row with a key is not created again; every issue gets the labels `jdi-<task key>`
and `jdi-<task key>-<id>` (id — `task`, `epic`, `T1`…; a backlog row — `jdi-<project folder>-backlog-B<n>`); before a
create — a search by the second label; found — its key is written to the row, not created. `update` sends the current
summary and description to the rows that have a key (not to the `--parent` issue).
A required field of the site — `--field NAME=VALUE` (every issue; a JSON object or list is parsed, else a string), `--epic-set` (the epic only).
A failed duplicate search or create does not stop the rest; the backlog keeps the keys of what was created. The epic
not created — its rows are skipped, not created without a parent.
The parent: `fields.parent` (Cloud, Data Center 10+ for subtasks); a Data Center epic — `--epic-field` (the «Epic Link»
custom field id). `link A B --type Blocks` — «A blocks B».
`result KEY file` — the task's result back to its issue: a comment from the file (markdown → wiki markup; the same text
already among its comments — not sent again) and, with `--to STATUS`, the transition to that status (by the target
status name, as on the site; the issue already in it — none; none from the current status — the available ones named, exit 1).
Access — as `fetch.py` (`JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_TOKEN` or `--env-file`); the token is never printed.
Exit: 0 — done or planned; 1 — a Jira, access or write error; 2 — usage or a file not of a known form.
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from fetch import Jira, JiraError, env_access  # noqa: E402
import workdir  # noqa: E402 — the task folder

ROW = re.compile(r"^\|\s*(T\d+)\s*\|(.+)\|\s*$")


def wiki(md: str) -> str:
    """Markdown of a result form → Jira wiki markup (REST v2 description)."""
    out, code = [], False
    for ln in md.splitlines():
        if ln.startswith("```"):
            out.append("{code}" if not code else "{code}")
            code = not code
            continue
        if code:
            out.append(ln)
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", ln)
        if m:
            ln = f"h{len(m.group(1))}. {m.group(2)}"
        ln = re.sub(r"^(\s*)[-*]\s+", lambda x: "*" * (len(x.group(1)) // 2 + 1) + " ", ln)
        ln = re.sub(r"^(\s*)\d+\.\s+", lambda x: "#" * (len(x.group(1)) // 2 + 1) + " ", ln)
        ln = re.sub(r"\*\*(.+?)\*\*", r"*\1*", ln)
        ln = re.sub(r"`([^`]+)`", r"{{\1}}", ln)
        out.append(ln)
    return "\n".join(out).strip()


def items_of(path: Path):
    """(form, [{id, summary, description, depends}]) of a result file; form None — not task.md or decomposition.md."""
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^# (Task|Tech task):\s*(.+)$", text, re.M)
    if m:
        body = text[m.end():].strip()
        rid = "task" if m.group(1) == "Task" else "tech"
        return "task", [{"id": rid, "summary": m.group(2).strip(), "description": wiki(body), "depends": []}]
    m = re.search(r"^# Decomposition:\s*(.+)$", text, re.M)
    if not m:
        return None, []
    rows = []
    for ln in text.splitlines():
        r = ROW.match(ln)
        if not r:
            continue
        cells = [c.strip() for c in r.group(2).split("|")]
        if len(cells) < 6:
            continue
        task, result, criterion, size, kind, deps = cells[:6]
        rows.append({"id": r.group(1), "summary": task,
                     "description": wiki(f"*Result:* {result}\n*Criterion:* {criterion}\n*Size:* {size}\n*Kind:* {kind}"),
                     "depends": re.findall(r"T\d+", deps)})
    table = "\n".join(ln for ln in text.splitlines() if ln.startswith("|") and not re.fullmatch(r"[|\s:-]+", ln))
    head = re.split(r"^\|", text[m.end():], maxsplit=1, flags=re.M)[0]  # the epic header: Goal, Scope… before the table
    head = "\n".join(ln for ln in head.splitlines() if not re.match(r"(?i)max size:|## tasks\s*$", ln)).strip()
    epic = {"id": "epic", "summary": m.group(1).strip(), "description": wiki(f"{head}\n\n{table}".strip()), "depends": []}
    return "decomposition", [epic] + rows


def label(key: str, item: str = "") -> str:
    return re.sub(r"[^\w.-]", "-", f"jdi-{key}" + (f"-{item}" if item else ""))


class Writer(Jira):
    def send(self, method, path, body):
        req = urllib.request.Request(self.base + path, method=method, data=json.dumps(body).encode(),
                                     headers={"Authorization": self.auth, "Accept": "application/json",
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as e:
            try:
                err = json.loads(e.read().decode("utf-8"))
                why = "; ".join(list(err.get("errorMessages") or []) + [f"{k}: {v}" for k, v in (err.get("errors") or {}).items()])
            except (ValueError, AttributeError):
                why = ""
            raise JiraError(f"HTTP {e.code} on {method} {path}" + (f" — {why}" if why else "")) from None
        except urllib.error.URLError as e:
            raise JiraError(f"{method} {path}: {e.reason}") from None

    def find(self, lab):
        q = {"jql": f'labels = "{lab}"', "fields": "summary", "maxResults": 2}
        # Cloud — /search/jql (the old /search is removed there); Data Center — /search
        body = self.get("/rest/api/2/search/jql", q, missing_ok=True) or self.get("/rest/api/2/search", q)
        found = body.get("issues") or []
        return found[0]["key"] if found else None


def link_body(blocker, blocked, typ="Blocks"):
    # Jira REST: the inwardIssue gets the outward description («blocks») — check one link on the site after a first run
    return {"type": {"name": typ}, "inwardIssue": {"key": blocker}, "outwardIssue": {"key": blocked}}


SERVICE = {"project", "issuetype", "summary", "description", "parent"}  # set by the script from the file and flags


def extra_fields(pairs):
    """`--field NAME=VALUE` → {NAME: VALUE}; a value starting with { or [ is parsed as JSON, anything else stays a string."""
    out = {}
    for pair in pairs:
        name, sep, value = pair.partition("=")
        if not sep or not name:
            raise SystemExit(f"--field NAME=VALUE, got «{pair}»")
        if name in SERVICE:
            raise SystemExit(f"--field {name}: set by the script from the file and flags")
        if value.lstrip()[:1] in ("{", "["):
            try:
                value = json.loads(value)
            except ValueError:
                raise SystemExit(f"--field {name}: not valid JSON «{value}»") from None
        out[name] = value
    return out


def extra_labels(v):
    """`--field labels=…`: a list as is, a string — one label (not split into letters)."""
    return list(v) if isinstance(v, list) else ([v] if v else [])


def backlog_mod():
    """The project backlog module (`tools/backlog/backlog.py`) — the one place issue keys are kept."""
    for d in Path(__file__).resolve().parents:
        f = d / "tools" / "backlog" / "backlog.py"
        if f.is_file():
            sys.path.insert(0, str(f.parent))
            import backlog  # noqa: PLC0415
            return backlog
    raise SystemExit("tools/backlog/backlog.py not found next to the framework")


def selected(a, bl):
    """(project, rows to publish, descriptions by row id) — a result file is imported into the backlog first
    (slot `backlog.source`), `docs/backlog.md` — the rows of `--rows`."""
    path = Path(a.file).resolve()
    if path.name == "backlog.md" and path.parent.name == "docs":
        project = path.parents[1]
        want = re.findall(r"B\d+", getattr(a, "rows", "") or "")
        rows = {r["id"]: r for r in bl.load(project)}
        if not want:
            want = [i for i, r in rows.items() if r["tracker"]] if a.cmd == "update" else []
        if not want or any(w not in rows for w in want):
            raise LookupError(f"--rows: ids of {path} ({', '.join(w for w in want if w not in rows) or 'none given'})")
        picked = [rows[w] for w in want]
    else:
        form, _ = items_of(path)
        if not form:
            return None
        project = path.parents[3] if len(path.parents) > 3 and path.parents[1].name == "tasks" else None
        if project is None:
            raise LookupError(f"{path}: a result file of {workdir.TASKS_REL}/<key>/")
        if a.apply:
            mapped = bl.import_file(project, path)
            if mapped is None:
                raise LookupError(f"{path}: no reader of slot backlog.source for this form (module product not connected?)")
            rows = {r["id"]: r for r in bl.load(project)}
            picked = [rows[rid] for _, rid, _ in mapped]
        else:
            picked = planned(project, path, bl)
    desc = {}
    for r in picked:
        key, _, item = r["source"].partition("/")
        try:
            folder = workdir.task_dir(project, key) if item else None
        except ValueError:  # a source key that is not a task key — no task folder to read
            folder = None
        for name in ("task.md", "tech-task.md", "decomposition.md"):
            f = folder / name if folder else None
            if f and f.is_file():
                desc.update({r["id"]: it["description"] for it in items_of(f)[1] if it["id"] == item})
        desc.setdefault(r["id"], wiki(f"*Type:* {r['type']}" + (f"\n*Level:* {r['level']}" if r["level"] else "")
                                      + (f"\n*Source:* {r['source']}" if r["source"] else "")))
    return project, picked, desc


def planned(project, path, bl):
    """The rows an import of the file would give, without writing the backlog: a known source — its row with the file's
    title, a new item — `new <file id>`."""
    items = bl.parse_source(project, path)
    if items is None:
        raise LookupError(f"{path}: no reader of slot backlog.source for this form (module product not connected?)")
    key = path.parent.name
    known = {r["source"]: r for r in bl.load(project) if r["source"]}
    ids = {it["id"]: known[f"{key}/{it['id']}"]["id"] if f"{key}/{it['id']}" in known else f"new {it['id']}" for it in items}
    out = []
    for it in items:
        src = f"{key}/{it['id']}"
        r = dict(known.get(src) or {"id": ids[it["id"]], "type": it.get("type", "task"), "source": src, "tracker": "",
                                    "status": "open", "date": ""})
        r.update(title=" ".join(it["title"].split()), level=bl.level_of(it.get("level", "")),
                 part_of=ids.get(it.get("part_of") or "", ""), depends=[ids[d] for d in it.get("depends", []) if d in ids])
        out.append(r)
    return out


def row_label(project, r) -> str:
    """Duplicate guard: a row of a result file keeps the label of its task and item, a backlog row — of the project."""
    key, _, item = r["source"].partition("/")
    return label(key, item) if item else label(f"{project.name}-backlog", r["id"])


def cmd_create(a, jira):
    bl = backlog_mod()
    try:
        got = selected(a, bl)
    except LookupError as e:
        print(e.args[0], file=sys.stderr)
        return 2
    if got is None:
        print(f"{a.file}: not a task.md («# Task:»), tech-task.md («# Tech task:») or decomposition.md («# Decomposition:») "
              "form or docs/backlog.md; "
              "other forms — not yet", file=sys.stderr)
        return 2
    project, rows, desc = got
    ids = {r["id"] for r in rows}
    parents = {r["part_of"] for r in rows if r["part_of"] in ids}
    if a.parent:
        done = [r for r in rows if r["id"] in parents and r["tracker"]]
        if done:
            print(f"--parent {a.parent}: the backlog already has the epic {done[0]['id']} → {done[0]['tracker']} — the rows go "
                  "under it; drop --parent", file=sys.stderr)
            return 2
        rows = [r for r in rows if r["id"] not in parents]  # the rows go under an existing issue: the epic row stays unpublished
        ids = {r["id"] for r in rows}
    keys = {r["id"]: r["tracker"] for r in bl.load(project) if r["tracker"]}
    extra = extra_fields(a.field)
    epic_extra = {**extra, **extra_fields(a.epic_set)}
    failed = 0
    made = set()  # created in this run: links only for them, a repeat does not send old links again
    for r in rows:
        rid = r["id"]
        if rid in keys:
            print(f"exists {rid} → {keys[rid]} (backlog)")
            continue
        lab = row_label(project, r)
        try:
            found = jira.find(lab)
        except JiraError as e:
            failed += 1
            print(f"failed {rid}: the duplicate search — {e}", file=sys.stderr)
            continue
        if found:
            keys[rid] = found
            if a.apply:
                bl.update(project, rid, tracker=found)
            print(f"exists {rid} → {found} (label {lab})")
            continue
        epic = rid in parents
        typ = a.epic_type if epic else a.type
        under = r["part_of"] if r["part_of"] in ids else ""
        parent = keys.get(under) if under else (a.parent or keys.get(r["part_of"]) if not epic else None)
        if under and not parent and a.apply:
            failed += 1
            print(f"skipped {rid}: the epic was not created", file=sys.stderr)
            continue
        more = epic_extra if epic else extra
        key, _, item = r["source"].partition("/")
        tag = label(key) if item else label(f"{project.name}-backlog")
        fields = {"project": {"key": a.project}, "issuetype": {"name": typ}, "summary": r["title"],
                  "description": desc[rid], **more,
                  "labels": [tag, lab] + extra_labels(more.get("labels")) + ([a.ai_label] if a.ai_label else [])}  # duplicate guard kept
        if parent:
            if a.epic_field:
                fields[a.epic_field] = parent
            else:
                fields["parent"] = {"key": parent}
        where = f" under {parent}" if parent else (f" under {under}" if under else "")
        if not a.apply:
            print(f"create {rid} {typ} «{r['title']}»{where}" + (f" +label {a.ai_label}" if a.ai_label else ""))
            continue
        try:
            keys[rid] = jira.send("POST", "/rest/api/2/issue", {"fields": fields})["key"]
            bl.update(project, rid, tracker=keys[rid])
            made.add(rid)
            print(f"created {rid} → {keys[rid]}{where}")
        except JiraError as e:
            failed += 1
            print(f"failed {rid}: {e}", file=sys.stderr)
    verb = a.link_type.lower()
    for r in rows:
        for dep in r["depends"]:
            if dep not in ids:
                continue
            src, dst = keys.get(dep), keys.get(r["id"])
            if not a.apply:
                print(f"link {dep} {verb} {r['id']}")
                continue
            if not (src and dst):
                print(f"skipped link {dep} {verb} {r['id']}: an issue was not created", file=sys.stderr)
                continue
            if not made & {dep, r["id"]}:
                continue  # both existed before this run: the link was sent then
            try:
                jira.send("POST", "/rest/api/2/issueLink", link_body(src, dst, a.link_type))
                print(f"linked {src} {verb} {dst}")
            except JiraError as e:
                failed += 1
                print(f"failed link {dep} → {r['id']}: {e}", file=sys.stderr)
    for r in rows if a.story else []:
        rid, sverb = r["id"], a.story_link.lower()
        if rid in parents or (a.apply and rid not in made) or (not a.apply and rid in keys):
            continue  # the epic, or an issue that existed before this run: its story link was sent then
        if not a.apply:
            print(f"link {rid} {sverb} {a.story}")
            continue
        try:
            jira.send("POST", "/rest/api/2/issueLink", link_body(keys[rid], a.story, a.story_link))
            print(f"linked {keys[rid]} {sverb} {a.story}")
        except JiraError as e:
            failed += 1
            print(f"failed link {rid} {sverb} {a.story}: {e}", file=sys.stderr)
    if a.apply:
        print(f"{bl.path_of(project)}: {len([r for r in rows if keys.get(r['id'])])} row(s) with an issue key")
    else:
        print("plan only — nothing written to the tracker; to write: the same command with --apply after the user's «yes»")
    return 1 if failed else 0


def cmd_update(a, jira):
    bl = backlog_mod()
    try:
        got = selected(a, bl)
    except LookupError as e:
        print(e.args[0], file=sys.stderr)
        return 2
    if got is None:
        print(f"{a.file}: not a known form", file=sys.stderr)
        return 2
    project, rows, desc = got
    failed = 0
    for r in rows:
        k = r["tracker"]
        if not k:
            print(f"not created {r['id']} «{r['title']}» — run create")
            continue
        if not a.apply:
            print(f"update {r['id']} → {k} «{r['title']}»")
            continue
        try:
            jira.send("PUT", f"/rest/api/2/issue/{k}", {"fields": {"summary": r["title"], "description": desc[r["id"]]}})
            print(f"updated {r['id']} → {k}")
        except JiraError as e:
            failed += 1
            print(f"failed {r['id']} → {k}: {e}", file=sys.stderr)
    if not a.apply:
        print("plan only — nothing written; to write: the same command with --apply after the user's «yes»")
    return 1 if failed else 0


def cmd_link(a, jira):
    if not a.apply:
        print(f"link {a.a} {a.type} {a.b}\nplan only — nothing written; to write: the same command with --apply after the user's «yes»")
        return 0
    jira.send("POST", "/rest/api/2/issueLink", link_body(a.a, a.b, a.type))
    print(f"linked {a.a} {a.type} {a.b}")
    return 0


def cmd_result(a, jira):
    text = Path(a.file).read_text(encoding="utf-8").strip()
    if not text:
        print(f"{a.file}: empty", file=sys.stderr)
        return 2
    body = wiki(text)
    old = jira.get(f"/rest/api/2/issue/{a.key}/comment", {"maxResults": 100, "orderBy": "-created"}).get("comments") or []
    dup = any((c.get("body") or "").strip() == body.strip() for c in old)
    tr, already = None, False
    if a.to:
        now = ((jira.get(f"/rest/api/2/issue/{a.key}", {"fields": "status"}).get("fields") or {}).get("status") or {}).get("name", "")
        already = now.casefold() == a.to.casefold()
    if a.to and not already:
        avail = jira.get(f"/rest/api/2/issue/{a.key}/transitions").get("transitions") or []
        tr = next((t for t in avail if (t.get("to") or {}).get("name", "").casefold() == a.to.casefold()
                   or t.get("name", "").casefold() == a.to.casefold()), None)
        if tr is None:
            names = ", ".join(sorted({(t.get("to") or {}).get("name") or t.get("name", "?") for t in avail})) or "none"
            print(f"{a.key}: no transition to «{a.to}» from its current status — available: {names}", file=sys.stderr)
            return 1
    lines = body.splitlines()
    print(f"comment {a.key}: " + ("exists — the same text, not sent" if dup else f"{len(lines)} line(s): {lines[0][:100]}"))
    if tr:
        print(f"transition {a.key} → {(tr.get('to') or {}).get('name') or tr.get('name')} (id {tr['id']})")
    elif already:
        print(f"status {a.key}: already «{a.to}» — no transition")
    if not a.apply:
        print("plan only — nothing written; to write: the same command with --apply after the user's «yes»")
        return 0
    if not dup:
        jira.send("POST", f"/rest/api/2/issue/{a.key}/comment", {"body": body})
        print(f"commented {a.key}")
    if tr:
        jira.send("POST", f"/rest/api/2/issue/{a.key}/transitions", {"transition": {"id": tr["id"]}})
        print(f"moved {a.key} → {(tr.get('to') or {}).get('name') or tr.get('name')}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False, description="A result file → Jira issues (plan without --apply).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create", allow_abbrev=False)
    c.add_argument("file")
    c.add_argument("--project", required=True)
    c.add_argument("--type", default="Task")
    c.add_argument("--epic-type", default="Epic")
    c.add_argument("--parent")
    c.add_argument("--epic-field")
    c.add_argument("--field", action="append", default=[], help="NAME=VALUE for every issue (a required field)")
    c.add_argument("--epic-set", action="append", default=[], help="NAME=VALUE for the epic only (Epic Name)")
    c.add_argument("--link-type", default="Blocks", help="link type of «depends on», the name as on the site")
    c.add_argument("--story", help="story key: each created issue but the epic is linked to it")
    c.add_argument("--story-link", default="Implements", help="link type to the story, the name as on the site")
    c.add_argument("--ai-label", help="a label added to each created issue (model-created)")
    u = sub.add_parser("update", allow_abbrev=False)
    u.add_argument("file")
    for p in (c, u):
        p.add_argument("--rows", help="B1,B2 — rows of docs/backlog.md (the file is the backlog)")
    ln = sub.add_parser("link", allow_abbrev=False)
    ln.add_argument("a")
    ln.add_argument("b")
    ln.add_argument("--type", default="Blocks")
    rs = sub.add_parser("result", allow_abbrev=False)
    rs.add_argument("key")
    rs.add_argument("file")
    rs.add_argument("--to", help="the target status name of the transition, as on the site")
    for p in (c, u, ln, rs):
        p.add_argument("--apply", action="store_true")
        p.add_argument("--env-file")
    a = ap.parse_args(argv)
    try:
        base, auth = env_access(a.env_file)
        jira = Writer(base, auth)
        return {"create": cmd_create, "update": cmd_update, "link": cmd_link, "result": cmd_result}[a.cmd](a, jira)
    except JiraError as e:
        print(f"jira: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
