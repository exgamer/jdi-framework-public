#!/usr/bin/env python3
"""Translation keys equal across the locale files of a web client (`checklist.md#web-i18n`: a new key — in all project
locales) — nothing is written into the project.

    python3 {DF}/modules/frontend/lint/locales.py <project root> [--base REV]

- Locale files: JSON under a folder named `locales`, `locale`, `i18n`, `lang`, `langs`, `translations` or `messages`
  (any depth; not `node_modules`, builds, files git ignores): `<folder>/<locale>.json` (`en.json`, `pt-BR.json`) — one
  group per folder; `<folder>/<locale>/<name>.json` — one group per `<name>`. A group of two or more locales is compared.
- Keys — nested objects joined by `.`; i18next plural forms (`_zero`, `_one`, `_two`, `_few`, `_many`, `_other`) count as
  one key (languages have different forms). A finding (tag `i18n-missing-locale`, fails the run) — a key another locale of
  the group has: `file:1: key «a.b» missing — present in <file> (frontend checklist.md#web-i18n) (i18n-missing-locale)
  🪪 locales:missing-key`. A file that is not a JSON object — one line «not read», not a finding. YAML, `.ts`/`.js`
  locale files — the agent.
- `--base`: only groups with a changed or new file, and only keys missing now but not at the base (a new key, a new
  locale file); old gaps are not task findings.
Output — at most 40 finding lines, summary `locales: groups: N; findings: M`. Exit: 0 — no findings, 1 — findings.
Proof — `maintain/tools/check/lint-proof/locales.py`.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "lint"))
import greps  # noqa: E402  — file scope: tracked and new files, changed files against a base
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "modules"))
import workdir  # noqa: E402  — the task folder prefixes

FOLDERS = {"locales", "locale", "i18n", "lang", "langs", "translations", "messages"}
LOCALE = re.compile(r"^[a-z]{2,3}(?:[-_][A-Za-z0-9]{2,4})?$")
SKIP = ("node_modules/", "dist/", "build/", ".nuxt/", ".output/", ".next/", "coverage/", ".jdi/", *workdir.task_prefixes())
PLURAL = re.compile(r"_(?:zero|one|two|few|many|other)$")
LIMIT = 40


def groups(files: list[str]) -> dict:
    """{group id: {locale: path}} for groups of two or more locales."""
    out: dict = {}
    for f in files:
        p = Path(f)
        if p.suffix != ".json" or any(f.startswith(s) or f"/{s}" in f for s in SKIP):
            continue
        parts = p.parts
        if LOCALE.match(p.stem) and len(parts) > 1 and parts[-2] in FOLDERS:
            out.setdefault(str(p.parent), {})[p.stem] = f
        elif len(parts) > 2 and LOCALE.match(parts[-2]) and parts[-3] in FOLDERS:
            out.setdefault(str(Path(*parts[:-2]) / "*" / p.name), {})[parts[-2]] = f
    return {g: m for g, m in out.items() if len(m) > 1}


def keys(data, prefix="") -> set:
    if not isinstance(data, dict):
        return {PLURAL.sub("", prefix)} if prefix else set()
    out = set()
    for k, v in data.items():
        out |= keys(v, f"{prefix}.{k}" if prefix else str(k))
    return out


def parse(text: str | None):
    if text is None:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def missing(members: dict, read) -> tuple[dict, list]:
    """{(locale, key): locale that has it} and the paths not read."""
    sets, bad = {}, []
    for loc, path in members.items():
        data = parse(read(path))
        if data is None:
            bad.append(path)
            continue
        sets[loc] = keys(data)
    out = {}
    for loc, have in sets.items():
        for other, theirs in sets.items():
            for k in theirs - have:
                out.setdefault((loc, k), other)
    return out, bad


def main() -> int:
    ap = argparse.ArgumentParser(description="translation keys equal across locale files")
    ap.add_argument("project")
    ap.add_argument("--base")
    a = ap.parse_args()
    root = Path(a.project).resolve()
    found = groups(greps._all(root))
    if a.base:
        changed = set(greps.changed(root, ".", a.base))
        found = {g: m for g, m in found.items() if changed & set(m.values())}

    def now(path):
        try:
            return (root / path).read_text(encoding="utf-8")
        except OSError:
            return None

    def then(path):
        r = subprocess.run(["git", "show", f"{a.base}:./{path}"], cwd=root, capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None

    lines, notes = [], []
    for g in sorted(found):
        members = found[g]
        gaps, bad = missing(members, now)
        notes += [f"{p}: not read — not a JSON object" for p in bad]
        if a.base:
            old = {m: p for m, p in members.items() if then(p) is not None}
            gone, _ = missing(old, then)
            gaps = {k: v for k, v in gaps.items() if k not in gone}
        for (loc, key), other in sorted(gaps.items()):
            lines.append(f"{members[loc]}:1: key «{key}» missing — present in {members[other]} "
                         f"(frontend checklist.md#web-i18n) (i18n-missing-locale) 🪪 locales:missing-key")
    for line in (notes + lines)[:LIMIT]:
        print(line)
    if len(notes + lines) > LIMIT:
        print(f"… {len(notes + lines) - LIMIT} more")
    print(f"locales: groups: {len(found)}; findings: {len(lines)}")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
