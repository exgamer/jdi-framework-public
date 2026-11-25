"""System audit scores and the tag axes (`modules/audit/system-audit.md`, «Result»); a library of `audit.py`.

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
component's tests fact (none, not in CI, in CI), a measured coverage percent, and `tests_failed_cap` when its tests
failed; coverage not measured — `tests_by` says so (the report shows it).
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
sys.path.insert(0, str(DF / "tools" / "findings"))
from catalog import (LEVEL, ROW, TAG, TESTS, _kind, _rows, edge_tags, module_tags,  # noqa: E402,F401
                     pd_tags, tag_axes, tag_level_sets, tag_levels)

CONFIRMED = re.compile(r"(?i)\W*" + rx("report.conf.test", "report.conf.stand"))  # security-audit.md#confirm-by-test


def conf() -> dict:
    return json.loads((HERE / "score.json").read_text(encoding="utf-8"))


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
           tests: dict[str, str] | None = None, coverage: dict[str, dict] | None = None) -> dict:
    """{components: {id: {role, zone, exposure, weight, score, letter, capped_by, axes: {axis: score}, penalties: [{id,
    tag, level, file, line, axis, points, why}]}}, system: {score, letter, axes}, unassigned: open findings outside the
    components, outside: open findings of an `outside_owners` owner (no points, no cap)}; `capped_by` — ids of the open
    [SECURITY] that lowered the letter to `security_cap` (empty — the points gave it).
    `components` — {id: role}; `zones` — {id: confirmed trust zone}; `tests` — {id: none|not_in_ci|in_ci} (`tests_cap`);
    `coverage` — {id: {percent, failed}} of the measured ones (`audit.py coverage`): the tests axis not above the percent,
    nor `tests_failed_cap` with failed tests; `tests_by` — fact, coverage, failed or «coverage unknown»."""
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
        cap, by = float(c["tests_cap"].get(fact, 100)), "fact"
        cov = (coverage or {}).get(cid)
        if cov is None:
            by = "coverage unknown"
        else:
            if cov.get("percent") is not None and float(cov["percent"]) < cap:
                cap, by = float(cov["percent"]), "coverage"
            if cov.get("failed") and float(c.get("tests_failed_cap", 100)) < cap:
                cap, by = float(c["tests_failed_cap"]), "failed"
        if "tests" in per and per["tests"] > cap:
            per["tests"] = cap
        total = curve(sum(lost[cid].values()), c)
        weight = c["role_weight"].get(role or "unknown", c["role_weight"]["unknown"])
        comps[cid] = {"role": role or "unknown", "zone": zones.get(cid), "tests": fact, "tests_by": by, "exposure": exposure(zones.get(cid), c),
                      "weight": weight, "score": total, "letter": letter(total, c, cid in sec_open),
                      "capped_by": sec_ids[cid] if letter(total, c, cid in sec_open) != letter(total, c) else [], "axes": per,
                      "penalties": sorted(why[cid], key=lambda x: -x["points"])}
    system = _avg([(x["weight"], x["score"]) for x in comps.values()])
    sys_axes = {a: _avg([(x["weight"], x["axes"][a]) for x in comps.values()]) for a in c["axes"]}
    return {"components": comps, "system": {"score": system, "letter": letter(system, c, bool(sec_open)), "axes": sys_axes},
            "unassigned": unassigned, "outside": outside}
