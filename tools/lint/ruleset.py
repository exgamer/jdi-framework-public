"""Blocking analyzer rules ([SECURITY], [ERROR]) in a framework copy: `install.py sync` over an existing copy
(`--update`, a repeated install) compares the copy before and after and prints the new and tightened ones — the project
learns of the debt at the update, not in the middle of a task.

- `snapshot(root, modules)` — the rows of `lint/RULES.md` of the given modules (key — config rule and tags, not the module:
  a rule moved between modules is not new; module, source, «Catches exactly»; cells split like `lint.py` — by « | », a row
  of fewer than 7 cells skipped) and the tag levels — the first level of a catalog row (`approaches/process/review-tags.md`,
  `approaches/process/security.md`, modules' `review-tags.md` and `security.md`);
- `changes(old, new)` — blocking rules of `new`: absent in `old` («new»), not blocking there («raised»), or catching
  something else («changed» — a rewording too: look at it);
- `report(old, new, commands)` — bounded lines for the installer: the list (up to LIMIT), the debt commands — the `lint`
  slot command of the project's stack modules without `--base` (a stack without the slot — `lint.py <stack> <path>`),
  placeholders `<…>` left to fill; an old copy without rule tables in this format — one line «not compared».
No analyzer runs here.
"""
from __future__ import annotations

import re
from pathlib import Path

LIMIT = 12  # changed rules listed; the rest — «… N more»
TAG = re.compile(r"`([\w-]+)`")
CATALOG_ROW = re.compile(r"^\|\s*`([\w-]+)`\s*\|([^|]*)\|", re.M)
LEVEL = re.compile(r"\[([A-ZА-ЯЁ]+)\]")
# copies before the English catalogs kept Russian levels
RU = {"БЕЗОПАСНОСТЬ": "SECURITY", "ОШИБКА": "ERROR", "ВНИМАНИЕ": "WARNING", "ИНФО": "INFO"}
BLOCKING = ("SECURITY", "ERROR")


def _rows(text: str):
    """Cells of rule-table rows: the row right above a `|---` separator is the header (any language), rows after it."""
    lines = text.splitlines()
    inside = False
    for i, line in enumerate(lines):
        if not line.startswith("|"):
            inside = False
            continue
        if line.startswith("|---"):
            inside = True
            continue
        if inside and not (i + 1 < len(lines) and lines[i + 1].startswith("|---")):
            yield [c.strip() for c in line.strip().strip("|").split(" | ")]


def snapshot(root: Path, modules: list[str]) -> dict:
    rules, levels = {}, {}
    catalogs = [root / "approaches" / "process" / f for f in ("review-tags.md", "security.md")]
    catalogs += [root / "modules" / m / f for m in modules for f in ("review-tags.md", "security.md")]
    for f in catalogs:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for tag, cell in CATALOG_ROW.findall(text):
            first = LEVEL.search(cell)
            if first:
                levels[tag] = RU.get(first.group(1), first.group(1))
    for m in modules:
        try:
            text = (root / "modules" / m / "lint" / "RULES.md").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for cells in _rows(text):
            if len(cells) < 7:
                continue
            tags = TAG.findall(cells[1])
            if tags:
                rules[(cells[2], tuple(tags))] = {"module": m, "tags": tags, "source": cells[0], "catches": cells[3]}
    return {"rules": rules, "levels": levels}


def _blocking(rule: dict, levels: dict) -> bool:
    return any(levels.get(t) in BLOCKING for t in rule["tags"])


def changes(old: dict, new: dict) -> list[tuple[str, str, str, str]]:
    """[(kind, module, tag, source)] — kind: new, raised, changed."""
    out = []
    for key, r in sorted(new["rules"].items()):
        if not _blocking(r, new["levels"]):
            continue
        o = old["rules"].get(key)
        kind = "new" if o is None else "raised" if not _blocking(o, old["levels"]) else \
            "changed" if o["catches"] != r["catches"] else None
        if kind:
            out.append((kind, r["module"], ", ".join(r["tags"]), re.sub(r"\s*\(.*", "", r["source"])[:90]))
    return out


def debt_commands(allm: dict, modules: list[str], df: str = ".jdi/framework") -> list[str]:
    """Per stack — the `lint` slot command of the most specific project module with it (modules go general to specific),
    without `--base`; a stack with an engine (`lint.engine`) but no `lint` slot — `lint.py <stack> <path>`."""
    def ancestors(n, seen=None):
        seen = set() if seen is None else seen
        for r in allm.get(n, {}).get("requires", []) or []:
            if r not in seen:
                seen.add(r)
                ancestors(r, seen)
        return seen

    by_stack = {}
    for n in modules:
        slots = allm.get(n, {}).get("slots", {})
        if not any(allm.get(a, {}).get("slots", {}).get("lint.engine") for a in ancestors(n)):  # a stack engine, not a profile
            for key in (slots.get("lint.engine") or {}):
                by_stack.setdefault(key, f"python3 {df}/tools/lint/lint.py {key} <path>")
        for c in slots.get("lint", []) or []:
            m = re.search(r"lint\.py\s+(\w+)", c)
            if m:
                by_stack[m.group(1)] = re.sub(r"\s+--base\s+\S+", "", c).replace("{DF}", df).replace("<project root>", ".")
    return list(by_stack.values())


def report(old: dict, new: dict, commands: list[str]) -> list[str]:
    if not old["rules"] and new["rules"]:
        return ["analyzer: blocking rules not compared — the previous copy has no analyzer rule tables for these modules "
                "(another format or no analyzer before); "
                "a full analyzer run shows the debt: " + "; ".join(commands)]
    found = changes(old, new)
    if not found:
        return []
    word = {"new": "new    ", "raised": "raised ", "changed": "changed"}
    lines = [f"analyzer: [SECURITY]/[ERROR] rules new or tightened since the previous copy: {len(found)} — their findings "
             "in old code are debt, not the next task's («changed» — a rewording too: look at it)"]
    lines += [f"  {word[k]} {tag} ({m}): {src}" for k, m, tag, src in found[:LIMIT]]
    if len(found) > LIMIT:
        lines.append(f"  … {len(found) - LIMIT} more")
    lines += [f"  debt now: {c}" + (" (fill <…>)" if "<" in c else "") for c in commands]
    return lines
