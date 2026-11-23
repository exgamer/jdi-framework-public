#!/usr/bin/env python3
"""Read-only snapshot of a Jira board (`snapshot.md` of module jira).

  fetch.py --board <id | name> --out <dir> [--jql "<filter>"] [--dev-status <regex>] [--env-file <path>]

Access — environment: `JIRA_BASE_URL` (https; http only for localhost), `JIRA_TOKEN`, `JIRA_EMAIL` (Cloud: Basic
email:token; empty — Bearer token, Server/Data Center PAT). `--env-file` reads `KEY=VALUE` lines of these three names
when the environment has none. The token is never printed or written.
Requests — GET only: the board (by id or exact name), its estimation field, the status list, the board issues
(`--jql` narrows, e.g. `updated >= 2026-01-01`) with `expand=changelog`; a history the inline changelog cut — the full
one by `/rest/api/2/issue/<key>/changelog` (no such endpoint — the key goes to `meta.changelog_incomplete`).
429 / 503 — a retry after `Retry-After` (at most 5).
A scrum board — also its sprints (dates, state, goal).
Writes `<dir>/jira-snapshot.json`: the sprints; per issue — fields, events (status, assignee, story points, sprint) and `flow`
with sprint participation (`structure.md`, «Flow»); no e-mails. Prints the issue count, incomplete histories, the file and its sha256 — for the
«Reproduce:» line of the report. `JIRA_NOW` (ISO time) fixes the snapshot time: the end of open intervals.
Exit: 0 — written; 1 — a Jira or access error; 2 — usage.
"""
import argparse
import base64
import datetime
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PAGE = 100
RETRIES = 5
DEV_STATUS = r"в работе|in progress|in development|разработк"
FIELDS = ("summary,status,issuetype,assignee,reporter,created,resolutiondate,labels,components,parent,"
          "timespent,timeoriginalestimate,sprint,closedSprints")
KEEP = {"status": "status", "assignee": "assignee", "sprint": "sprint"}  # changelog field → event field


class JiraError(Exception):
    pass


def env_access(env_file):
    keys = ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_TOKEN")
    vals = {k: os.environ.get(k, "") for k in keys}
    if env_file and not vals["JIRA_TOKEN"]:
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            k, sep, v = line.strip().partition("=")
            if sep and k.strip() in keys and not vals[k.strip()]:
                vals[k.strip()] = v.strip().strip("'\"")
    if not vals["JIRA_BASE_URL"] or not vals["JIRA_TOKEN"]:
        raise JiraError("no JIRA_BASE_URL or JIRA_TOKEN in the environment (or --env-file)")
    url = urllib.parse.urlparse(vals["JIRA_BASE_URL"])
    if url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1"):
        raise JiraError("JIRA_BASE_URL is not https — the token would go in clear text")
    if vals["JIRA_EMAIL"]:
        auth = "Basic " + base64.b64encode(f"{vals['JIRA_EMAIL']}:{vals['JIRA_TOKEN']}".encode()).decode()
    else:
        auth = "Bearer " + vals["JIRA_TOKEN"]
    return vals["JIRA_BASE_URL"].rstrip("/"), auth


class Jira:
    def __init__(self, base, auth):
        self.base, self.auth = base, auth

    def get(self, path, params=None, missing_ok=False):
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        for attempt in range(RETRIES + 1):
            req = urllib.request.Request(url, method="GET",
                                         headers={"Authorization": self.auth, "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code in (429, 503) and attempt < RETRIES:
                    time.sleep(min(float(e.headers.get("Retry-After") or 2 ** attempt), 30))
                    continue
                if e.code == 404 and missing_ok:
                    return None
                raise JiraError(f"HTTP {e.code} on {path}") from None
            except urllib.error.URLError as e:
                raise JiraError(f"{path}: {e.reason}") from None
        raise JiraError(f"{path}: still {RETRIES} retries")

    def pages(self, path, params, key):
        start = 0
        while True:
            body = self.get(path, dict(params, startAt=start, maxResults=PAGE))
            items = body.get(key) or []
            yield from items
            start += len(items)
            if not items or body.get("isLast") or ("total" in body and start >= body["total"]):
                return


def board_of(jira, ref):
    if ref.isdigit():
        b = jira.get(f"/rest/agile/1.0/board/{ref}")
        return {"id": b["id"], "name": b.get("name", ""), "type": b.get("type")}
    found = [b for b in jira.pages("/rest/agile/1.0/board", {"name": ref}, "values")
             if b.get("name", "").lower() == ref.lower()]
    if len(found) != 1:
        raise JiraError(f"board «{ref}»: {len(found)} with this exact name — pass --board <id>")
    return {"id": found[0]["id"], "name": found[0]["name"], "type": found[0].get("type")}


def when(s):
    """Jira time (`2026-01-15T10:23:45.123+0600`) → aware datetime; None for empty."""
    if not s:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.datetime.strptime(s, fmt)
        except ValueError:
            pass
    return datetime.datetime.fromisoformat(s)


def iso(t):
    return t.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


def person(p):
    """Display name and account id only — never the e-mail."""
    if not p:
        return None
    return {"id": p.get("accountId") or p.get("key") or p.get("name"), "name": p.get("displayName") or ""}


def events_of(histories, sp_field):
    out = []
    for h in histories:
        for it in h.get("items", []):
            field = "sp" if sp_field and it.get("fieldId") == sp_field else KEEP.get((it.get("field") or "").lower())
            if field:
                out.append({"at": iso(when(h.get("created"))), "field": field, "from": it.get("fromString"),
                            "to": it.get("toString"), "by": (h.get("author") or {}).get("displayName")})
    return sorted(out, key=lambda e: e["at"])


def hours(a, b):
    return round((b - a).total_seconds() / 3600, 2)


def flow(issue, statuses, dev, now):
    """Status and assignee timeline → `structure.md`, «Flow»."""
    created = when(issue["created"])
    evs = [e for e in issue["events"] if e["field"] in ("status", "assignee")]
    status = next((e["from"] for e in evs if e["field"] == "status"), issue["status"])
    first_a = next((e for e in evs if e["field"] == "assignee"), None)
    assignee = first_a["from"] if first_a else (issue["assignee"] or {}).get("name")
    status_h, cat_h, dev_h = {}, {}, {}
    in_progress_at = done_at = None
    reopened, dev_entries = 0, 1 if re.search(dev, status or "", re.I) else 0
    if statuses.get(status) == "indeterminate":
        in_progress_at = created
    t = created
    for e in evs + [{"at": iso(now), "field": "end"}]:
        at = when(e["at"])
        span = max(hours(t, at), 0.0)
        status_h[status] = round(status_h.get(status, 0) + span, 2)
        cat = statuses.get(status, "unknown")
        cat_h[cat] = round(cat_h.get(cat, 0) + span, 2)
        if re.search(dev, status or "", re.I) and assignee:
            dev_h[assignee] = round(dev_h.get(assignee, 0) + span, 2)
        t = at
        if e["field"] == "assignee":
            assignee = e["to"]
        elif e["field"] == "status":
            was, status = statuses.get(status), e["to"]
            now_cat = statuses.get(status)
            if now_cat == "indeterminate" and in_progress_at is None:
                in_progress_at = at
            if now_cat == "done" and was != "done":
                done_at = at
            if was == "done" and now_cat != "done":
                reopened += 1
                done_at = None
            if re.search(dev, status or "", re.I):
                dev_entries += 1
    if statuses.get(issue["status"]) == "done" and done_at is None:
        done_at = when(issue["resolved"]) or created
    developer = max(dev_h, key=lambda k: (dev_h[k], -list(dev_h).index(k))) if dev_h else (
        assignee or (issue["assignee"] or {}).get("name"))
    return {"in_progress_at": iso(in_progress_at), "done_at": iso(done_at),
            "cycle_hours": hours(in_progress_at, done_at) if in_progress_at and done_at else None,
            "lead_hours": hours(created, done_at) if done_at else None,
            "status_hours": status_h, "category_hours": cat_h, "reopened": reopened, "dev_entries": dev_entries,
            "dev_hours_by_assignee": dev_h, "developer": developer}


def names(s):
    return {x.strip() for x in (s or "").split(",") if x.strip()}


def sprint_flow(issue, sprints):
    """Per board sprint the issue touched: in it at the start, added / removed after the start, done inside,
    story points at the start and at the end (`structure.md`, «Flow»)."""
    evs = issue["events"]
    first = next((e for e in evs if e["field"] == "sprint"), None)
    member = names(first["from"]) if first else set(issue["sprints"])
    sp_first = next((e for e in evs if e["field"] == "sp"), None)
    sp0 = sp_first["from"] if sp_first else issue["story_points"]
    timeline = [(when(issue["created"]), set(member), sp0)]
    for e in evs:
        if e["field"] == "sprint":
            member = names(e["to"])
        elif e["field"] == "sp":
            sp0 = e["to"]
        timeline.append((when(e["at"]), set(member), sp0))

    def state(t):
        cur = (set(), None)
        for at, m, sp in timeline:
            if at > t:
                break
            cur = (m, sp)
        return cur

    def num(v):
        try:
            return float(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            return None

    done = when(issue["flow"]["done_at"])
    out = {}
    for sp in sprints:
        start, end = when(sp["start"]), when(sp["complete"] or sp["end"])
        if not start or sp["name"] not in {n for _, m, _ in timeline for n in m}:
            continue
        at_start, sp_start = state(start)
        added = next((at for at, m, _ in timeline if start < at <= (end or at) and sp["name"] in m
                      and sp["name"] not in state(at - datetime.timedelta(microseconds=1))[0]), None)
        removed = next((at for at, m, _ in timeline if start < at <= (end or at) and sp["name"] not in m
                        and sp["name"] in state(at - datetime.timedelta(microseconds=1))[0]), None)
        m_end, sp_end = state(end) if end else (member, sp0)
        out[sp["name"]] = {"at_start": sp["name"] in at_start, "added_at": iso(added), "removed_at": iso(removed),
                           "at_end": sp["name"] in m_end,
                           "done_in_sprint": bool(done and start <= done <= (end or done) and sp["name"] in m_end),
                           "sp_at_start": num(sp_start) if sp["name"] in at_start else None,
                           "sp_at_end": num(sp_end)}
    return out


def issue_of(raw, sp_field, histories):
    f = raw.get("fields") or {}
    sprints = [s.get("name") for s in (f.get("closedSprints") or []) + ([f["sprint"]] if f.get("sprint") else [])]
    return {"key": raw["key"], "summary": f.get("summary"), "type": (f.get("issuetype") or {}).get("name"),
            "subtask": bool((f.get("issuetype") or {}).get("subtask")),
            "status": (f.get("status") or {}).get("name"),
            "category": ((f.get("status") or {}).get("statusCategory") or {}).get("key"),
            "assignee": person(f.get("assignee")), "reporter": person(f.get("reporter")),
            "created": iso(when(f.get("created"))), "resolved": iso(when(f.get("resolutiondate"))),
            "story_points": f.get(sp_field) if sp_field else None, "labels": f.get("labels") or [],
            "components": [c.get("name") for c in f.get("components") or []],
            "parent": (f.get("parent") or {}).get("key"), "sprints": sprints,
            "timespent_hours": round(f["timespent"] / 3600, 2) if f.get("timespent") else None,
            "estimate_hours": round(f["timeoriginalestimate"] / 3600, 2) if f.get("timeoriginalestimate") else None,
            "events": events_of(histories, sp_field)}


def snapshot(jira, board_ref, jql, dev, now):
    board = board_of(jira, board_ref)
    conf = jira.get(f"/rest/agile/1.0/board/{board['id']}/configuration")
    sp_field = ((conf.get("estimation") or {}).get("field") or {}).get("fieldId")
    statuses = {s["name"]: (s.get("statusCategory") or {}).get("key") for s in jira.get("/rest/api/2/status")}
    params = {"fields": FIELDS + ("," + sp_field if sp_field else ""), "expand": "changelog"}
    if jql:
        params["jql"] = jql
    sprints = []
    if board.get("type") == "scrum":
        sprints = [{"id": s["id"], "name": s.get("name"), "state": s.get("state"), "goal": s.get("goal") or "",
                    "start": iso(when(s.get("startDate"))), "end": iso(when(s.get("endDate"))),
                    "complete": iso(when(s.get("completeDate")))}
                   for s in jira.pages(f"/rest/agile/1.0/board/{board['id']}/sprint", {}, "values")]
    issues, incomplete = [], []
    for raw in jira.pages(f"/rest/agile/1.0/board/{board['id']}/issue", params, "issues"):
        log = raw.get("changelog") or {}
        histories = log.get("histories") or []
        if log.get("total", len(histories)) > len(histories):
            full = jira.get(f"/rest/api/2/issue/{raw['key']}/changelog", {"maxResults": PAGE}, missing_ok=True)
            if full is None:
                incomplete.append(raw["key"])
            else:
                histories = list(jira.pages(f"/rest/api/2/issue/{raw['key']}/changelog", {}, "values"))
        issues.append(issue_of(raw, sp_field, histories))
    for it in issues:
        it["flow"] = flow(it, statuses, dev, now)
        it["flow"]["sprints"] = sprint_flow(it, sprints)
    return {"meta": {"source": "jira", "site": urllib.parse.urlparse(jira.base).hostname, "board": board,
                     "jql": jql, "fetched_at": iso(now), "issues": len(issues), "sp_field": sp_field,
                     "dev_status": dev, "changelog_incomplete": sorted(incomplete)},
            "statuses": statuses, "sprints": sprints, "issues": sorted(issues, key=lambda i: i["key"])}


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--board", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--jql", default="")
    p.add_argument("--dev-status", default=DEV_STATUS)
    p.add_argument("--env-file")
    a = p.parse_args()
    now = datetime.datetime.fromisoformat(os.environ["JIRA_NOW"]) if os.environ.get("JIRA_NOW") else \
        datetime.datetime.now(datetime.timezone.utc)
    try:
        jira = Jira(*env_access(a.env_file))
        snap = snapshot(jira, a.board, a.jql, a.dev_status, now)
    except JiraError as e:
        print(f"jira: {e}", file=sys.stderr)
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(snap, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    tmp = out / "jira-snapshot.json.tmp"
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(out / "jira-snapshot.json")
    inc = snap["meta"]["changelog_incomplete"]
    print(f"board: {snap['meta']['board']['name']} ({snap['meta']['board']['id']})")
    print(f"issues: {snap['meta']['issues']}")
    print(f"incomplete histories: {len(inc)}" + (f" — {', '.join(inc[:10])}" if inc else ""))
    print(f"snapshot: {out / 'jira-snapshot.json'}")
    print(f"sha256: {hashlib.sha256(text.encode('utf-8')).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
