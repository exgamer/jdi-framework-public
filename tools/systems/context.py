"""System context of an audit workspace — the one reader and writer of `<ws>/system/` (`approaches/process/systems.md#context`).

Library, no command line: a system audit writes the snapshot (`/jdi-audit`, its `context` step → `write`),
`tools/systems/systems.py` links a project, records its changes and reads (`link-audit`, `audit-event`, `show`,
`from-audit` → `link`, `hooks`, `record`, `select`, `link_rows`). Files, no date in the path — the last run replaces them:
- `context.json` — the audit's snapshot, not secret: `version`, `system`, `run`, `date`, `about`; `components` {id: role,
  stack, zone, owner, purpose, repo (no user or password), ref, commit, calls [{what, base, to}], routes [{route,
  auth}]}; `links` [{from, to, kind (`call` — the system map, `link` — a
  cross-service verdict), what (method and path, or the channel), auth, verdict (`ok` | `risk` | `bad` | `none`), reason,
  finding (tag)}]; `invariants` [{id, text, state (`holds` | `broken` | `unknown`), broken_in}]; `pd` {id: {category:
  count}}; `externals` [{id, name, kind}];
- `findings.json` — open findings (vulnerabilities — restricted access): `run`, `date`, `findings` [{key (the audit
  task's stable key, the same id the project backlog import gets), component, owner, tag, level, bucket (`urgent` | `backlog`
  | `optional` | `outside`), summary, places [`<id>/<path>:<line>`], invariant}].
- `changes/<id>.json` — events, one file each, never edited (parallel writers do not conflict): id (the file name:
  component, commit, kind, branch, task), component, branch, commit, time (the commit's, seconds), seq (recording
  order, `time.time_ns()` and a counter; orders events of one second — `order`, an old event without it — 0), kind (`hook` |
  `task`), task, base (a branch's merge base with `ref`), calls, routes (the component's whole surface, its project
  map), closed [finding keys]; a task's — dirty (uncommitted edits at its end) and at (its end, seconds); a `ref`
  event's — merged and dropped [ids of this component's earlier events]. The current context = the snapshot + the
  events, applied on read (`view`): the same result in any order of arrival. A hook event of the component's `ref`
  branch is state (the latest by `order` gives its calls and routes); the other events (other branches; a task's —
  the working tree at its end) — the layer «in work», compared with its base, until a later `ref` event names them
  merged (their commit in the main branch; a dirty task's — a later commit of its branch; then their closed findings
  count) or dropped (a branch gone unmerged — ignored). A new snapshot folds the events its pinned commits contain
  (`write` with the clones).
A project's link — `.jdi/settings.local.json` key `system` {path, component} of the main worktree (`tools/modules/settings.py`,
not in git; a `git worktree` copy uses it); its git hooks `post-commit`, `post-merge` (`hooks`) record an event in the
background; a failure — a line in `.jdi/state/system-context.log` that `select` shows.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
import settings  # noqa: E402
import workdir  # noqa: E402

VERSION = 1
CONTEXT, FINDINGS = "system/context.json", "system/findings.json"  # in the workspace
CHANGES = "system/changes"
HOOKS = ("post-commit", "post-merge")
MARK = "jdi-system-context"   # our line in a git hook
FAIL_NAME = "system-context.log"
FAIL_LOG = f".jdi/state/{FAIL_NAME}"
KEY = "system"          # the key of `.jdi/settings.local.json`
LIMIT = 30              # lines `select` prints
MAX_LOG = 500           # commits of HEAD a rebased or squashed branch is looked for in
BUCKETS = ("urgent", "backlog", "optional", "outside")
USERINFO = re.compile(r"(?<=://)[^/@\s]+@")
_last_seq = 0  # the last `seq` this process gave: two events in one nanosecond still differ


def next_seq() -> int:
    """The event's recording number: `time.time_ns()`, raised past this process's last one — orders two events whose
    commit time is the same second."""
    global _last_seq
    _last_seq = max(time.time_ns(), _last_seq + 1)
    return _last_seq


def order(e: dict) -> tuple:
    """Event order: the commit time (seconds), then `seq` (an old event without it — 0), then the commit."""
    return e.get("time") or 0, e.get("seq") or 0, e.get("commit") or ""


def after(hook: dict, task: dict) -> bool:
    """A hook event's commit is made after a task's end: a later second, or the same second and recorded later (`seq`)."""
    return (hook.get("time") or 0, hook.get("seq") or 0) > (task.get("at") or 0, task.get("seq") or 0)


def folder(ws) -> Path:
    return (Path(ws) / CONTEXT).parent


def _json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")  # a reader never sees a half-written file
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def clean_repo(repo: str) -> str:
    """A repository address without a user or a password (`https://user:token@host/x` → `https://host/x`)."""
    return USERINFO.sub("", str(repo or ""))


def write(ws, context: dict, findings: list[dict] | None, clones: dict | None = None) -> Path:
    """The snapshot `context.json` and `findings.json` (None — the previous findings kept: a run without findings);
    the events whose commit the pinned commit of `clones` {id: clone path} contains are folded (deleted), their closed
    findings leave the kept ones; the dropped events too.
    Returns the folder."""
    out = folder(ws)
    ctx = {**context, "version": VERSION}
    for c in (ctx.get("components") or {}).values():
        c["repo"] = clean_repo(c.get("repo", ""))
    _write(Path(ws) / CONTEXT, ctx)
    comps, evs = ctx.get("components") or {}, events_of(ws)
    done = {i for _, e in evs if e.get("kind") != "task" for i in e.get("merged", [])}
    gone = {i for _, e in evs if e.get("kind") != "task" for i in e.get("dropped", [])}
    fold, closed = [p for p, ev in evs if ev.get("id") in gone], set()
    for p, ev in evs:  # in the pinned commit — merged; a dirty task waits for its branch's commit; dropped — folded
        c, clone = comps.get(ev.get("component"), {}), (clones or {}).get(ev.get("component"))
        if p not in fold and (ev.get("id") in done or clone and c.get("commit")
                              and _ancestor(Path(clone), ev.get("commit", ""), c["commit"])
                              and not (ev.get("kind") == "task" and ev.get("dirty"))):
            fold.append(p)
            closed |= set(ev.get("closed", []))
    if findings is None:  # a run without findings: the previous ones, less those the folded events closed
        prev = _json(Path(ws) / FINDINGS)
        if isinstance(prev, dict) and closed:
            prev["findings"] = [f for f in prev.get("findings", []) if f.get("key") not in closed]
            _write(Path(ws) / FINDINGS, prev)
    else:
        _write(Path(ws) / FINDINGS, {"run": ctx.get("run", ""), "date": ctx.get("date", ""), "findings": findings})
    for p in fold:
        p.unlink(missing_ok=True)
    return out


def load(ws) -> tuple[dict, list[dict]]:
    """(context, findings); no context — LookupError."""
    ctx = _json(Path(ws) / CONTEXT)
    if not isinstance(ctx, dict):
        raise LookupError(f"no system context in {folder(ws)} — a finished `/jdi-audit` run writes it (audit.py context)")
    fs = _json(Path(ws) / FINDINGS)
    return ctx, [f for f in (fs or {}).get("findings", []) if isinstance(f, dict)]


def _git(project: Path, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def _norm(repo: str) -> str:
    """`git@host:a/b.git`, `https://host/a/b` → `host/a/b` — one form to compare addresses."""
    s = clean_repo(repo).strip().lower()
    s = re.sub(r"^[a-z+]+://", "", s)
    s = re.sub(r"^[^@/]+@([^:/]+):", r"\1/", s)
    return re.sub(r"\.git$", "", s).rstrip("/")


def component_of(project: Path, ctx: dict, ws: Path) -> list[str]:
    """Components of the context this project is: by its `origin` address, else by its path (relative — to `ws`)."""
    comps = ctx.get("components") or {}
    origin = _norm(_git(project, "remote", "get-url", "origin"))
    hits = [cid for cid, c in comps.items() if origin and _norm(c.get("repo", "")) == origin]
    if not hits:
        here = str(project.resolve())
        hits = [cid for cid, c in comps.items()
                if c.get("repo") and not re.match(r"^[a-z+]+://|^[^/@\s]+@", c["repo"])
                and str((ws / Path(c["repo"]).expanduser()).resolve()) == here]
    return hits


def link(project: Path, ws: Path, component: str | None = None) -> str:
    """The project's workspace and component → `.jdi/settings.local.json`; returns the component."""
    ctx, _ = load(ws)
    comps = ctx.get("components") or {}
    if component:
        if component not in comps:
            raise LookupError(f"no component {component} in the context — one of: {', '.join(sorted(comps))}")
    else:
        hits = component_of(project, ctx, ws)
        if len(hits) != 1:
            raise LookupError(("several components match: " + ", ".join(hits) if hits else
                               "the project's origin matches no component") +
                              f" — --component one of: {', '.join(sorted(comps))}")
        component = hits[0]
    data = _local(project)
    data[KEY] = {"path": str(ws.resolve()), "component": component}
    settings.write_local(project, data)
    return component


def _local(project: Path) -> dict:
    """The personal settings to rewrite; a file that is not a JSON object — LookupError (its other keys are kept)."""
    p = settings.local_path(project)
    if p.is_file() and not isinstance(_json(p), dict):
        raise LookupError(f"{p} is not a JSON object — fix it by hand, nothing written")
    return settings.read_local(project)


def unlink(project: Path) -> bool:
    data = _local(project)
    if KEY not in data:
        return False
    data.pop(KEY)
    settings.write_local(project, data)
    return True


def home(project: Path) -> Path:
    """The main worktree of the project: a `git worktree` copy (`/jdi-parallel`) shares its link and failure line."""
    common = _common(project)
    return common.parent if common and common.name == ".git" else Path(project)


def _common(project: Path) -> Path | None:
    """The git folder shared by the worktrees (any git version: the output may be relative)."""
    d = _git(project, "rev-parse", "--git-common-dir")
    return (Path(project) / d).resolve() if d else None


def linked(project: Path) -> dict | None:
    v = settings.read_local(home(project)).get(KEY)
    return v if isinstance(v, dict) and v.get("path") and v.get("component") else None


def freshness(project: Path, ctx: dict, cid: str) -> str:
    c = (ctx.get("components") or {}).get(cid, {})
    sha = c.get("commit", "")
    head = _git(project, "rev-parse", "HEAD")
    if not sha:
        return "no pinned commit"
    if head == sha:
        return f"pinned {sha[:8]} = HEAD"
    n = _git(project, "rev-list", "--count", f"{sha}..HEAD")
    if not n:
        return f"pinned {sha[:8]} — not in this clone (git fetch), the context may be stale"
    if n == "0":  # HEAD is an ancestor of the pinned commit, or on another branch without new commits
        return f"pinned {sha[:8]} — HEAD is not after it (an older or another branch), the context may not match the code"
    return f"pinned {sha[:8]}, {n} commit(s) since in this clone"


def backlog_ids(project: Path) -> dict[str, str]:
    """{audit task key: «B7 open»} — rows of the project backlog imported from an audit task list (source `<run>/<key>`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backlog"))
    import backlog  # noqa: PLC0415
    out = {}
    for r in backlog.load(project):
        src = r.get("source", "")
        if "/" in src:
            out[src.split("/", 1)[1]] = f"{r['id']} {r.get('status', '')}".strip()
    return out


def _touches(x: dict, cid: str) -> bool:
    return cid in (x.get("from"), x.get("to"))


def _words_hit(text: str, words: list[str]) -> bool:
    return not words or any(w in text.casefold() for w in words)


def select(project: Path, grep: str = "", limit: int = LIMIT) -> list[str]:
    """The block «System context» for the briefs, of the current context (`view`): this component, freshness (with the
    hook's last failure), its open findings (urgent — always; the rest — by `grep`, else counted; closed since the audit —
    counted), the branches in work that touch it and their clashes, then its links, the invariants, its personal data
    (cut to `limit` lines, findings and clashes kept); no link — []; a link to a missing context — one line."""
    ln = linked(project)
    if not ln:
        return []
    try:
        ctx, fs = load(Path(ln["path"]))
    except LookupError as e:
        return [f"System context: {e.args[0]}"]
    cid, words = ln["component"], [w.casefold() for w in (grep or "").split()]
    c = (ctx.get("components") or {}).get(cid, {})
    v = view(ctx, fs, [e for _, e in events_of(ln["path"])])
    ups = sum(n["updates"] for n in v["components"].values())
    moved = sorted(k for k, n in v["components"].items() if any(n["changed"].values()))
    out = [f"System context — {ctx.get('system', '?')}, audit {ctx.get('run', '?')} ({ctx.get('date', '?')}); "
           f"this component {cid} ({c.get('role', '?')}, {c.get('stack', '?')})"
           + (f": {c['purpose']}" if c.get("purpose") else ""),
           f"- freshness: {freshness(project, ctx, cid)}; {ups} update(s) of the main branches since the audit"
           + (f"; links changed in {', '.join(moved)} — the invariants may be stale: a light audit (`/jdi-audit --context`)"
              if moved else "")]
    failed = workdir.state_path(home(project), FAIL_NAME)
    if failed.is_file():
        out.append(f"- context not updated by the git hook: {failed.read_text(encoding='utf-8').strip()[:200]}")
    if ctx.get("about"):
        out.append(f"- system: {ctx['about']}")
    if v["closed"]:
        out.append(f"- findings closed since the audit: {len(v['closed'])}")
    fs = v["open"]
    mine = [f for f in fs if f.get("component") == cid]
    known = backlog_ids(project) if mine else {}
    shown = [f for f in mine if f.get("bucket") == "urgent"
             or (words and _words_hit(f"{f.get('tag', '')} {f.get('summary', '')}", words))]
    shown.sort(key=lambda f: BUCKETS.index(f["bucket"]) if f.get("bucket") in BUCKETS else 9)
    counts = {b: sum(1 for f in mine if f.get("bucket") == b) for b in BUCKETS}
    if mine:
        out.append(f"- open findings of {cid}: " + ", ".join(f"{b} {n}" for b, n in counts.items() if n))
    for f in shown:  # before the links: the limit cuts links, never an urgent finding
        where = ", ".join(f.get("places", [])[:3]) + (f" (+{len(f['places']) - 3})" if len(f.get("places", [])) > 3 else "")
        out.append(f"  - {f.get('bucket')} {f['key']} {f.get('level', '')} {f.get('tag', '')} — {f.get('summary', '')}"
                   + (f" — {where}" if where else "")
                   + (f" — invariant {f['invariant']}" if f.get("invariant") else "")
                   + (f" — backlog {known[f['key']]}" if f["key"] in known else ""))
    for k, who in v["clash"]:  # two branches change one call or route — both are told
        if any(w.split("/", 1)[0] == cid for w in who) or k.split(":", 1)[0] == cid:
            out.append(f"- WARNING: {' and '.join(who)} both change {k} — agree before merging")
    rest = []
    for w in v["work"]:
        ch = {k: [x for x in xs if w["component"] == cid or x.split(":", 1)[0] == cid] for k, xs in w["changed"].items()}
        if any(ch.values()) or (w["component"] == cid and w["closed"]):
            rest.append(f"- in work: branch {w['branch']} of {w['component']} — "
                        + "; ".join([f"{k} {', '.join(xs)}" for k, xs in ch.items() if xs]
                                    + ([f"closes {', '.join(w['closed'])}"] if w["closed"] else [])))
    for x in [x for x in v["links"] if _touches(x, cid)]:
        side = f"out → {x['to']}" if x.get("from") == cid else f"in ← {x['from']}"
        tail = ", ".join(v for v in (f"auth {x['auth']}" if x.get("auth") else "",
                                     x.get("verdict", "") if x.get("verdict") not in ("", "none") else "",
                                     x.get("reason", ""), f"finding {x['finding']}" if x.get("finding") else "") if v)
        rest.append(f"- link {side}: {x.get('what', '?')}" + (f" ({tail})" if tail else ""))
    for i in ctx.get("invariants") or []:
        state = i.get("state", "unknown") + (f" in {', '.join(i['broken_in'])}" if i.get("broken_in") else "")
        rest.append(f"- invariant {i.get('id')}: {i.get('text', '')} — {state}")
    pd = (ctx.get("pd") or {}).get(cid)
    if pd:
        rest.append("- personal data: " + ", ".join(f"{k} {v}" for k, v in pd.items()))
    room = max(limit - len(out), 1)
    if len(rest) > room:
        rest = rest[:room - 1] + [f"… {len(rest) - room + 1} more links, invariants — {Path(ln['path']) / CONTEXT}"]
    out += rest
    return out


def link_rows(ws: Path, cid: str) -> list[dict]:
    """Rows of `docs/systems.md` from the current context's calls of this component (`view`): one per other side and
    direction, its calls in `calls` (`systems.py` writes the contract); a target not known (`?`) or external — no row."""
    ctx, fs = load(ws)
    by: dict[tuple[str, str], list[str]] = {}
    for x in view(ctx, fs, [e for _, e in events_of(ws)])["links"]:
        if x.get("kind") != "call" or not _touches(x, cid) or {"external", "?"} & {x["from"], x["to"]} \
                or x["from"] == x["to"]:
            continue
        key = (x["to"], "out") if x["from"] == cid else (x["from"], "in")
        if x.get("what") and x["what"] not in by.setdefault(key, []):
            by[key].append(x["what"])
    return [{"system": s, "direction": d, "calls": w, "source": f"audit:{ctx.get('run', '')}"} for (s, d), w in sorted(by.items())]


# ---- events: the hook and the end of a task record what changed since the snapshot

def _ancestor(repo: Path, older: str, newer: str) -> bool:
    if not older or not newer:
        return False
    try:
        r = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", older, newer],
                           capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def _landed(repo: Path, commit: str, head: str, main_ids: dict | None = None) -> bool:
    """The commit is in HEAD: an ancestor, or its change is there by patch (`git patch-id --stable`) — a rebase (every
    commit of the branch since the merge base, as `git cherry`) or a squash (the branch's whole diff) among the last
    MAX_LOG commits of HEAD; `main_ids` — a cache of those patch ids for one HEAD."""
    if _ancestor(repo, commit, head):
        return True
    base = _git(repo, "merge-base", commit, head)
    if not base:
        return False
    if main_ids is None:
        main_ids = {}
    if head not in main_ids:
        main_ids[head] = set(_patch_ids(repo, ["log", "-p", f"--max-count={MAX_LOG}", "--no-merges", head]))
    have = main_ids[head]
    own = _patch_ids(repo, ["log", "-p", "--no-merges", f"{base}..{commit}"])
    whole = _patch_ids(repo, ["diff", base, commit])
    return bool(own) and set(own) <= have or bool(whole) and whole[0] in have


def _patch_ids(repo: Path, cmd: list[str]) -> list[str]:
    """Patch ids of a `git log -p` or `git diff` output — one pipe."""
    try:
        d = subprocess.run(["git", "-C", str(repo), cmd[0], "--no-ext-diff", "--no-color", *cmd[1:]],
                           capture_output=True, text=True, timeout=60)
        if d.returncode or not d.stdout.strip():
            return []
        r = subprocess.run(["git", "-C", str(repo), "patch-id", "--stable"], input=d.stdout, capture_output=True,
                           text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [x.split()[0] for x in r.stdout.splitlines() if x.strip()]


def events_of(ws) -> list[tuple[Path, dict]]:
    d = Path(ws) / CHANGES
    out = []
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        ev = _json(p)
        if isinstance(ev, dict) and ev.get("component") and ev.get("commit"):
            out.append((p, ev))
    return out


def surface(project: Path, snap: dict) -> dict:
    """The component's calls and routes now — its project map (`tools/map/map.py`, rebuilt when stale); a call's
    target — by the snapshot's call of the same address variable (no variable — of the same method and path), else «?».
    No map — LookupError."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "map"))
    import io  # noqa: PLC0415
    from contextlib import redirect_stdout  # noqa: PLC0415
    import map as projmap  # noqa: PLC0415
    import system as sysmap  # noqa: PLC0415
    with redirect_stdout(io.StringIO()):
        data, _ = projmap.fresh(project)
    if not data:
        raise LookupError("no project map (no stack part with map.build, or its build failed)")
    to_of = {c.get("base") or f"what:{c.get('what')}": c.get("to") for c in snap.get("calls") or []}
    calls, seen = [], set()
    for c in data.get("calls") or []:
        what = f"{c.get('method', '?')} {sysmap.norm_path(c.get('path', ''))}"
        if (what, c.get("base")) not in seen:
            seen.add((what, c.get("base")))
            calls.append({"what": what, "base": c.get("base") or "",
                          "to": to_of.get(c.get("base") or f"what:{what}", "?")})
    return {"calls": sorted(calls, key=lambda x: (x["to"], x["what"])), "routes": sysmap.served(data)}


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text)[:60] or "_"


def record(project: Path, task: str = "", closed=(), kind: str = "", commit: str = "", branch: str = "",
           via: str = "") -> list[str]:
    """An event of the linked project's HEAD into `changes/`; returns the lines for the user: the links changed
    since the snapshot (with the invariants to check), the findings closed. `commit`, `branch` — read by the hook when
    it fired: HEAD moved since — LookupError, no event (the map is of the working tree); a detached HEAD (a rebase) —
    no event; `via` — the hook (`post-commit` | `post-merge`), none — a manual run. Not linked — LookupError."""
    ln = linked(project)
    if not ln:
        raise LookupError("the project is not linked to an audit workspace — systems.py link-audit <project> <ws>")
    ws, cid = Path(ln["path"]), ln["component"]
    ctx, fs = load(ws)
    snap = (ctx.get("components") or {}).get(cid, {})
    ref = snap.get("ref", "")
    head = _git(project, "rev-parse", "HEAD")
    if not head:
        raise LookupError("no commit in the project")
    if commit and commit != head:
        raise LookupError(f"HEAD moved from {commit[:8]} before the hook ran — its event skipped")
    branch = branch if commit else _git(project, "symbolic-ref", "-q", "--short", "HEAD")
    if not branch:
        if commit:
            return []
        raise LookupError("a detached HEAD — check out a branch")
    closed = sorted({k.strip() for k in closed if k and k.strip()})
    kind = kind or ("task" if task or closed else "hook")
    name = f"{_slug(cid)}-{head[:12]}-{kind}-{_slug(branch)}" + (f"-{_slug(task)}" if kind == "task" else "")
    ev = {"id": name, "component": cid, "branch": branch, "commit": head,
          "time": int(_git(project, "show", "-s", "--format=%ct", "HEAD") or 0), "seq": next_seq(), "kind": kind, "task": task,
          **({"via": via} if kind == "hook" and via else {}), "base": "" if branch == ref else _merge_base(project, head, ref), **surface(project, snap), "closed": closed}
    if kind == "task":
        ev.update(dirty=bool(_git(project, "status", "--porcelain")), at=int(time.time()))
    unknown = [k for k in ev["closed"] if k not in {f.get("key") for f in fs}]
    if unknown:
        raise LookupError(f"not open findings of the context: {', '.join(unknown)}")
    if branch == ref and kind == "hook":
        ev["merged"], ev["dropped"] = _settle(project, ws, cid, ev)
    _write(ws / CHANGES / f"{name}.json", ev)
    out = [f"system context: {cid} @ {head[:8]} ({branch}) recorded"]
    ch = changed(snap, ev)
    if any(ch.values()):
        inv = ", ".join(i.get("id", "") for i in ctx.get("invariants") or []) or "none given"
        out.append("context: links changed since the audit — " + "; ".join(f"{k} {', '.join(v)}" for k, v in ch.items() if v)
                   + f" — check the invariants ({inv}); a light audit refreshes them (`/jdi-audit --context`)")
    if ev["closed"]:
        when = ("" if kind == "hook" and branch == ref else " (count once the task's commit is in the main branch)"
                if ev.get("dirty") or branch != ref else " (count at the next commit of the main branch)")
        out.append(f"context: findings closed — {', '.join(ev['closed'])}{when}")
    return out


def _merge_base(project: Path, head: str, ref: str) -> str:
    for r in (ref, f"origin/{ref}") if ref else ():
        mb = _git(project, "merge-base", head, r)
        if mb:
            return mb
    return ""


def _settle(project: Path, ws: Path, cid: str, ev: dict) -> tuple[list[str], list[str]]:
    """(merged, dropped) — ids of the component's earlier events of other lanes, at this `ref` event: a hook event —
    its commit in HEAD; a task's — clean: its commit in HEAD; dirty: a commit of its branch made after its end (`after`) and in
    HEAD (`_landed`: merged, rebased or squashed); not merged and its branch gone — dropped. By event, not by branch: a branch merged once and worked on
    again, or a name taken again, is in work again."""
    head = ev["commit"]
    local = _git(project, "for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads").splitlines()
    remote = [r for r in _git(project, "for-each-ref", "--format=%(refname:lstrip=3)", "refs/remotes").splitlines()
              if r != "HEAD"]
    refs = set(local) | set(remote)
    evs = [e for _, e in events_of(ws) if e["component"] == cid and e.get("id") and e["id"] != ev["id"]] + [ev]
    settled = {i for e in evs if e.get("kind") == "hook" and e.get("branch") == ev["branch"]
               for i in e.get("merged", []) + e.get("dropped", [])}
    merged, dropped, cache = [], [], {}
    for e in evs:
        if e is ev or e["id"] in settled or (e.get("kind") == "hook" and e.get("branch") == ev["branch"]):
            continue
        if e.get("kind") == "task" and e.get("dirty"):  # its commit — made here after its end, not pulled
            ok = any(h.get("kind") == "hook" and h.get("via", "post-commit") == "post-commit"
                     and h.get("branch") == e.get("branch") and after(h, e)
                     and _landed(project, h["commit"], head, cache) for h in evs)
        else:
            ok = _landed(project, e["commit"], head, cache)
        if ok:
            merged.append(e["id"])
        elif e.get("branch") not in refs:
            dropped.append(e["id"])
    return sorted(merged), sorted(dropped)


def lane(e: dict) -> str:
    """The line of work an event belongs to: a hook's — its branch; a task's — its branch and task (the working tree at
    the task's end, not yet a commit: state only once merged)."""
    return e.get("branch", "") if e.get("kind") != "task" else f"{e.get('branch', '')} (task {e.get('task') or e['commit'][:8]})"


def changed(old: dict, new: dict) -> dict:
    """{calls added, calls removed, routes added, routes removed, auth changed} between two surfaces."""
    oc = {f"{c.get('to', '?')}:{c['what']}" for c in old.get("calls") or []}
    nc = {f"{c.get('to', '?')}:{c['what']}" for c in new.get("calls") or []}
    orr = {r["route"]: r.get("auth") for r in old.get("routes") or []}
    nr = {r["route"]: r.get("auth") for r in new.get("routes") or []}
    return {"calls added": sorted(nc - oc), "calls removed": sorted(oc - nc), "routes added": sorted(set(nr) - set(orr)),
            "routes removed": sorted(set(orr) - set(nr)),
            "auth changed": sorted(r for r in set(nr) & set(orr) if nr[r] != orr[r])}


def view(ctx: dict, fs: list[dict], events: list[dict]) -> dict:
    """The current context — the snapshot plus the events, by data only (any order of arrival gives the same):
    {components: {id: {calls, routes, changed, updates}}, links, closed, open, work [{component, branch, changed}],
    clash [(key, [component/branch …])]}. A branch is compared with its base (the main event of its merge base, the
    snapshot when it is the pinned commit, else the main state now)."""
    comps = ctx.get("components") or {}
    ref = {cid: c.get("ref") for cid, c in comps.items()}
    main = [e for e in events if e["component"] in comps and e.get("kind") != "task" and e.get("branch") == ref[e["component"]]]
    done = {i for e in main for i in e.get("merged", [])}
    gone = {i for e in main for i in e.get("dropped", [])}
    at = {(e["component"], e["commit"]): e for e in main}
    now = {}
    for cid, c in comps.items():
        mine = sorted((e for e in main if e["component"] == cid), key=order)
        cur = mine[-1] if mine else c
        now[cid] = {"calls": cur.get("calls") or [], "routes": cur.get("routes") or [], "updates": len(mine),
                    "changed": changed(c, cur) if mine else {}}
    links = []
    for x in ctx.get("links") or []:  # an audited call still made keeps its verdict
        n = now.get(x.get("from"), {})
        if x.get("kind") != "call" or not n.get("updates") or any(
                c.get("what") == x.get("what") and c.get("to", "?") == x.get("to") for c in n["calls"]):
            links.append(x)
    for cid, n in now.items():
        if n["updates"]:
            seen = {(x["to"], x["what"]) for x in links if x.get("kind") == "call" and x.get("from") == cid}
            links += [{"from": cid, "to": c.get("to", "?"), "kind": "call", "what": c["what"], "auth": "", "verdict": "",
                       "reason": "since the audit", "finding": ""} for c in n["calls"] if (c.get("to", "?"), c["what"]) not in seen]
    closed = {k for e in main for k in e.get("closed", [])}
    closed |= {k for e in events if e.get("id") in done for k in e.get("closed", [])}
    latest: dict = {}
    for e in events:
        key = (e["component"], lane(e))
        if e["component"] in comps and e not in main and e.get("id") not in done | gone:
            if key not in latest or order(e) > order(latest[key]):
                latest[key] = e
    work, owners = [], {}
    for (cid, br), e in sorted(latest.items()):
        base = at.get((cid, e.get("base")))
        ch = changed(base or (comps[cid] if e.get("base") and e.get("base") == comps[cid].get("commit") else now[cid]), e)
        if any(ch.values()) or e.get("closed"):
            work.append({"component": cid, "branch": br, "changed": ch, "closed": e.get("closed", [])})
        who = f"{cid}/{e.get('branch', '')}"  # a task and the hook of its own branch — one side, no clash
        for k in ch["calls added"] + ch["calls removed"]:  # the caller in the key: two callers of one route — no clash
            owners.setdefault(f"{k} from {cid}", set()).add(who)
        for k in ch["routes added"] + ch["routes removed"] + ch["auth changed"]:
            owners.setdefault(f"{cid}:{k}", set()).add(who)
    return {"components": now, "links": links, "closed": sorted(closed),
            "open": [f for f in fs if f.get("key") not in closed], "work": work,
            "clash": sorted((k, sorted(v)) for k, v in owners.items() if len(v) > 1)}


# ---- git hooks of a linked project

def _hook_dir(project: Path) -> Path | None:
    d = _git(project, "rev-parse", "--git-path", "hooks")
    return (Path(project) / d).resolve() if d else None


def _ours(text: str) -> bool:
    """A hook file of ours: only the shebang, our comment and our line (an older line of ours — updated)."""
    rest = [x for x in text.splitlines() if x.strip() and x.strip() != "#!/bin/sh" and MARK not in x]
    return MARK in text and not rest


def hooks(project: Path, on: bool = True) -> list[str]:
    """`post-commit`, `post-merge` of the project record an event in the background (`systems.py audit-event --hook`,
    with the commit and branch read when the hook fired); a hook file not ours (our line added by hand included) or a
    hooks folder outside the project's `.git` (`core.hooksPath`: in the repository or shared by the machine) — not
    touched, the line to add is printed; `on=False` — our files deleted."""
    d = _hook_dir(project)
    common = _common(project)
    if d is None or not common:
        return ["git hooks: not a git repository — the context is updated only at the end of a task"]
    s = '"$r/.jdi/framework/tools/systems/systems.py"'
    line = ('r="$(CDPATH= cd "$(git rev-parse --git-common-dir)/.." && pwd)"; if command -v python3 >/dev/null && '
            f'[ -f {s} ]; then python3 {s} audit-event "$(git rev-parse --show-toplevel)" --hook --via "$(basename "$0")" '
            '--commit "$(git rev-parse HEAD)" --branch "$(git symbolic-ref -q --short HEAD)" >/dev/null 2>&1 & else '
            f'mkdir -p "$r/.jdi/state" && echo "no python3 or JDI framework" > "$r/{FAIL_LOG}"; fi  # {MARK}')
    body = f"#!/bin/sh\n# {MARK}: the system context of the audit workspace (systems.py link-audit)\n{line}\n"
    inside = d.is_relative_to(common)
    out = []
    for name in HOOKS:
        f = d / name
        text = f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""
        ours = f.is_file() and _ours(text)
        if not on:
            if ours:
                f.unlink()
                out.append(f"git hook {name}: removed")
            elif MARK in text:
                out.append(f"git hook {name}: holds other lines — delete the line with «{MARK}» by hand")
            continue
        if MARK in text and not ours:
            out.append(f"git hook {name}: our line is in a hook of its own — kept as it is")
        elif not inside or (f.exists() and not ours):
            out.append(f"git hook {name}: {'a hook of its own' if inside else 'the hooks folder is outside .git (core.hooksPath)'}"
                       f" — add this line to it by hand: {line}")
        else:
            d.mkdir(parents=True, exist_ok=True)
            f.write_text(body, encoding="utf-8")
            f.chmod(0o755)
            out.append(f"git hook {name}: {'kept' if ours else 'added'}")
    return out


def fail(project: Path, reason: str) -> None:
    """The hook's failure — one line for `select`; the commit is never blocked."""
    p = workdir.state_path(home(project), FAIL_NAME, write=True)
    p.write_text(f"{_git(project, 'rev-parse', '--short', 'HEAD')}: {reason}\n", encoding="utf-8")
