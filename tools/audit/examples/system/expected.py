#!/usr/bin/env python3
"""Recall of an audit run on the reference system: which seeds of `expected-findings.json` the run found.

  expected.py <run> [--static]
      — `<run>` — a run folder of the workspace (`<out>/.../<key>/`, the one `audit.py` prints); findings — its merged
        `findings.jsonl` (no file yet — `map/` and `scan/` ones). A seed is found by an open finding with one of its
        `tags` in one of its `files`, or naming its `invariant`. `--static` — only the seeds the script phases find.
        Prints `recall: <found>/<expected>` and each missed seed.
Exit: 0 — every seed found; 1 — a seed missed; 2 — no findings in the run.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SEEDS = Path(__file__).resolve().parent / "expected-findings.json"


def rows(run: Path) -> list[dict]:
    files = [run / "findings.jsonl"] if (run / "findings.jsonl").is_file() else [run / "map" / "findings.jsonl",
                                                                                   run / "scan" / "findings.jsonl"]
    out = []
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines() if f.is_file() else []:
            try:
                v = json.loads(line)
            except ValueError:
                continue
            if isinstance(v, dict) and v.get("status", "open") == "open":
                out.append(v)
    return out


def found(seed: dict, findings: list[dict]) -> bool:
    return any((f.get("tag") in seed["tags"] and f.get("file") in seed["files"])
               or (seed.get("invariant") and f.get("invariant") == seed["invariant"]) for f in findings)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--static", action="store_true", help="only the seeds of the script phases")
    a = ap.parse_args()
    findings = rows(Path(a.run))
    if not findings:
        print(f"{a.run}: no findings", file=sys.stderr)
        return 2
    seeds = [s for s in json.loads(SEEDS.read_text(encoding="utf-8"))["seeds"] if not a.static or s["by"] == "static"]
    missed = [s for s in seeds if not found(s, findings)]
    print(f"recall: {len(seeds) - len(missed)}/{len(seeds)}")
    for s in missed:
        print(f"missed: {s['seed']} — {s['level']} {' | '.join(s['tags'])} in {', '.join(s['files'])} ({s['by']})")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
