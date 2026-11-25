#!/usr/bin/env python3
"""A result file → Jira issues (slot `tracker.publish`, `publish.md` of module jira).

  publish.py create <task.md | decomposition.md> --project ABC [--type Task] [--epic-type Epic] [--parent KEY]
                  [--epic-field customfield_N] [--field NAME=VALUE]… [--epic-set NAME=VALUE]… [--apply]
                  [--env-file <path>]
  publish.py update <task.md | decomposition.md> [--apply] [--env-file <path>]
  publish.py link <KEY> <KEY> [--type Blocks] [--apply] [--env-file <path>]

Without `--apply` — the plan only: what would be created, updated or linked; nothing is written (searches are GET).
`--apply` — the writes, one by one, each result printed; a failed one does not stop the rest (exit 1).
`task.md` — one issue: summary from «# Task: <title>», the rest of the file — the description. `decomposition.md` —
an epic from «# Decomposition: <epic>» (not with `--parent`: the rows go under that issue) and an issue per table row
(task, result, criterion, size, kind), the row's «depends on» — a «Blocks» link from the dependency.
No duplicates: every issue gets the labels `jdi-<task key>` and `jdi-<task key>-<id>` (id — `task`, `epic`, `T1`…);
before a create — a search by the second label; found — taken, not created. Keys are written to `tracker.json` next to
the file; `update` sends the current summary and description to the issues listed there (not to the `--parent` issue).
A required field of the site — `--field NAME=VALUE` (every issue; a JSON object or list is parsed, else a string), `--epic-set` (the epic only).
A failed duplicate search or create does not stop the rest; `tracker.json` keeps what was created. The epic not
created — its rows are skipped, not created without a parent.
The parent: `fields.parent` (Cloud, Data Center 10+ for subtasks); a Data Center epic — `--epic-field` (the «Epic Link»
custom field id). `link A B --type Blocks` — «A blocks B».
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
from fetch import Jira, JiraError, env_access  # noqa: E402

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
    m = re.search(r"^# Task:\s*(.+)$", text, re.M)
    if m:
        body = text[m.end():].strip()
        return "task", [{"id": "task", "summary": m.group(1).strip(), "description": wiki(body), "depends": []}]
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
    epic = {"id": "epic", "summary": m.group(1).strip(), "description": wiki(table), "depends": []}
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


def cmd_create(a, jira):
    path = Path(a.file)
    form, items = items_of(path)
    if not form:
        print(f"{path}: not a task.md («# Task:») or decomposition.md («# Decomposition:») form; other forms — not yet",
              file=sys.stderr)
        return 2
    key = path.resolve().parent.name
    state_file = path.parent / "tracker.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.is_file() else {}
    if a.parent and form == "decomposition":
        if state.get("epic"):
            print(f"--parent {a.parent}: tracker.json already has the epic {state['epic']} — the rows go under it; "
                  "drop --parent", file=sys.stderr)
            return 2
        items = [i for i in items if i["id"] != "epic"]
        state["parent"] = a.parent  # an existing issue: `update` does not touch it
    extra = extra_fields(a.field)
    epic_extra = {**extra, **extra_fields(a.epic_set)}
    failed = 0
    made = set()  # created in this run: links only for them, a repeat does not send old links again
    try:
        for it in items:
            if it["id"] in state:
                print(f"exists {it['id']} → {state[it['id']]} (tracker.json)")
                continue
            try:
                found = jira.find(label(key, it["id"]))
            except JiraError as e:
                failed += 1
                print(f"failed {it['id']}: the duplicate search — {e}", file=sys.stderr)
                continue
            if found:
                state[it["id"]] = found
                print(f"exists {it['id']} → {found} (label {label(key, it['id'])})")
                continue
            epic = it["id"] == "epic"
            typ = a.epic_type if epic else a.type
            parent = a.parent if form == "task" or a.parent else (None if epic else state.get("epic"))
            if form == "decomposition" and not epic and not parent and a.apply:
                failed += 1
                print(f"skipped {it['id']}: the epic was not created", file=sys.stderr)
                continue
            more = epic_extra if epic else extra
            fields = {"project": {"key": a.project}, "issuetype": {"name": typ}, "summary": it["summary"],
                      "description": it["description"], **more,
                      "labels": [label(key), label(key, it["id"])] + extra_labels(more.get("labels"))}  # duplicate guard kept
            if parent:
                if a.epic_field:
                    fields[a.epic_field] = parent
                else:
                    fields["parent"] = {"key": parent}
            where = f" under {parent}" if parent else (" under the epic" if form == "decomposition" and not epic else "")
            if not a.apply:
                print(f"create {it['id']} {typ} «{it['summary']}»{where}")
                continue
            try:
                state[it["id"]] = jira.send("POST", "/rest/api/2/issue", {"fields": fields})["key"]
                made.add(it["id"])
                print(f"created {it['id']} → {state[it['id']]}{where}")
            except JiraError as e:
                failed += 1
                print(f"failed {it['id']}: {e}", file=sys.stderr)
        for it in items:
            for dep in it["depends"]:
                src, dst = state.get(dep), state.get(it["id"])
                if not a.apply:
                    print(f"link {dep} blocks {it['id']}")
                    continue
                if not (src and dst):
                    print(f"skipped link {dep} blocks {it['id']}: an issue was not created", file=sys.stderr)
                    continue
                if not made & {dep, it["id"]}:
                    continue  # both existed before this run: the link was sent then
                try:
                    jira.send("POST", "/rest/api/2/issueLink", link_body(src, dst))
                    print(f"linked {src} blocks {dst}")
                except JiraError as e:
                    failed += 1
                    print(f"failed link {dep} → {it['id']}: {e}", file=sys.stderr)
    finally:
        if a.apply:
            state_file.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{state_file}: {len([k for k in state if k != 'parent'])} issue(s)")
    if not a.apply:
        print("plan only — nothing written; to write: the same command with --apply after the user's «yes»")
    return 1 if failed else 0


def cmd_update(a, jira):
    path = Path(a.file)
    form, items = items_of(path)
    state_file = path.parent / "tracker.json"
    if not form or not state_file.is_file():
        print(f"{path}: no known form or no tracker.json next to it (run create first)", file=sys.stderr)
        return 2
    state = json.loads(state_file.read_text(encoding="utf-8"))
    failed = 0
    for it in items:
        k = state.get(it["id"])
        if it["id"] == "epic" and "parent" in state:
            continue  # the rows went under an existing issue (`create --parent`): not ours to edit
        if not k:
            print(f"not created {it['id']} «{it['summary']}» — run create")
            continue
        if not a.apply:
            print(f"update {it['id']} → {k} «{it['summary']}»")
            continue
        try:
            jira.send("PUT", f"/rest/api/2/issue/{k}", {"fields": {"summary": it["summary"], "description": it["description"]}})
            print(f"updated {it['id']} → {k}")
        except JiraError as e:
            failed += 1
            print(f"failed {it['id']} → {k}: {e}", file=sys.stderr)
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
    u = sub.add_parser("update", allow_abbrev=False)
    u.add_argument("file")
    ln = sub.add_parser("link", allow_abbrev=False)
    ln.add_argument("a")
    ln.add_argument("b")
    ln.add_argument("--type", default="Blocks")
    for p in (c, u, ln):
        p.add_argument("--apply", action="store_true")
        p.add_argument("--env-file")
    a = ap.parse_args(argv)
    try:
        base, auth = env_access(a.env_file)
        jira = Writer(base, auth)
        return {"create": cmd_create, "update": cmd_update, "link": cmd_link}[a.cmd](a, jira)
    except JiraError as e:
        print(f"jira: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
