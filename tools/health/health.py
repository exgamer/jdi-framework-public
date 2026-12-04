#!/usr/bin/env python3
"""Framework health of a project — signals from the data the framework already writes, no model: spend out of line and
framework parts that stopped working. Read-only, except `--write`.

  health.py <project> [--task KEY] [--json]   — signals, one line each: «signal <kind> <id>: <text> (<evidence>)»;
                                                none — «health: no signals»; exit 0 always (a signal is information)
  health.py <project> --task KEY --write      — also writes them: `result.md` section «Signals» replaced (none — removed);
                                                each `broken` signal of the task (not log-unreviewed, log-framework-open, guard-fail-open,
                                                checks-not-run — for the user) — a `rules-log.md` row, type `framework`,
                                                once per fingerprint (skills/jdi Phase 7, skills/jdi-fix Phase 5); no `result.md` —
                                                the line «result.md missing — Signals not written», exit as before

Kinds: `spend` — the task's spend out of line; `note` — information, nothing stopped working; `broken` — a framework part that did not do its job (a candidate for the
framework: a rules-log row, `skills/jdi/SKILL.md` Phase 7). With `--task` — that task's signals and the project's
`broken` and `note` ones; without — the project's: every task's `spend` of the metrics journal's last N tasks and the `broken` and `note` ones.

Spend (`.jdi/metrics.jsonl`, rows `kind: task` and `kind: agent` of the task):
- `over-median` — the task's tokens over OVER× the median of earlier tasks of its group (kind and size; ≥ MIN_PEERS of
  them);
- `relaunches` — `repeat` + `again` launches over RELAUNCH of all but `stopped`, at least MIN_LAUNCHES (`usage.py` launches);
- `orchestrator` — the orchestrator's tokens over ORCH of the task's;
- `agents-per-row` — developer agents over PER_ROW per `plan.md` row;
- `start` — the editing agents' tokens before their first edit over START of theirs (`start_tokens`);
- `model-not-picked` — a task since MODEL_SINCE_TS (every file of it newer) under a config with `pick` (or the runtime
  default, `tools/models/models.py`): a developer launch whose plan rows (`rows`, `row` of its metrics row) ran
  on a ladder model above both `models.py pick` for the row (computed, not written) and the row's last `pick`/escalation
  in `checks.jsonl` (no decision row of the row in a task where pick ran — unknown: the row's files may not have existed
  at launch, an older pick wrote nothing then — no signal); or, launches without row ids (a task with `plan.md`), every developer launch (≥ 2) on the ladder's
  top model while it has a cheaper one and no `pick` was ever written for the task;
- `architect-delta-many` — a task since MODEL_SINCE_TS: architect delta runs (`mode: delta` of the metrics rows —
  `usage.py` from the launch label) over DELTA_PER_STAGE in one plan stage (`plan.py` `stage_rows`; a run counts to the
  stage of the last developer launch before it, before any — the first; no stages — the task is one)
  (planning.md#delta).
Broken:
- `check-minutes` — the task's check journals hold runs with part seconds, its metrics row says 0 minutes;
- `context-ab-skipped` — a task since AB_SINCE_TS (every file of it newer; not a fix) with first developer launches in the metrics without `context`
  (no brief line «Context A/B»: `tools/context/ab.py arm` not run) beyond its rows on `rules: pack` models, while
  `context_pack` is not `off`;
- `code-ab-skipped` — a finished short or fix task (every file since AB_SINCE_TS, no `plan.md`) without `ab.json`
  (`ab.py code` not run) while `self_code` is not `off`;
- `delta-open` — a finished task's `delta.md` lines not closed (`— done`, deferred, reverted; a list item `[x]`);
- `project-doc` — `tools/project/doc.py` check finds `AGENTS.md` problems after a finished task (`result.md` since the
  check was a Phase 7 step; once: the given task or the newest finished one);
- `checks-not-run` — the last NOT_RUN tasks' every check run with a part «did not run»;
- `guard-fail-open` — lines «stops not checked» in `.jdi/guard.log` dated in the last WEEK days and the stops still not
  checked on a harmless call now (`tools/guard/guard.py` `selftest`); checked now — kind `note` (past failures, e.g. a
  manifest invalid mid-edit), not `broken`;
- `log-unreviewed` — a finished task (`result.md`) with open rules-log rows older than WEEK days;
- `log-framework-open` — an unfinished task (no `result.md`) with open rules-log rows for the framework (type `framework`
  or a proposal «framework…») over STALE days old (the row's latest date; undated — the log file's last change);
- `spend-not-recorded` — a task with work (`plan.md`, `state.md` or `bug.md`), no resume mark, untouched for over a day,
  newer than the metrics journal's first row and under LOST_DAYS old (by its state files), no `kind: task` row of it there: its agents never reached the metrics —
  left without a result (`role-chain.md`, «Resume mark»: `session.py spend --outcome stopped`) or its rows lost (a
  parallel stage copy removed with them); recovered by `usage.py --task <key> --recover [--sessions-of <copy folder>]`.
A system-audit workspace (`system.yaml` at the root, module `audit` in `.jdi/modules.json`) writes no code and has no
project doc of its own: `context-ab-skipped`, `code-ab-skipped`, `project-doc` are not raised there (AUDIT_SKIP).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
for sub in ("journal", "resume", "lang", "modules"):
    sys.path.insert(0, str(DF / "tools" / sub))
sys.path.insert(0, str(DF / "tools" / "data"))
import journal  # noqa: E402
from jdi_logs import task_feedback  # noqa: E402
sys.path.insert(0, str(DF / "tools" / "metrics"))
from roles import role_key  # noqa: E402
from terms import en, forms  # noqa: E402 — tools/lang is on the path
from workdir import check_key, journal_text, task_dir, tasks_root  # noqa: E402 — tools/modules is on the path: the task
# folder, the one way into a committed journal
sys.path.insert(0, str(DF / "tools" / "plan"))
from plan import delta_open  # noqa: E402 — one reader of delta.md (tools/plan/plan.py)

OVER, MIN_PEERS = 2.0, 3
RELAUNCH, ORCH, PER_ROW, START = 0.5, 0.4, 1.5, 0.6
MIN_LAUNCHES = 4  # fewer launches — no relaunch share
NOT_RUN, WEEK = 3, 7
STALE = 14  # days an unfinished task's framework rules-log row may stay open
LAST = 5  # tasks of the project summary
STATE = ("plan.md", "state.md", "bug.md", "result.md")  # a task's own state files: their time is the task's
AB_SINCE_TS = datetime.fromisoformat("2026-11-17").timestamp()  # the context and code A/B rules: tasks
# with a file older than that did not have the steps
DOC_SINCE_TS = datetime.fromisoformat("2026-11-17").timestamp()  # the project doc check of Phase 7: earlier tasks — no
NO_ROW = ("log-unreviewed", "log-framework-open", "guard-fail-open", "checks-not-run")  # broken ones for the user, not a rules-log row
MODEL_SINCE_TS = datetime.fromisoformat("2026-11-17").timestamp()  # model-not-picked, architect-delta-many: tasks
# with an older file — before the runtime default and the delta row types
DELTA_PER_STAGE = 2
AUDIT_SKIP = ("context-ab-skipped", "code-ab-skipped", "project-doc")  # not for a system-audit workspace
LOST_DAYS = 30  # spend-not-recorded: older tasks — no longer named (transcripts may be gone, nothing to recover)


def num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def metrics(project: Path) -> list[dict]:
    """The metrics journal through its owner (`tools/metrics/metrics.py`)."""
    import metrics as mj  # noqa: PLC0415 — tools/metrics is on the path (roles)
    return mj.project_rows(project)


def spend(project: Path, key: str, rows: list[dict]) -> list[tuple[str, str, str]]:
    out = []
    tasks = [r for r in rows if r.get("kind") == "task"]
    me = next((r for r in reversed(tasks) if r.get("key") == key), None)
    agents = [r for r in rows if r.get("kind") == "agent" and r.get("key") == key]
    if me and num(me.get("tokens")):
        peers = [r["tokens"] for r in tasks if r is not me and r.get("group") == me.get("group") and num(r.get("tokens"))
                 and str(r.get("time", "")) < str(me.get("time", ""))]
        med = statistics.median(peers) if len(peers) >= MIN_PEERS else 0
        if med > 0 and me["tokens"] > OVER * med:
            out.append(("over-median", f"{me['tokens']:,} tokens — {me['tokens'] / med:.1f}× the median of "
                        f"{len(peers)} earlier «{me.get('group')}» tasks", "metrics journal"))
        la = me.get("launches") if isinstance(me.get("launches"), dict) else {}
        total = sum(v for k, v in la.items() if num(v) and k != "stopped")
        again = sum(la.get(k) for k in ("repeat", "again") if num(la.get(k)))
        if total >= MIN_LAUNCHES and again / total > RELAUNCH:
            out.append(("relaunches", f"{again} of {total} launches repeat a role (repeat {la.get('repeat', 0)}, again "
                        f"{la.get('again', 0)})", "metrics.jsonl launches"))
        orch = sum(r["tokens"] for r in agents if r.get("role") == "orchestrator" and num(r.get("tokens")))
        if me["tokens"] and orch / me["tokens"] > ORCH:
            out.append(("orchestrator", f"the orchestrator — {orch / me['tokens']:.0%} of the task's tokens", "metrics journal"))
    devs = [r for r in agents if role_key(r.get("role")) == "code"]
    plan = tasks_root(project) / key / "plan.md"
    if devs and plan.is_file():
        sys.path.insert(0, str(DF / "tools" / "plan"))
        import plan as planmd  # noqa: PLC0415
        n = len(planmd.parse(plan.read_text(encoding="utf-8", errors="replace")))
        if n and len(devs) / n > PER_ROW:
            out.append(("agents-per-row", f"{len(devs)} developer agents for {n} plan rows", "metrics.jsonl, plan.md"))
    started = [r for r in agents if num(r.get("start_tokens")) and num(r.get("tokens")) and r["tokens"]]
    if len(started) >= 3:
        share = sum(r["start_tokens"] for r in started) / sum(r["tokens"] for r in started)
        if share > START:
            out.append(("start", f"{share:.0%} of the editing agents' tokens went before their first edit ({len(started)} agents)",
                        "metrics.jsonl start_tokens"))
    if since_rules(project, key, MODEL_SINCE_TS):
        out += model_not_picked(project, key, agents) + delta_many(project, key, agents)
    return [("spend", i, f"{t} ({e})") for i, t, e in out]


def since_rules(project: Path, key: str, ts: float) -> bool:
    """Every file of the task folder is newer than `ts`: the task ran under the rule (an older file — an older task whose
    metrics row is measured late)."""
    files = [f for f in (tasks_root(project) / key).glob("*") if f.is_file()]
    return bool(files) and min(f.stat().st_mtime for f in files) >= ts


def model_not_picked(project: Path, key: str, agents: list[dict]) -> list[tuple[str, str, str]]:
    """Developer launches on a ladder model above what `models.py pick` gives — see the module docstring."""
    devs = [r for r in agents if role_key(r.get("role")) == "code" and isinstance(r.get("model"), str)]
    if not devs:
        return []
    sys.path.insert(0, str(DF / "tools" / "models"))
    import models as mm  # noqa: PLC0415 — the model config's owner: the runtime default, pick, the journal decisions
    try:
        m = mm.Models(project, runtime_default=True)
    except Exception:  # noqa: BLE001 — modules or config unreadable: nothing to compare with
        return []
    c = m.config or {}
    ladder = [x for x in (c.get("ladder") or []) if isinstance(x, str) and x != mm.HUMAN]
    if not c.get("pick") or c.get("mode") != "per-role" or len(ladder) < 2:
        return []

    def rank(model) -> int | None:
        """Ladder step of a model name or a recorded model id (`claude-opus-5-5`; several — the highest)."""
        best = None
        for part in str(model or "").lower().split(","):
            part = part.strip()
            for i, name in enumerate(ladder):
                cid = str((m.card(name) or {}).get("id") or "").lower()
                if part and (part == name.lower() or part == cid or name.lower() in part):
                    best = i if best is None else max(best, i)
        return best

    jr = mm.journal_rows(project, key)
    picked = [r for r in jr if r.get("mode") == mm.DECISION and r.get("role") == "code"]
    over, bare, memo = [], [], {}
    own = rank(m.model_of("code"))
    used = any(d.get("decision") == "pick" for d in picked)  # pick ran in this task
    for r in devs:
        k = rank(r["model"])
        if k is None:
            continue
        ids = [x for x in (r.get("rows") or ([r["row"]] if r.get("row") else [])) if isinstance(x, str)]
        if not ids:
            bare.append(k)
            continue
        allowed = -1
        for t in ids:
            if t not in memo:
                want = rank(mm.pick(project, key, "code", t, record=False)[0])
                dec = [d for d in picked if d.get("id") == t]
                if not dec and used and None not in (want, own) and want < own:
                    want = own  # unknown: pick ran, no row of T written (before «not checked» rows: new files at launch)
                memo[t] = max(x for x in (want, rank(dec[-1].get("model")) if dec else None, -1) if x is not None)
            allowed = max(allowed, memo[t])
        if 0 <= allowed < k:
            over.append(f"{', '.join(ids)} on {ladder[k]} (pick: {ladder[allowed]})")
    if over:
        return [("model-not-picked", f"{len(over)} developer launch(es) above the model `models.py pick` gives: "
                 f"{'; '.join(over[:3])}", "metrics.jsonl rows, checks.jsonl decisions")]
    top = len(ladder) - 1
    plan = (tasks_root(project) / key / "plan.md").is_file()  # no plan rows — pick gives the config's model
    if plan and len(bare) == len(devs) >= 2 and all(k == top for k in bare) and not any(d.get("decision") == "pick" for d in picked):
        return [("model-not-picked", f"all {len(bare)} developer launches on {ladder[top]}, the ladder's top "
                 f"({' → '.join(ladder)}), no `models.py pick` written — every row on the strongest model",
                 "metrics.jsonl models, checks.jsonl")]
    return []


def plan_stages(plan: Path) -> dict[str, str]:
    """{row id: stage} — `tools/plan/plan.py` `stage_rows` (the one stage parser); a row without a mark — ""."""
    if not plan.is_file():
        return {}
    sys.path.insert(0, str(DF / "tools" / "plan"))
    import plan as planmd  # noqa: PLC0415 — one reader of plan.md
    full = planmd.parse(plan.read_text(encoding="utf-8", errors="replace"), full=True)
    return {tid: st for st, rows in planmd.stage_rows(full).items() for tid, _, _ in rows}


def delta_many(project: Path, key: str, agents: list[dict]) -> list[tuple[str, str, str]]:
    """Architect delta runs over DELTA_PER_STAGE in a plan stage (planning.md#delta: `contract` at once, `sync` once a
    stage). A run belongs to the stage of the last developer launch before it (metrics rows — in launch order; its plan
    rows' stage); before any — the first stage; a plan without stages — one stage."""
    stage_of = plan_stages(tasks_root(project) / key / "plan.md")
    cur, count = None, {}
    for r in agents:
        role = role_key(r.get("role"))
        ids = [x for x in (r.get("rows") or ([r["row"]] if r.get("row") else [])) if isinstance(x, str)]
        if role == "code" and any(t in stage_of for t in ids):
            cur = next(stage_of[t] for t in reversed(ids) if t in stage_of)
        elif role == "architect" and r.get("mode") == "delta":
            count[cur] = count.get(cur, 0) + 1
    over = {k: n for k, n in count.items() if n > DELTA_PER_STAGE}
    if not over:
        return []
    where = ", ".join(f"{n} in stage {k}" if k else f"{n}" for k, n in over.items())
    return [("architect-delta-many", f"architect delta runs over {DELTA_PER_STAGE} a stage: {where} — doc sync with "
             "finished code belongs in one `sync` run per stage, a `contract` line at once (planning.md#delta)",
             "metrics.jsonl mode, plan.md stages")]


def ab_skipped(project: Path, key: str, rows: list[dict], me: dict | None) -> list[tuple[str, str]]:
    """The A/B steps a task skipped — only tasks after the rules existed (AB_SINCE_TS)."""
    sys.path.insert(0, str(DF / "tools" / "context"))
    import ab  # noqa: PLC0415 — the A/B's owner: modes, the code arm record, rules-pack models
    sys.path.insert(0, str(DF / "tools" / "metrics"))
    from stats import route_of  # noqa: PLC0415 — the task route from its artifacts
    out = []
    d = tasks_root(project) / key
    files =[f for f in d.glob("*") if f.is_file()]
    if not files or min(f.stat().st_mtime for f in files) < AB_SINCE_TS:  # a file untouched since before the rules — an
        return out                                                        # older task (its metrics row is measured late)
    plan, bug = (d / "plan.md").is_file(), (d / "bug.md").is_file()
    if me and not bug and ab.mode(project) != "off":
        bare = [r for r in rows if r.get("kind") == "agent" and r.get("key") == key and role_key(r.get("role")) == "code"
                and r.get("launch", "new") == "new" and not r.get("context")]
        if bare:
            if plan:
                sys.path.insert(0, str(DF / "tools" / "plan"))
                import plan as planmd  # noqa: PLC0415
                tids = [t[0] for t in planmd.parse((d / "plan.md").read_text(encoding="utf-8", errors="replace"))]
            else:
                tids = ["S"]
            packs = sum(ab.rules_pack(project, key, t) for t in tids)  # rules-pack models: their packs are not the A/B
            if len(bare) > packs:
                out.append(("context-ab-skipped", f"{len(bare) - packs} first developer launch(es) without the brief line "
                            f"«Context A/B» — ab.py arm not run (context_pack: {ab.mode(project)}); the A/B measure drifts "
                            "(metrics journal: no `context`)"))
    res = d / "result.md"
    if res.is_file() and not plan and (bug or route_of(project, d) == "short") \
            and not (d / ab.RECORD).is_file() and ab.mode(project, "self_code") != "off":
        out.append(("code-ab-skipped", f"a {'fix' if bug else 'short'} task finished without {ab.RECORD} — ab.py code not run "
                    f"(self_code: {ab.mode(project, 'self_code')}); the code A/B misses it"))
    return out


def doc_problems(project: Path) -> list[str]:
    """`AGENTS.md` findings through its owner (`tools/project/doc.py` check)."""
    sys.path.insert(0, str(DF / "tools" / "project"))
    import doc  # noqa: PLC0415
    try:
        return list(doc.check(project))
    except Exception:  # noqa: BLE001 — a failing check is not a health signal of the task
        return []


def audit_workspace(project: Path) -> bool:
    """A system-audit workspace: `system.yaml` at the root and module `audit` in the module list (`manifest.py`)."""
    if not (project / "system.yaml").is_file():
        return False
    import manifest  # noqa: PLC0415 — tools/modules is on the path; the module list's owner
    return any((r.get("name") if isinstance(r, dict) else r) == "audit" for r in manifest.list_rows(project))


def broken_task(project: Path, key: str, rows: list[dict], with_doc: bool = False) -> list[tuple[str, str, str]]:
    out = []
    d = tasks_root(project) / key
    sec =sum(p.get("sec") for r in journal.check_rows(d) for p in r.get("parts", []) if isinstance(p, dict) and num(p.get("sec")))
    me = next((r for r in reversed(rows) if r.get("kind") == "task" and r.get("key") == key), None)
    if me and sec > 60 and me.get("check_minutes") in (0, 0.0):
        out.append(("check-minutes", f"the task's check runs took {sec / 60:.0f} min, its metrics row says 0 (checks.jsonl, metrics.jsonl)"))
    out += ab_skipped(project, key, rows, me)
    if (d / "result.md").is_file():
        left = delta_open(d)
        if left:
            out.append(("delta-open", f"delta.md: {len(left)} line(s) not marked «— {en('plan.status.done')}» after the result "
                        f"({', '.join(left[:3])}) — the architect's delta run did not close them (planning.md#delta)"))
        probs = doc_problems(project) if with_doc and (d / "result.md").stat().st_mtime >= DOC_SINCE_TS else []
        if probs:
            out.append(("project-doc", f"{len(probs)} AGENTS.md finding(s) after the task — doc.py check <project>: "
                        f"{journal_text(project, probs[0], 120)}"))  # paths replaced, then cut: no head of a path
    skip = AUDIT_SKIP if audit_workspace(project) else ()
    return [("broken", i, t) for i, t in out if i not in skip]


def broken_project(project: Path) -> list[tuple[str, str, str, str]]:
    out = []
    tasks = sorted((d for d in tasks_root(project).glob("*") if d.is_dir()), key=lambda d: d.stat().st_mtime)
    recent = [d for d in tasks if journal.check_rows(d)][-NOT_RUN:]
    if len(recent) == NOT_RUN and all(
            all(any(p.get("missing") for p in r.get("parts", []) if isinstance(p, dict))
                for r in journal.check_rows(d) if r.get("parts")) and any(r.get("parts") for r in journal.check_rows(d))
            for d in recent):
        out.append(("checks-not-run", f"the last {NOT_RUN} tasks: every check run had a part that did not run "
                    f"({', '.join(d.name for d in recent)})", "project"))
    sys.path.insert(0, str(DF / "tools" / "guard"))
    from guard import log_path, selftest  # noqa: PLC0415 — the guard log's owner
    log, notes = log_path(project), []
    if log.is_file() and time.time() - log.stat().st_mtime < WEEK * 86400:
        since = time.strftime("%Y-%m-%d", time.gmtime(time.time() - WEEK * 86400))
        lines = [x for x in log.read_text(encoding="utf-8", errors="replace").splitlines() if "fail-open" in x and x[:10] >= since]
        now = selftest(project) if lines else []
        if now:
            out.append(("guard-fail-open", f"stops not checked now: {journal_text(project, now[-1], 160)} ({len(lines)} line(s) in .jdi/guard.log "
                        f"in {WEEK} days)", "project"))
        elif lines:
            notes.append(("note", "guard-fail-open", f"{len(lines)} line(s) «stops not checked» in .jdi/guard.log in {WEEK} "
                          f"days, the stops check now; the last: {journal_text(project, lines[-1])[-120:]}", "project"))
    rows = metrics(project)
    recorded = {r.get("key") for r in rows if r.get("kind") == "task"}
    first = min((str(r["time"]) for r in rows if r.get("time")), default=None)
    since = datetime.fromisoformat(first.replace("Z", "+00:00")).timestamp() if first else None
    try:
        import resume  # noqa: PLC0415
        marked = {journal.mark_key(str(e.get("task"))) for e in resume.load(project)}
    except Exception:  # noqa: BLE001 — no marks readable: none
        marked = set()
    for d in tasks:
        work = any((d / f).is_file() for f in STATE[:3])
        if not (work and since and d.name not in recorded and d.name not in marked):
            continue
        done = (d / "result.md").is_file()
        when = max((d / f).stat().st_mtime for f in STATE if (d / f).is_file())  # not a later review or MR file
        if when < since or not 86400 < time.time() - when < LOST_DAYS * 86400:
            continue
        out.append(("spend-not-recorded", f"{d.name}: " + (
            "finished, its spend is not in the metrics (rows lost?) — usage.py --project <project> --task "
            f"{d.name} --recover [--sessions-of <its stage copy folder>]" if done else
            "left without a result, its spend is not in the metrics — session.py spend <project> --task "
            f"{d.name} --outcome stopped"), d.name))
    for d in tasks:
        if (d / "result.md").is_file() and time.time() - (d / "result.md").stat().st_mtime > WEEK * 86400:
            n = journal.open_log_rows(d / "rules-log.md")
            if n:
                out.append(("log-unreviewed", f"{d.name}: {n} rules-log row(s) without the review for over {WEEK} days", d.name))
        elif not (d / "result.md").is_file():
            n = journal.stale_framework_rows(d / "rules-log.md", STALE)
            if n:
                out.append(("log-framework-open", f"{d.name}: {n} open rules-log row(s) for the framework older than {STALE} days — review it: "
                            "core/rules-evolution.md, «Review at the end of the task»", d.name))
    try:
        sys.path.insert(0, str(DF / "tools" / "backlog"))
        from refine import unrefined  # noqa: PLC0415 — the one reader of the refinement mark
        raw = unrefined(project)
    except Exception:  # noqa: BLE001 — a backlog that does not read is no signal
        raw = None
    if raw:
        since = "never refined" if raw[1] == "never" else f"not refined since {raw[1]}"
        notes.append(("note", "backlog-unrefined", f"backlog {since}: {raw[0]} new rows — backlog.py refine", "project"))
    return [("broken", i, t, subj) for i, t, subj in out] + notes


def recent(project: Path, sig: list[dict]) -> list[dict]:
    """Signals worth naming at a session start: the project's, and a task's when its metrics row is under WEEK days old
    (an old task's broken row is history — the start hook would repeat it every session)."""
    since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - WEEK * 86400))
    fresh = {r.get("key") for r in metrics(project) if r.get("kind") == "task" and str(r.get("time", "")) >= since}
    return [s for s in sig if s.get("task") is None or s["task"] in fresh]


def collect(project: Path, key: str | None = None) -> list[dict]:
    sys.path.insert(0, str(DF / "tools" / "map"))
    import map as projmap  # noqa: PLC0415 — one pass: the map checked once for every spend row (`map.batch`)
    with projmap.batch():
        return _collect(project, key)


def _collect(project: Path, key: str | None = None) -> list[dict]:
    rows = metrics(project)
    by_time = sorted((r for r in rows if r.get("kind") == "task" and r.get("key")), key=lambda r: str(r.get("time", "")))
    keys = [key] if key else list(dict.fromkeys(r["key"] for r in reversed(by_time)))[:LAST][::-1]  # the newest by time
    # (a recovered row is appended late but dated by its task)
    sig = []
    done = [k for k in keys if (tasks_root(project) / k / "result.md").is_file()]
    for k in keys:  # project-doc — once: the given task or the newest finished one
        sig += [signal(a, b, c, k, k) for a, b, c in spend(project, k, rows)
                + broken_task(project, k, rows, with_doc=bool(done) and k == done[-1])]
    sig += [signal(a, b, c, None, subj) for a, b, c, subj in broken_project(project)]
    return sig


def signal(kind: str, sid: str, text: str, task: str | None, subject: str) -> dict:
    """A signal: `level` — `alert` for a part that stopped working, `info` for spend and a note; `fingerprint` — stable while the same
    thing stays wrong (kind, id, the task or the folder; a project-wide one — the project), so a notifier names it once
    (AgentDeck: `tools/status/CHANGES.md`, «Notifications»)."""
    fp = hashlib.sha1(f"{kind}/{sid}/{subject}".encode()).hexdigest()[:12]
    return dict(kind=kind, id=sid, text=text, task=task, level="alert" if kind == "broken" else "info", fingerprint=fp)


def line(s: dict, task_mode: bool) -> str:
    return f"signal {s['kind']} {s['id']}: " + (f"{s['task']}: " if s["task"] and not task_mode else "") + s["text"]


def write(project: Path, key: str, sig: list[dict]) -> list[str]:
    """`--write`: the task's `result.md` section «Signals» replaced by the lines (none — the section removed); a `broken`
    signal of the task (except NO_ROW) — a `rules-log.md` row of type `framework` (`journal.append_log_row`), once per
    fingerprint. Returns the new row ids. Both files are committed: the signal lines — without machine paths
    (`workdir.journal_text`), the log cells — by `journal.append_log_row`."""
    d = task_dir(project, key)
    res = d / "result.md"
    if res.is_file():
        text = res.read_text(encoding="utf-8", errors="replace")
        heads = "|".join(re.escape(f) for f in forms("result.signals"))
        body = re.sub(rf"(?ims)^(?:{heads})[ \t]*\n.*?(?=^## |\Z)", "", text).rstrip("\n")
        if sig:
            body += f"\n\n{en('result.signals')}\n\n" + "\n".join(f"- {journal_text(project, line(s, True))}" for s in sig)
        if body + "\n" != text:
            res.write_text(body + "\n", encoding="utf-8")
    added = []
    for s in sig:
        mine = s["task"] == key or s["fingerprint"] == signal(s["kind"], s["id"], "", None, key)["fingerprint"]
        if s["kind"] != "broken" or s["id"] in NO_ROW or not mine:
            continue
        mark = f"health {s['fingerprint']}"
        rid = journal.append_log_row(d / "rules-log.md", [
            "framework", s["id"], f"{s['text']} ({mark})", "tools/health/health.py", "—", "health.py",
            f"framework: the part behind `{s['id']}` did not do its job — fix it for every project"], once=mark)
        if rid:
            added.append(rid)
    return added


def main() -> int:
    ap = argparse.ArgumentParser(description="Framework health of a project: spend out of line, parts that stopped working")
    ap.add_argument("project")
    ap.add_argument("--task", help="that task's signals and the project's `broken` and `note` ones")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write", action="store_true", help="with --task: the signals into result.md «Signals», the task's "
                    "broken ones — rules-log.md rows (once each)")
    a = ap.parse_args()
    if a.write and not a.task:
        ap.error("--write needs --task")
    project = Path(a.project).expanduser().resolve()
    if a.task:
        try:
            check_key(a.task)
        except ValueError as e:
            print(f"health.py: --task: {e}")
            return 2
    sig = collect(project, a.task)
    no_result = a.write and not (task_dir(project, a.task) / "result.md").is_file()
    added = write(project, a.task, sig) if a.write else []
    if a.write:
        try:
            task_feedback(project, a.task)
        except OSError as exc:
            print(f"JDI feedback: {type(exc).__name__}", file=sys.stderr)
    if a.json:
        print(json.dumps(sig, ensure_ascii=False, indent=1))
        return 0
    for s in sig:
        print(line(s, bool(a.task)))
    if not sig:
        print("health: no signals")
    if no_result:
        print("result.md missing — Signals not written")
    if a.write:
        print(f"written: {'' if no_result else 'result.md «Signals»; '}rules-log.md rows: {', '.join(added) or 'none new'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
