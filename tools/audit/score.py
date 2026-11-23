"""System audit scores and the tag axes (`approaches/process/system-audit.md`, «Result»); a library of `audit.py`.

Numbers — `score.json` next to this file, nowhere else. A finding's axis — by its tag, from the catalogs (one source):
- security — a row of a «Security tag catalog» section (`approaches/process/security.md#catalog`, `modules/*/security.md`);
- tests — a row of a finding tag catalog (`approaches/process/review-tags.md`, `modules/*/review-tags.md`) whose rule
  source names a testing rule (`testing.md`, slot topics `*-testing`), a catalog of a `test` module, or a tag with the
  word `test`/`tests`;
- performance — a catalog row that names performance (its tag, essence or rule source: `patterns/performance.md`, slot
  `patterns` (`performance`, `web-performance`, `mobile-performance`));
- quality — the rest, a tag in no catalog too.
Saturation — the k-th finding of one tag in a component counts × `repeat_decay`^(k−1), the score is 100 × e^(−lost/`scale`)
(a long list keeps the components apart instead of flattening all to 0); the «tests» axis — not above `tests_cap` of the
component's tests fact (none, not in CI, in CI).
Exposure — a [SECURITY] or security-axis penalty times `exposure` of the component's confirmed trust zone; each
component keeps the list of its penalties («how the score was formed»).
Edge tags (between services) — the tags of the direction checklist items `#between-services*` (`modules/*/checklist.md`).
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DF = HERE.parents[1]
sys.path.insert(0, str(DF / "tools" / "lang"))
from terms import rx  # noqa: E402

CONFIRMED = re.compile(r"(?i)\W*" + rx("report.conf.test", "report.conf.stand"))  # security-audit.md#confirm-by-test
ROW = re.compile(r"^\|\s*`([a-z0-9]+(?:-[a-z0-9]+)*)`\s*\|(.*)$")  # one-word tags too: `xss`, `csrf`
TAG = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`")
LEVEL = re.compile(r"\s*(\[(?:SECURITY|ERROR|WARNING|INFO)\])")
TESTS = re.compile(r"testing\b|(?:^|-)tests?(?:-|$)")


def conf() -> dict:
    return json.loads((HERE / "score.json").read_text(encoding="utf-8"))


def _rows(path: Path, section: str = "", row: re.Pattern = ROW) -> list[tuple[str, str]]:
    """(tag, the rest of the row) of a catalog; `section` — only rows under a `## ` heading starting with it."""
    out, inside = [], not section
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        if section and line.startswith("## "):
            inside = line.startswith("## " + section)
        m = row.match(line) if inside else None
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def _kind(module: Path) -> str:
    try:
        return json.loads((module / "module.json").read_text(encoding="utf-8")).get("kind", "")
    except (OSError, ValueError):
        return ""


def tag_axes(df: Path = DF) -> dict[str, str]:
    """{tag: axis} of every catalog tag; a tag not here — quality."""
    out: dict[str, str] = {}
    catalogs = [(df / "approaches/process/review-tags.md", "")]
    catalogs += [(p, _kind(p.parent)) for p in sorted(df.glob("modules/*/review-tags.md"))]
    for path, kind in catalogs:
        for tag, rest in _rows(path):
            if kind == "test" or TESTS.search(tag) or "testing" in rest:
                out[tag] = "tests"
            elif "performance" in (tag + rest).lower():
                out[tag] = "performance"
            else:
                out.setdefault(tag, "quality")
    for path in [df / "approaches/process/security.md"] + sorted(df.glob("modules/*/security.md")):
        for tag, _ in _rows(path, "Security tag catalog"):
            out[tag] = "security"
    return out


def tag_levels(df: Path = DF) -> dict[str, str]:
    """{tag: level} of every catalog tag — the «Level» column (the first cell after the tag)."""
    out: dict[str, str] = {}
    files = [(df / "approaches/process/review-tags.md", "")] + [(p, "") for p in sorted(df.glob("modules/*/review-tags.md"))]
    files += [(p, "Security tag catalog") for p in [df / "approaches/process/security.md"] + sorted(df.glob("modules/*/security.md"))]
    for path, section in files:
        for tag, rest in _rows(path, section):
            m = LEVEL.match(rest)
            if m:
                out.setdefault(tag, m.group(1))
    return out


def tag_level_sets(df: Path = DF) -> dict[str, list[str]]:
    """{tag: every level of its catalog row, in the cell's order} — a row with levels by condition («[WARNING] /
    [ERROR]») gives all of them, the first — the row's main level (`tag_levels`)."""
    out: dict[str, list[str]] = {}
    files = [(df / "approaches/process/review-tags.md", "")] + [(p, "") for p in sorted(df.glob("modules/*/review-tags.md"))]
    files += [(p, "Security tag catalog") for p in [df / "approaches/process/security.md"] + sorted(df.glob("modules/*/security.md"))]
    for path, section in files:
        for tag, rest in _rows(path, section):
            cell = rest.split("|")[0] if "|" in rest else rest
            got = list(dict.fromkeys(re.findall(r"\[(?:SECURITY|ERROR|WARNING|INFO)\]", cell)))
            if got and tag not in out:
                out[tag] = got
    return out


def pd_tags(df: Path = DF) -> set[str]:
    """Tags about personal data: a catalog tag (finding or security) whose name says so — `personal-data`, `pii`, `pdn`,
    `sensitive-data`; by the name, not the description (a description naming personal data as one case of a wider tag
    — pinning, push, logging volume — is not a personal data finding)."""
    files = [(df / "approaches/process/review-tags.md", "")] + [(p, "") for p in sorted(df.glob("modules/*/review-tags.md"))]
    files += [(p, "Security tag catalog") for p in [df / "approaches/process/security.md"] + sorted(df.glob("modules/*/security.md"))]
    return {tag for path, section in files for tag, _ in _rows(path, section)
            if re.search(r"(^|-)(personal-data|pii|pdn|sensitive-data)(-|$)", tag)}


def module_tags(name: str, df: Path = DF) -> set[str]:
    """The tags of one module's catalogs (`review-tags.md`, the «Security tag catalog» of `security.md`)."""
    m = df / "modules" / name
    return {tag for tag, _ in _rows(m / "review-tags.md")} | {tag for tag, _ in _rows(m / "security.md", "Security tag catalog")}


def edge_tags(df: Path = DF) -> set[str]:
    """Tags of the `#between-services*` checklist items: findings on the links between components."""
    out: set[str] = set()
    for path in sorted(df.glob("modules/*/checklist.md")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if 'id="between-services' in line:
                out |= set(TAG.findall(line))
    return out


def exposure(zone: str | None, c: dict) -> float:
    """The exposure multiplier of a component's trust zone (`score.json` `exposure`); no confirmed zone — the highest."""
    return float(c["exposure"].get(zone or "", c["exposure"]["unknown"]))


def penalty_why(f: dict, c: dict, axis: str = "", zone: str | None = None) -> tuple[float, list[str]]:
    """What an open finding takes from 100 and why: its level; a [SECURITY] not confirmed by a test or a run on the stand
    (`security-audit.md#confirm-by-test`) — the share `unconfirmed_security`; a [SECURITY] or security-axis finding — times
    the exposure of the component's zone. Not open — (0, [])."""
    if f.get("status", "open") != "open":
        return 0.0, []
    p, why = float(c["penalty"].get(f.get("level"), 0)), [f"{f.get('level')} {c['penalty'].get(f.get('level'), 0)}"]
    if f.get("level") == "[SECURITY]" and not CONFIRMED.match(str(f.get("confirmation", ""))):
        p *= c["unconfirmed_security"]
        why.append(f"unconfirmed ×{c['unconfirmed_security']}")
    if p and (f.get("level") == "[SECURITY]" or axis == "security"):
        k = exposure(zone, c)
        if k != 1:
            p *= k
            why.append(f"zone {zone} ×{k}")
    return round(p, 2), why


def penalty(f: dict, c: dict, axis: str = "", zone: str | None = None) -> float:
    return penalty_why(f, c, axis, zone)[0]


def letter(score: float | None, c: dict, security_open: bool = False) -> str:
    """The letter of a score; an open [SECURITY] — not better than `security_cap` (a zone or an unconfirmed status lowers
    its points, not its weight in the verdict)."""
    if score is None:
        return "—"
    got = next((name for name, low in c["letters"] if score >= low), c["letters"][-1][0])
    cap = c.get("security_cap")
    names = [n for n, _ in c["letters"]]
    return names[max(names.index(got), names.index(cap))] if security_open and cap in names else got


def _avg(pairs: list[tuple[float, float]]) -> float | None:
    total = sum(w for w, _ in pairs)
    return round(sum(w * s for w, s in pairs) / total, 1) if total else None


def curve(lost: float, c: dict) -> float:
    """A score from the lost points: 100 × e^(−lost/scale) — saturates, never flat 0."""
    return round(100 * math.exp(-max(0.0, lost) / float(c["scale"])), 1)


def scores(findings: list[dict], components: dict[str, str], c: dict | None = None,
           axes: dict[str, str] | None = None, zones: dict[str, str] | None = None,
           tests: dict[str, str] | None = None) -> dict:
    """{components: {id: {role, zone, exposure, weight, score, letter, capped_by, axes: {axis: score}, penalties: [{id,
    tag, level, file, line, axis, points, why}]}}, system: {score, letter, axes}, unassigned: open findings outside the
    components, outside: open findings of an `outside_owners` owner (no points, no cap)}; `capped_by` — ids of the open
    [SECURITY] that lowered the letter to `security_cap` (empty — the points gave it).
    `components` — {id: role}; `zones` — {id: confirmed trust zone}; `tests` — {id: none|not_in_ci|in_ci} (`tests_cap`)."""
    c = c or conf()
    axes = tag_axes() if axes is None else axes
    zones, tests = zones or {}, tests or {}
    repeat: dict = {}
    lost = {cid: {a: 0.0 for a in c["axes"]} for cid in components}
    sec_open: set = set()
    why: dict = {cid: [] for cid in components}
    unassigned = outside = 0
    sec_ids: dict = {cid: [] for cid in components}
    for f in sorted(findings, key=lambda f: -float(c["penalty"].get(f.get("level"), 0))):  # a repeat — the lighter one
        if f.get("status", "open") != "open":
            continue
        if f.get("owner") in c.get("outside_owners", []):
            outside += 1
            continue
        cid = f.get("component") or str(f.get("file", "")).partition("/")[0]
        if cid not in lost:
            unassigned += 1
            continue
        axis = axes.get(f.get("tag", ""), "quality")
        p, how = penalty_why(f, c, axis, zones.get(cid))
        k = repeat[(cid, f.get("tag", ""))] = repeat.get((cid, f.get("tag", "")), 0) + (1 if p else 0)
        if p and k > 1:
            d = float(c["repeat_decay"]) ** (k - 1)
            p = round(p * d, 2)
            how = how + [f"repeat {k} ×{round(d, 3)}"]
        lost[cid][axis] += p
        if p and f.get("level") == "[SECURITY]":
            sec_open.add(cid)
            sec_ids[cid].append(f.get("id", ""))
        if p:
            why[cid].append({"id": f.get("id", ""), "tag": f.get("tag", ""), "level": f.get("level", ""),
                             "file": f.get("file", ""), "line": f.get("line") or 0, "axis": axis, "points": p, "why": how})
    comps = {}
    for cid, role in components.items():
        per = {a: curve(v, c) for a, v in lost[cid].items()}
        fact = tests.get(cid, "unknown")
        cap = float(c["tests_cap"].get(fact, 100))
        if "tests" in per and per["tests"] > cap:
            per["tests"] = cap
        total = curve(sum(lost[cid].values()), c)
        weight = c["role_weight"].get(role or "unknown", c["role_weight"]["unknown"])
        comps[cid] = {"role": role or "unknown", "zone": zones.get(cid), "tests": fact, "exposure": exposure(zones.get(cid), c),
                      "weight": weight, "score": total, "letter": letter(total, c, cid in sec_open),
                      "capped_by": sec_ids[cid] if letter(total, c, cid in sec_open) != letter(total, c) else [], "axes": per,
                      "penalties": sorted(why[cid], key=lambda x: -x["points"])}
    system = _avg([(x["weight"], x["score"]) for x in comps.values()])
    sys_axes = {a: _avg([(x["weight"], x["axes"][a]) for x in comps.values()]) for a in c["axes"]}
    return {"components": comps, "system": {"score": system, "letter": letter(system, c, bool(sec_open)), "axes": sys_axes},
            "unassigned": unassigned, "outside": outside}
