#!/usr/bin/env python3
"""Review tag catalogs of the framework: tag → level, axis, module, personal data, links between components.

Catalogs — `approaches/process/review-tags.md`, slot `review.tags` (`modules/*/review-tags.md`) and the «Security tag
catalog» sections of `approaches/process/security.md` and `modules/*/security.md`. A library: read by `tools/scan/scan.py`,
the audit's score and its proofs; no command line.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
ROW = re.compile(r"^\|\s*`([a-z0-9]+(?:-[a-z0-9]+)*)`\s*\|(.*)$")  # one-word tags too: `xss`, `csrf`
TAG = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`")
LEVEL = re.compile(r"\s*(\[(?:SECURITY|ERROR|WARNING|INFO)\])")
TESTS = re.compile(r"testing\b|(?:^|-)tests?(?:-|$)")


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


_READER = None  # `tools/modules/manifest.py`, loaded once by path: the audit folder has its own `manifest.py`


def _kind(module: Path) -> str:
    global _READER
    if _READER is None:
        import importlib.util  # noqa: PLC0415
        lib = Path(__file__).resolve().parents[1] / "modules" / "manifest.py"
        sys.path.insert(0, str(lib.parent))
        spec = importlib.util.spec_from_file_location("jdi_modules_manifest", lib)
        _READER = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_READER)
    return _READER.read(module).get("kind", "")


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
