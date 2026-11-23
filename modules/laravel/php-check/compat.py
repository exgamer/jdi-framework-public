#!/usr/bin/env python3
"""Does a stand's vendor fit a project (`run.sh --project`): every package of the project's `require` and `require-dev`
(not `php`, `ext-*`, `lib-*`, `composer-*`) is installed in the stand and its version satisfies the constraint.

  docker exec <container> cat <stand>/vendor/composer/installed.json | compat.py <project>/composer.json

Constraints: `*`, exact, `^`, `~`, `X.Y.*`, `>=`/`>`/`<=`/`<`/`!=`, `,`/space (and), `||` (or); `dev-*`, an unparsed term or
a dev version installed — not judged (fits). Exit: 0 — fits, 1 — does not (reasons, one line), 2 — bad input.
"""
from __future__ import annotations

import json
import re
import sys

NUM = re.compile(r"^v?(\d+)(?:\.(\d+|\*))?(?:\.(\d+|\*))?(?:\.(\d+))?")


def ver(s: str):
    m = NUM.match(s.strip())
    if not m:
        return None, 0
    parts = [p for p in m.groups()[:3]]
    given = len([p for p in parts if p is not None and p != "*"])
    return tuple(int(p) if p and p != "*" else 0 for p in parts), given


def term_ok(t: str, have: tuple) -> bool:
    t = t.split("@")[0].strip()
    if not t or t == "*" or t.startswith("dev-"):
        return True
    op = re.match(r"^(\^|~|>=|<=|!=|>|<|==|=)?\s*(.+)$", t)
    sign, rest = op.group(1) or "", op.group(2)
    v, given = ver(rest)
    if v is None:
        return True
    if sign == "^":
        hi = (v[0] + 1, 0, 0) if v[0] or given == 1 else (0, v[1] + 1, 0) if v[1] or given == 2 else (0, 0, v[2] + 1)
        return v <= have < hi
    if sign == "~":
        hi = (v[0] + 1, 0, 0) if given <= 2 else (v[0], v[1] + 1, 0)
        return v <= have < hi
    if "*" in rest:
        hi = (v[0] + 1, 0, 0) if given == 1 else (v[0], v[1] + 1, 0)
        return v <= have < hi
    return {">=": have >= v, "<=": have <= v, ">": have > v, "<": have < v, "!=": have != v}.get(sign, have[:given] == v[:given])


def fits(constraint: str, version: str) -> bool:
    have, _ = ver(version)
    if have is None:  # dev-main and the like — not judged
        return True
    for alt in re.split(r"\s*\|\|?\s*", constraint.strip()):
        terms = [x for x in re.split(r"\s*,\s*|\s+", alt) if x]
        if all(term_ok(t, have) for t in terms):
            return True
    return False


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        project = json.loads(open(argv[0], encoding="utf-8").read())
        data = json.loads(sys.stdin.read())
    except (OSError, ValueError) as e:
        print(f"bad input: {e}")
        return 2
    installed = {p["name"].lower(): p.get("version", "") for p in (data.get("packages", []) if isinstance(data, dict) else data)}
    missing, wrong = [], []
    for sect in ("require", "require-dev"):
        for name, want in (project.get(sect) or {}).items():
            n = name.lower()
            if n == "php" or n.startswith(("ext-", "lib-", "composer-")):
                continue
            if n not in installed:
                missing.append(name)
            elif not fits(str(want), installed[n]):
                wrong.append(f"{name} {want} (stand: {installed[n]})")
    if missing or wrong:
        print("; ".join(x for x in (f"not in the stand: {', '.join(missing)}" if missing else "",
                                    f"version mismatch: {', '.join(wrong)}" if wrong else "") if x))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
