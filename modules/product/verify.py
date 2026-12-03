#!/usr/bin/env python3
"""Product forms check (slot `verify.commands` of module product; forms — slot `product.results`, `results/README.md`).

  verify.py <project root> <task key>

Checks every form file present in `{TASKS}/<key>/`; the form is the file name:
- prd.md — stories `### US-<n>: …` with acceptance list, priority Must/Should/Could/Won't, goal from «Goals»; unique ids;
  a goal has metric, baseline, target, window; sections Problem (`Evidence:`, `Why now:`), Guardrails, Out of scope,
  Analytics, UX (`Design:`), Non-functional, Assumptions & risks, Open questions — not empty
  (Russian headings and line prefixes are accepted too — tools/lang/terms.py);
- task.md (story) — required sections filled (missing → `task not ready: <sections>`): «As … I want … so that …»,
  criteria `given … when … then …` or `condition → result`, ≥1 `negative:`, Scope In/Out, dependency
  `— ready|not ready`, personal data yes/no, mockup link or `none: <reason>` and designer check yes/no, open question
  `to:` and `by:`; one story (one `US-<n>`), estimate ≤ `Max size` (2d), research not in Scope «In»;
- tech-task.md — Context (story or `none: <why>`, code, adjacent), What to do, Tester note, Done when, Dependencies
  (blocked by, blocks); a Contract present — its five lines; missing → `task not ready: <sections>`;
- bug-report.md — `Severity:` from the scale, Description, Environment (env, platform, version, role), Steps, Actual,
  Expected, Frequency (always|sometimes|once), Source, Attachments; missing → `bug report not ready: <sections>`;
- prd.md, task.md — a threshold (`≤ ≥ < >` number) is in the task's requirements.md, answers.md or spec.md, or the line
  says `(proposed)`, and its number is in «Open questions»;
- decomposition.md — epic header (Goal, Requirements: source and customer, Scope In/Out, Affected parts, Success criteria,
  Dependencies & integrations, Risks; missing → `epic not ready: <sections>`), result, criterion, size ≤ `Max size` (default 2d), kind `user` or `tech|research|refactor: <reason>`,
  research/refactor not inside another task, dependencies exist, no cycles;
- estimate.md — `Estimated by:`, columns, value from `Scale` (default S, M, L, XL), largest or above → split;
- prioritization.md — MoSCoW, `tech` with `why`, sum of Must ≤ `Capacity` when set;
- release-notes.md — status done, dependencies done in this release or `(released)`, user change, Config/Migrations/Rollback;
- status.md — Done/Next/Blockers/Deviations, blocker with owner and due;
- meeting.md — Decisions/Tasks/Questions, task `— ready` or `— not ready: <missing>`, question with owner;
- roadmap.md — goal, period, dependencies exist, no cycles, stage not earlier than its dependency.
Exit: 0 — clean; 1 — findings `file:line: message`; 2 — no form file.
"""
import calendar
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from terms import en, forms, is_term, starts  # noqa: E402
import workdir  # noqa: E402 — the task folder

PRIORITIES = {"Must", "Should", "Could", "Won't"}


def after(line, key):
    """Value after the form of the line-prefix term `key` the line starts with, or None."""
    return next((line[len(f):] for f in forms(key) if line.startswith(f)), None)


def check(lines, rel):
    errors, goals, stories, section, cur = [], {}, {}, "", None

    def close():
        if cur is None:
            return
        i, sid, f = cur
        if "goal" not in f:
            errors.append(f"{rel}:{i}: {sid} — no «{en('prd.goal')}» line")
        if "priority" not in f:
            errors.append(f"{rel}:{i}: {sid} — no «{en('prd.priority')}» line")
        if f.get("criteria", 0) == 0:
            errors.append(f"{rel}:{i}: {sid} — no acceptance criteria list under «{en('prd.criteria')}»")

    in_criteria = False
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            close()
            cur, section = None, line[3:].strip()
            continue
        m = re.match(r"###\s+(US-\d+)\s*:", line)
        if m:
            close()
            sid = m.group(1)
            if sid in stories:
                errors.append(f"{rel}:{i}: ID {sid} repeats (first — line {stories[sid]})")
            stories.setdefault(sid, i)
            cur, in_criteria = (i, sid, {}), False
            continue
        m = re.match(r"-\s+(G\d+)\s*:", line)
        if is_term(section, "prd.section.goals") and m:
            if m.group(1) in goals:
                errors.append(f"{rel}:{i}: ID {m.group(1)} repeats (first — line {goals[m.group(1)]})")
            goals.setdefault(m.group(1), i)
            continue
        if cur is None:
            continue
        f = cur[2]
        goal, prio = after(line, "prd.goal"), after(line, "prd.priority")
        if goal is not None:
            f["goal"] = (i, [g.strip() for g in goal.split(",") if g.strip()])
        elif prio is not None:
            f["priority"] = 1
            p = prio.strip()
            if p not in PRIORITIES:
                errors.append(f"{rel}:{i}: {cur[1]} — priority «{p}» not from {', '.join(sorted(PRIORITIES))}")
        elif after(line, "prd.criteria") is not None:
            in_criteria = True
        elif in_criteria and re.match(r"\s*-\s+\S", line):
            f["criteria"] = f.get("criteria", 0) + 1
        elif in_criteria and line.strip():
            in_criteria = False
    close()
    if not stories:
        errors.append(f"{rel}:1: no stories (`### US-<n>: …`)")
    return errors, goals


# ---------- common ----------

NONE = ("none", "—", "-", "")
SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*([dh])", re.I)
DEP_SPLIT = re.compile(r"\s*,\s*")
FINISH = re.compile(r"\s*\(finish\)$")  # roadmap: stage starts only after the dependency ends


def sections(lines):
    """{name lower without «(optional)»: (heading line, [(line no, text)] non-empty)}."""
    out, cur = {}, None
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            name = re.sub(r"\(optional\)", "", line[3:]).strip().lower()
            cur = out.setdefault(name, (i, []))
        elif line.startswith("# "):
            cur = None
        elif cur is not None and line.strip():
            cur[1].append((i, line.strip()))
    return out


def items(content):
    return [(i, re.sub(r"^(?:[-*]|\d+\.)\s+", "", t)) for i, t in content if re.match(r"(?:[-*]|\d+\.)\s+\S", t)]


def field(lines, name):
    """(line no, value) of `Name: value` before the first section or table, or None."""
    for i, line in enumerate(lines, 1):
        if line.startswith(("## ", "|")):
            return None
        if line.lower().startswith(name.lower() + ":"):
            return i, line.split(":", 1)[1].strip()
    return None


def tables(lines):
    """[(head line, head cells lower, [(line no, cells)])]."""
    out, cur = [], None
    for i, line in enumerate(lines, 1):
        if not line.startswith("|"):
            cur = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cur is None:
            cur = (i, [c.lower() for c in cells], [])
            out.append(cur)
        elif not re.fullmatch(r"[\s|:-]+", line):
            cur[2].append((i, cells))
    return out


def table(lines, rel, cols, errors):
    """Rows as [(line no, {col: cell})] of the first table that has all cols; finding if none."""
    for i, head, rows in tables(lines):
        if all(c in head for c in cols):
            out = []
            for n, cells in rows:
                if len(cells) < len(head):
                    errors.append(f"{rel}:{n}: {len(cells)} cells, header has {len(head)}")
                    continue
                out.append((n, {h: cells[k] for k, h in enumerate(head)}))
            return out
    errors.append(f"{rel}:1: no table with columns {', '.join(cols)}")
    return []


def days(cell):
    m = SIZE.fullmatch(cell.strip())
    if not m:
        return None
    return float(m.group(1)) / (8 if m.group(2).lower() == "h" else 1)


def dep_ids(cell):
    cell = cell.strip()
    return [] if cell in NONE else [FINISH.sub("", d) for d in DEP_SPLIT.split(cell) if d]


def check_deps(rows, key, rel, errors, allow=lambda d: False):
    """Dependencies exist and have no cycles; returns {id: [deps]}."""
    ids = {r[key].strip(): n for n, r in rows}
    graph = {}
    for n, r in rows:
        deps = dep_ids(r["depends on"])
        graph[r[key].strip()] = [d for d in deps if d in ids]
        errors += [f"{rel}:{n}: dependency {d} — not in the table" for d in deps if d not in ids and not allow(d)]
    state = {}

    def visit(v, path):
        if state.get(v) == 1:
            errors.append(f"{rel}:{ids[v]}: dependency cycle: {' → '.join(path[path.index(v):] + [v])}")
            return
        if state.get(v) == 2:
            return
        state[v] = 1
        for d in graph.get(v, []):
            visit(d, path + [v])
        state[v] = 2
    for v in graph:
        visit(v, [])
    return graph


def period(cell):
    """(start, end) of `YYYY-MM`, `YYYY-MM-DD`, `YYYY-Qn`, `<a>..<b>` or None."""
    cell = cell.strip()
    if ".." in cell:
        a, b = (period(x) for x in cell.split("..", 1))
        return (a[0], b[1]) if a and b and a[0] <= b[1] else None
    try:
        m = re.fullmatch(r"(\d{4})-Q([1-4])", cell)
        if m:
            y, q = int(m.group(1)), int(m.group(2))
            return datetime.date(y, 3 * q - 2, 1), datetime.date(y, 3 * q, calendar.monthrange(y, 3 * q)[1])
        m = re.fullmatch(r"(\d{4})-(\d{2})(?:-(\d{2}))?", cell)
        if m:
            y, mo = int(m.group(1)), int(m.group(2))
            if m.group(3):
                d = datetime.date(y, mo, int(m.group(3)))
                return d, d
            return datetime.date(y, mo, 1), datetime.date(y, mo, calendar.monthrange(y, mo)[1])
    except ValueError:
        return None
    return None


def need_sections(secs, names, rel, errors):
    for s in names:
        if s not in secs or not secs[s][1]:
            errors.append(f"{rel}:{secs[s][0] if s in secs else 1}: section «{s}» missing or empty (`- none` if nothing)")


# ---------- forms ----------

PRD_SECTIONS = ("prd.section.problem", "prd.section.guardrails", "prd.section.out", "prd.section.analytics",
                "prd.section.ux", "prd.section.nfr", "prd.section.risks", "prd.section.questions")
GOAL_PARTS = ("prd.metric", "prd.baseline", "prd.target", "prd.window")


def check_prd_sections(lines, rel):
    """Required PRD sections not empty; Problem has Evidence/Why now, UX has Design; goal lines have their parts."""
    errors, secs = [], {}
    for name, (i, content) in sections(lines).items():
        key = next((k for k in PRD_SECTIONS if starts(name, k)), None)
        if key:
            secs[key] = (i, content)
    for k in PRD_SECTIONS:
        if k not in secs or not secs[k][1]:
            errors.append(f"{rel}:{secs[k][0] if k in secs else 1}: section «{en(k)}» missing or empty (`- none` if nothing)")
    for k, lab in (("prd.section.problem", "prd.evidence"), ("prd.section.problem", "prd.why_now"), ("prd.section.ux", "prd.design")):
        if k in secs and secs[k][1] and not any((after(t, lab) or "").strip() for _, t in secs[k][1]):
            errors.append(f"{rel}:{secs[k][0]}: «{en(k)}» without a filled line «{en(lab)}»")
    section = ""
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            section = line[3:].strip()
        elif is_term(section, "prd.section.goals") and re.match(r"-\s+G\d+\s*:", line):
            low = line.lower()
            miss = [en(k) for k in GOAL_PARTS if not any(f.lower() in low for f in forms(k))]
            if miss:
                errors.append(f"{rel}:{i}: goal without {', '.join(miss)} (baseline unknown — «unknown: how to measure»)")
    return errors


THRESHOLD = re.compile(r"[≤≥<>]=?\s*(\d+(?:[.,]\d+)?)")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def check_thresholds(lines, rel, task):
    """A threshold not from requirements.md, answers.md, spec.md — the line says «(proposed)»."""
    spec = "\n".join((task / f).read_text(encoding="utf-8") for f in ("requirements.md", "answers.md", "spec.md")
                     if (task / f).is_file())
    if not spec:
        return []
    known = {n.replace(",", ".") for n in NUMBER.findall(re.sub(r"(?<=\d)[  ](?=\d{3})", "", spec))}
    errors, fence, section, questions, proposed = [], False, "", "", []
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            section = line[3:].strip()
        elif is_term(section, "prd.section.questions"):
            questions += line + "\n"
        if line.lstrip().startswith("```"):
            fence = not fence
        if fence:
            continue
        if any(f in line for f in forms("prd.proposed")):
            proposed += [(i, n) for n in THRESHOLD.findall(line)]
            continue
        for n in THRESHOLD.findall(line):
            if n.replace(",", ".") not in known:
                errors.append(f"{rel}:{i}: threshold {n} — not in requirements/answers/spec: «{en('prd.proposed')}» "
                              f"and a question in «{en('prd.section.questions')}»")
    errors += [f"{rel}:{i}: proposed threshold {n} has no question in «{en('prd.section.questions')}»"
               for i, n in proposed if not re.search(rf"(?<![\d.,]){re.escape(n)}(?![\d])", questions)]
    return errors


def check_prd(lines, rel):
    errors, goals = check(lines, rel)
    errors += check_prd_sections(lines, rel)
    for i, line in enumerate(lines, 1):  # story goals — after all goals are collected
        goal = after(line, "prd.goal")
        if goal is not None:
            ids = [g.strip() for g in goal.split(",") if g.strip()]
            if not ids:
                errors.append(f"{rel}:{i}: «{en('prd.goal')}» is empty — story without a goal")
            errors += [f"{rel}:{i}: goal {g} not from section «{en('prd.section.goals')}»" for g in ids if g not in goals]
    return errors


TASK_REQUIRED = ("context", "requirements", "acceptance criteria", "scenario", "business rules", "roles & data", "mockups",
                 "scope", "dependencies", "assumptions", "risks & unknowns", "open questions", "ready for refinement")
STORY = re.compile(r"^As .+, I want .+, so that .+", re.I)
GWT = re.compile(r"\bgiven\b.+\bwhen\b.+\bthen\b", re.I)


def labels(secs, name):
    """{label lower: value} of `Label: value` lines of a section."""
    return {t.split(":", 1)[0].strip().lower(): t.split(":", 1)[1].strip() for _, t in secs.get(name, (0, []))[1] if ":" in t}


def none_reason(v):
    """`none` without a reason after it."""
    return re.fullmatch(r"none\s*:?\s*", v.strip(), re.I) is not None


def check_task(lines, rel):
    errors, missing, secs = [], [], sections(lines)
    for s in TASK_REQUIRED:
        if s not in secs or not secs[s][1]:
            missing.append(s)
    if "context" in secs:
        text = labels(secs, "context")
        if not any(STORY.match(t) for _, t in secs["context"][1]):
            missing.append("context (As <role>, I want <action>, so that <value>)")
        missing += [f"context ({k})" for k in ("why", "what changes") if not text.get(k)]
    if "roles & data" in secs:
        text = labels(secs, "roles & data")
        missing += [f"roles & data ({k})" for k in ("who may", "external systems") if not text.get(k)]
        if text.get("personal or payment data", "").lower() not in ("yes", "no"):
            missing.append("roles & data (personal or payment data: yes | no)")
    if "mockups" in secs:
        text = labels(secs, "mockups")
        if not text.get("mockup") or none_reason(text["mockup"]):
            missing.append("mockups (mockup: <link> | none: <reason>)")
        if not text.get("mockup", "").lower().startswith("none") and text.get("checked by a designer", "").lower() not in ("yes", "no"):
            missing.append("mockups (checked by a designer: yes | no)")
    for i, t in items(secs.get("open questions", (0, []))[1]):
        if t.lower() not in NONE and not re.search(r"to:\s*\S.*by:\s*\S", t, re.I):
            errors.append(f"{rel}:{i}: open question without «to: <whom>, by: <date>»")
    if "scope" in secs:
        text = {t.split(":", 1)[0].lower(): t.split(":", 1)[1].strip() for _, t in secs["scope"][1] if ":" in t}
        missing += [f"scope ({k})" for k in ("in", "out") if text.get(k, "").lower() in NONE]
    ac = items(secs.get("acceptance criteria", (0, []))[1])
    errors += [f"{rel}:{i}: criterion without «given … when … then …» or «condition → result»" for i, t in ac
               if "→" not in t and not GWT.search(t)]
    if ac and not any(t.lower().startswith("negative:") for _, t in ac):
        missing.append("acceptance criteria (negative)")
    for i, t in items(secs.get("dependencies", (0, []))[1]):
        if t.lower() not in NONE and not re.search(r"—\s*(ready|not ready)\s*$", t, re.I):
            errors.append(f"{rel}:{i}: dependency without status «— ready | not ready» at the end of the line")
    for i, t in secs.get("scope", (0, []))[1]:
        if t.lower().startswith("in:") and re.search(r"\b(research|investigat|spike)", t, re.I):
            errors.append(f"{rel}:{i}: research inside the task — a separate task, here in «Dependencies» `— not ready`")
    stories = sorted(set(re.findall(r"\bUS-\d+\b", "\n".join(lines))))
    if len(stories) > 1:
        errors.append(f"{rel}:1: {len(stories)} stories ({', '.join(stories)}) — one task, one story: split (decomposition.md)")
    f = field(lines, "Max size")
    limit = (days(f[1]) if f else None) or 2.0
    for i, t in secs.get("estimate", (0, []))[1]:
        d = next((days(m.group(0)) for m in SIZE.finditer(t)), None)
        if d is not None and d > limit:
            errors.append(f"{rel}:{i}: estimate {d:g}d > max {limit:g}d — split (decomposition.md)")
    if missing:
        errors.insert(0, f"{rel}:1: task not ready: {', '.join(missing)}")
    return errors


TECH_REQUIRED = ("context", "what to do", "tester note", "done when", "dependencies")
CONTRACT = ("method and path", "parameters", "success", "errors", "permission")


def check_tech_task(lines, rel):
    errors, secs = [], sections(lines)
    missing = [s for s in TECH_REQUIRED if s not in secs or not secs[s][1]]
    if "context" in secs:
        text = labels(secs, "context")
        missing += [f"context ({k})" for k in ("story", "code", "adjacent") if not text.get(k)]
        if text.get("story") and none_reason(text["story"]):
            missing.append("context (story: none — <why the task is needed>)")
    if "contract" in secs:
        text = {re.sub(r"^[-*]\s+", "", k): v for k, v in labels(secs, "contract").items()}
        missing += [f"contract ({k})" for k in CONTRACT if not text.get(k)]
    if "dependencies" in secs:
        text = {re.sub(r"^[-*]\s+", "", k): v for k, v in labels(secs, "dependencies").items()}
        missing += [f"dependencies ({k})" for k in ("blocked by", "blocks") if not text.get(k)]
    if missing:
        errors.insert(0, f"{rel}:1: task not ready: {', '.join(missing)}")
    return errors


SEVERITIES = ("Blocker", "Critical", "Major", "Minor", "Trivial")
BUG_REQUIRED = ("description", "environment", "steps", "actual", "expected", "frequency", "source", "attachments")


def check_bug_report(lines, rel):
    errors, secs = [], sections(lines)
    missing = [s for s in BUG_REQUIRED if s not in secs or not secs[s][1]]
    sev = field(lines, "Severity")
    if not sev or sev[1] not in SEVERITIES:
        errors.append(f"{rel}:{sev[0] if sev else 1}: «Severity:» not from {', '.join(SEVERITIES)} (`results/bug-report.md#severity`)")
    if "environment" in secs:
        text = labels(secs, "environment")
        missing += [f"environment ({k})" for k in ("env", "platform", "version", "role") if not text.get(k)]
    freq = secs.get("frequency", (0, []))[1]
    if freq and freq[0][1].lower() not in ("always", "sometimes", "once"):
        errors.append(f"{rel}:{freq[0][0]}: frequency «{freq[0][1]}» — always, sometimes or once")
    if missing:
        errors.insert(0, f"{rel}:1: bug report not ready: {', '.join(missing)}")
    return errors


EPIC_REQUIRED = ("goal", "requirements", "scope", "affected parts", "success criteria", "dependencies & integrations", "risks")


def check_decomposition(lines, rel):
    errors, secs = [], sections(lines)
    missing = [s for s in EPIC_REQUIRED if s not in secs or not secs[s][1]]
    for s, keys in (("requirements", ("source", "customer")), ("scope", ("in", "out"))):
        if s in secs:
            text = labels(secs, s)
            missing += [f"{s} ({k})" for k in keys if text.get(k, "").lower() in NONE]
    if missing:
        errors.append(f"{rel}:1: epic not ready: {', '.join(missing)}")
    f = field(lines, "Max size")
    limit = days(f[1]) if f else 2.0
    if f and limit is None:
        errors.append(f"{rel}:{f[0]}: Max size «{f[1]}» — not <n>d or <n>h")
        limit = 2.0
    rows = table(lines, rel, ("id", "task", "result", "criterion", "size", "kind", "depends on"), errors)
    for n, r in rows:
        for c in ("result", "criterion"):
            if r[c].lower() in NONE:
                errors.append(f"{rel}:{n}: {r['id']} — no {c}")
        d = days(r["size"])
        if d is None:
            errors.append(f"{rel}:{n}: {r['id']} — size «{r['size']}» not <n>d or <n>h")
        elif d > limit:
            errors.append(f"{rel}:{n}: {r['id']} — size {r['size']} > max {limit:g}d: split")
        kind = r["kind"].strip()
        m = re.fullmatch(r"(tech|research|refactor)\s*:\s*(\S.*)", kind, re.I)
        if kind.lower() != "user" and not m:
            errors.append(f"{rel}:{n}: {r['id']} — kind «{kind}»: user, or tech|research|refactor: <reason>")
        if (kind.lower() == "user" or (m and m.group(1).lower() == "tech")) \
                and re.search(r"\b(research|refactor)", r["task"], re.I):
            errors.append(f"{rel}:{n}: {r['id']} — research/refactor inside a task: make it a separate task")
    check_deps(rows, "id", rel, errors)
    return errors


DEFAULT_SCALE = ["S", "M", "L", "XL"]


def check_estimate(lines, rel):
    errors = []
    by = field(lines, "Estimated by")
    if not by or by[1].lower() not in ("model (proposal)", "team"):
        errors.append(f"{rel}:{by[0] if by else 1}: «Estimated by: model (proposal) | team» — the team estimates, the model proposes")
    f = field(lines, "Scale")
    scale = [s.strip() for s in f[1].split(",") if s.strip()] if f else DEFAULT_SCALE
    nums = [float(s) for s in scale if re.fullmatch(r"\d+(?:\.\d+)?", s)]
    for n, r in table(lines, rel, ("task", "estimate", "unknowns", "assumptions", "risk"), errors):
        v = r["estimate"].strip()
        if v == scale[-1] or (re.fullmatch(r"\d+(?:\.\d+)?", v) and nums and float(v) > max(nums)):
            errors.append(f"{rel}:{n}: «{r['task']}» — estimate {v} is the largest of the scale or above: split")
        elif v not in scale:
            errors.append(f"{rel}:{n}: «{r['task']}» — estimate «{v}» not from scale {', '.join(scale)}")
        errors += [f"{rel}:{n}: «{r['task']}» — empty «{c}» (none if nothing)" for c in ("unknowns", "assumptions", "risk")
                   if not r[c].strip()]
    return errors


def check_prioritization(lines, rel):
    errors, must = [], 0.0
    for n, r in table(lines, rel, ("task", "priority", "size", "kind", "why"), errors):
        p = r["priority"].strip()
        if p not in PRIORITIES:
            errors.append(f"{rel}:{n}: «{r['task']}» — priority «{p}» not from {', '.join(sorted(PRIORITIES))}")
        d = days(r["size"])
        if d is None:
            errors.append(f"{rel}:{n}: «{r['task']}» — size «{r['size']}» not <n>d or <n>h")
        elif p == "Must":
            must += d
        if r["kind"].strip().lower() == "tech" and r["why"].strip().lower() in NONE:
            errors.append(f"{rel}:{n}: «{r['task']}» — tech task without «why» (risk removed)")
    f = field(lines, "Capacity")
    if f:
        cap = days(f[1])
        if cap is None:
            errors.append(f"{rel}:{f[0]}: Capacity «{f[1]}» — not <n>d or <n>h")
        elif must > cap:
            errors.append(f"{rel}:{f[0]}: Must {must:g}d > capacity {cap:g}d")
    return errors


def check_release(lines, rel):
    errors = []
    rows = table(lines, rel, ("task", "status", "depends on", "user change"), errors)
    for n, r in rows:
        if r["status"].strip().lower() != "done":
            errors.append(f"{rel}:{n}: {r['task']} — status «{r['status']}», only done tasks in release")
        if r["user change"].strip().lower() in NONE:
            errors.append(f"{rel}:{n}: {r['task']} — no user change")
    check_deps(rows, "task", rel, errors, allow=lambda d: d.endswith("(released)"))
    done = {r["task"].strip() for _, r in rows if r["status"].strip().lower() == "done"}
    errors += [f"{rel}:{n}: {r['task']} — depends on {d}, not done" for n, r in rows for d in dep_ids(r["depends on"])
               if d in {x["task"].strip() for _, x in rows} and d not in done]
    need_sections(sections(lines), ("config", "migrations", "rollback"), rel, errors)
    return errors


def check_status(lines, rel):
    errors, secs = [], sections(lines)
    need_sections(secs, ("done", "next", "blockers", "deviations"), rel, errors)
    for i, t in items(secs.get("blockers", (0, []))[1]):
        if t.lower() not in NONE and not re.search(r"owner:\s*\S.*due:\s*\d{4}-\d{2}-\d{2}", t, re.I):
            errors.append(f"{rel}:{i}: blocker without «owner: <name>, due: YYYY-MM-DD»")
    return errors


def check_meeting(lines, rel):
    errors, secs = [], sections(lines)
    need_sections(secs, ("decisions", "tasks", "questions"), rel, errors)
    for i, t in items(secs.get("tasks", (0, []))[1]):
        if t.lower() not in NONE and not re.search(r"—\s*(ready|not ready:\s*\S.*)$", t, re.I):
            errors.append(f"{rel}:{i}: task without «— ready» or «— not ready: <what is missing>»")
    for i, t in items(secs.get("questions", (0, []))[1]):
        if t.lower() not in NONE and not re.search(r"owner:\s*\S", t, re.I):
            errors.append(f"{rel}:{i}: question without «owner: <name>»")
    return errors


def check_roadmap(lines, rel):
    errors = []
    rows = table(lines, rel, ("stage", "goal", "period", "depends on"), errors)
    spans = {}
    for n, r in rows:
        if r["goal"].strip().lower() in NONE:
            errors.append(f"{rel}:{n}: {r['stage']} — no goal")
        p = period(r["period"])
        if p is None:
            errors.append(f"{rel}:{n}: {r['stage']} — period «{r['period']}»: YYYY-MM, YYYY-MM-DD, YYYY-Qn or a..b")
        spans[r["stage"].strip()] = p
    check_deps(rows, "stage", rel, errors)
    for n, r in rows:
        me = spans.get(r["stage"].strip())
        for raw in ([] if r["depends on"].strip() in NONE else DEP_SPLIT.split(r["depends on"].strip())):
            d, finish = FINISH.sub("", raw), bool(FINISH.search(raw))
            dep = spans.get(d)
            if me and dep and finish and me[0] <= dep[1]:
                errors.append(f"{rel}:{n}: {r['stage']} ({r['period']}) — starts before {d} finishes")
            elif me and dep and (me[0] < dep[0] or me[1] < dep[1]):
                errors.append(f"{rel}:{n}: {r['stage']} ({r['period']}) — earlier than its dependency {d}")
    return errors


FORMS = {"prd.md": check_prd, "task.md": check_task, "tech-task.md": check_tech_task, "bug-report.md": check_bug_report,
         "decomposition.md": check_decomposition,
         "estimate.md": check_estimate, "prioritization.md": check_prioritization, "release-notes.md": check_release,
         "status.md": check_status, "meeting.md": check_meeting, "roadmap.md": check_roadmap}


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    try:
        task = workdir.task_dir(Path(sys.argv[1]), sys.argv[2]).relative_to(Path(sys.argv[1])).as_posix()
    except ValueError as e:
        print(f"verify.py: {e}")
        return 2
    found = [f for f in FORMS if (Path(sys.argv[1]) / task / f).is_file()]
    if not found:
        print(f"no form file in {task} ({', '.join(FORMS)}) — nothing to check")
        return 2
    errors = []
    for f in found:
        lines = (Path(sys.argv[1]) / task / f).read_text(encoding="utf-8").split("\n")
        errors += FORMS[f](lines, f"{task}/{f}")
        if f in ("prd.md", "task.md"):
            errors += check_thresholds(lines, f"{task}/{f}", Path(sys.argv[1]) / task)
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
