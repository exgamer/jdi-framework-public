#!/usr/bin/env python3
"""Estimate of a task by similar finished ones — one line; records are never printed.

  estimate.py <project root> --kind K --size S [--stack X] [--route R]
  estimate.py <project root> --by-model [--kind K] [--size S] [--stack X] [--route R]
      — per model over similar tasks of the shared folder (all its lines with `mm`, this project's too): tasks, median
        thousand tokens per task, median USD per task (the card's `price` × the agents' cost in input-price units,
        `tools/usage/usage.py`; no price or no cost — "n/a"), attempts, failed share, escalations away — to decide on
        `models.py pick` (models.md): tokens of different models are not comparable, USD are

Similar — same kind and size: first the project's own task rows (`.jdi/metrics.jsonl`), fewer than 4 — plus the shared
folder (`tools/metrics/stats.py`; lines of this project from this machine — already in the journal — skipped) with the same
route (`--route`) and a common stack (`--stack`, `+`-joined; default — the project's own, `any` — no filter).
Output: `estimate: <min> min, <agents> agents, <tok> tok (similar: N, kind=… size=… stack=…)`; a range — p25–p75,
under 4 similar — min–max; under 3 — «rough» at the end; none — `estimate: no history (…)`. Exit code: 0.
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics  # noqa: E402 — the metrics journal's owner
import stats  # noqa: E402
from stats import num, rows  # noqa: E402

ENOUGH = 4  # similar rows for a p25–p75 range


def prices(project: Path) -> dict[str, float]:
    """{model: USD per 1M input tokens} — the cards' `price`: the project's config cards over the modules' slot
    `model.cards` (all modules: a model of the shared statistics may be missing from this project)."""
    sys.path.insert(0, str(stats.DF / "tools" / "models"))
    import models  # noqa: E402
    out: dict[str, float] = {}
    for m in models.manifests().values():
        cards = m.get("slots", {}).get(models.SLOT, {})
        for name, rel in (cards.items() if isinstance(cards, dict) else []):
            card, _ = models.load_json(m["_dir"] / rel)
            if isinstance(card, dict) and isinstance(card.get("price"), (int, float)):
                out[name] = card["price"]
    try:
        own = models.Models(project)
        out.update({n: c["price"] for n, (c, _) in own.cards.items()
                    if isinstance(c, dict) and isinstance(c.get("price"), (int, float))})
    except Exception:  # noqa: BLE001 — a broken config: the module cards only
        pass
    return out


def own(project: Path, kind: str, size: str) -> list[dict]:
    """Task rows of the project journal in the shared-line shape."""
    out = []
    for r in metrics.project_rows(project):
        if r.get("kind") == "task" and r.get("task_kind") == kind and r.get("size") == size:
            tok = num(r.get("tokens"))
            out.append({"min": num(r.get("minutes")), "a": num(r.get("agents")),
                        "tok": round(tok / 1000) if tok is not None else None})
    return out


def shared(project: Path, kind: str, size: str, stack: str, route: str | None) -> list[dict]:
    folder = stats.stats_dir(project)
    if not folder:
        return []
    want = set(stack.split("+")) if stack != "any" else None
    me = (project.name, stats.machine())
    return [r for r in rows(folder / stats.FILE)
            if r.get("k") == kind and r.get("s") == size and (r.get("p"), r.get("h")) != me
            and (not route or r.get("r") == route)
            and (want is None or want & set(str(r.get("st") or "").split("+")))]


def span(values: list) -> str:
    vs = sorted(v for v in values if v is not None)
    if not vs:
        return "?"
    if len(vs) >= ENOUGH:
        q = statistics.quantiles(vs, n=4, method="inclusive")
        lo, hi = q[0], q[2]
    else:
        lo, hi = vs[0], vs[-1]
    lo, hi = round(lo), round(hi)
    return str(lo) if lo == hi else f"{lo}–{hi}"


def estimate(project: Path, kind: str, size: str, stack: str | None, route: str | None) -> str:
    stack = stack or stats.stack(project)
    found = own(project, kind, size)
    if len(found) < ENOUGH:
        found += shared(project, kind, size, stack, route)
    what = f"kind={kind} size={size} stack={stack}" + (f" route={route}" if route else "")
    if not found:
        return f"estimate: no history ({what})"
    tok = span([r.get("tok") for r in found])
    line = (f"estimate: {span([r.get('min') for r in found])} min, {span([r.get('a') for r in found])} agents, "
            f"{tok}{'K' if tok != '?' else ''} tok (similar: {len(found)}, {what})")
    return line + (" — rough" if len(found) < 3 else "")


def by_model(project: Path, kind: str | None, size: str | None, stack: str | None, route: str | None) -> list[str]:
    folder = stats.stats_dir(project)
    if not folder:
        return ["by model: no shared statistics folder (install.sh --stats-dir)"]
    want = set((stack or stats.stack(project)).split("+")) if stack != "any" else None
    agg: dict[str, dict] = {}
    n = 0
    for r in rows(folder / stats.FILE):
        if not isinstance(r.get("mm"), dict) or (kind and r.get("k") != kind) or (size and r.get("s") != size) \
                or (route and r.get("r") != route) or (want is not None and not want & set(str(r.get("st") or "").split("+"))):
            continue
        n += 1
        for model, d in r["mm"].items():
            a = agg.setdefault(model, {"tasks": 0, "tok": [], "cost": [], "att": 0, "fail": 0, "esc": 0})
            a["tasks"] += 1
            a["tok"].append(num(d.get("tok")) or 0)
            if num(d.get("cost")) is not None:
                a["cost"].append(num(d.get("cost")))
            for f in ("att", "fail", "esc"):
                a[f] += int(num(d.get(f)) or 0)
    if not agg:
        return ["by model: no tasks with a per-model record yet"]
    out = [f"by model (similar tasks: {n})"]
    price = prices(project)
    for model, a in sorted(agg.items(), key=lambda x: -x[1]["tasks"]):
        fail = f"{round(100 * a['fail'] / a['att'])}%" if a["att"] else "—"
        # cost — thousands of input-price units (stats.per_model); USD = units × price / 1M
        usd = f"${statistics.median(a['cost']) * price[model] / 1000:.2f}" if a["cost"] and model in price else "n/a"
        out.append(f"  {model}: {a['tasks']} tasks, median {round(statistics.median(a['tok']))}K tok, {usd} per task, "
                   f"attempts {a['att']}, failed {fail}, escalations away {a['esc']}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--kind")
    ap.add_argument("--size")
    ap.add_argument("--by-model", action="store_true")
    ap.add_argument("--stack")
    ap.add_argument("--route")
    a = ap.parse_args()
    if a.by_model:
        print("\n".join(by_model(Path(a.project).expanduser().resolve(), a.kind, a.size, a.stack, a.route)))
        return 0
    if not (a.kind and a.size):
        ap.error("--kind and --size are required (or --by-model)")
    print(estimate(Path(a.project).expanduser().resolve(), a.kind, a.size, a.stack, a.route))
    return 0


if __name__ == "__main__":
    sys.exit(main())
