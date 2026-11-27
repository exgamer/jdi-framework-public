#!/usr/bin/env python3
"""Licenses of the project's dependencies against the copyleft policy (`dependency-license-copyleft`,
`approaches/process/review.md#deps-licenses`). No network: the lock files and the local module cache.

  licenses.py <project> [--base REV] [--json]
      the slot `deps.licenses` of every framework module (`<format>: <file glob>`; every module, not only the project's:
      a lock file is the sign itself); the policy — `licenses.json` of the module declaring the slot. Formats:
        composer — `composer.lock`: `packages` (shipped), `packages-dev` (dev), `license` — a list of SPDX ids;
        npm      — `package-lock.json` v2+: `packages` → `node_modules/<name>` with `license`, `dev`;
        go       — `go.mod` requires; the license — the `LICENSE*`/`COPYING*` text of the module in the module cache
                   (`go env GOMODCACHE`, else `$GOMODCACHE`, `$GOPATH/pkg/mod`, `~/go/pkg/mod`), classified by the
                   policy's `texts`; no cache — a note «not checked: go — no module cache», some modules absent — a
                   note «partial»;
        uv       — `uv.lock` packages (the project's own left out; dev — reached only through a dependency group);
        poetry   — `poetry.lock` packages (dev — `category = "dev"` or `groups` without `main`);
        requirements — pinned lines (`name==version`) of `requirements*.txt` (dev unknown — shipped);
                   Python — the license from the virtual environment `.venv` (else `venv`) next to the file
                   (`<name>-<version>.dist-info`: `License-Expression`, a one-line `License` that is an SPDX
                   expression, the license text, then a `License ::` classifier by the policy's `texts`); no
                   environment — «not checked: <format> — no virtual environment (.venv) next to <file>», some
                   packages absent — «partial». Readers — `pylock.py`.
      A shipped package under strong copyleft — a finding [WARNING] (a question to the user); a dev package under it,
      a missing or unrecognized license — a candidate. `--base REV` — only packages absent from the same file at REV
      (`git show REV:<file>`; a new file — all its packages). Lines `file:line: package version — license (tag)`,
      candidates `… candidate — verify: …` (the first 30, the count of the rest), summary `licenses: findings N; candidates K; packages P`; `--json` —
      findings (`tools/findings/findings.py`, source `scanner:licenses`) and hint rows `{"hint": true, file, line,
      source, rule, what}` on stdout, notes on stderr. Exit: 0 — no findings (`--json` — always); 1 — findings; 2 — bad
      arguments.
Proof — `maintain/tools/check/lint-proof/licenses.py`.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "findings"))
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pylock  # noqa: E402 — the one reader of Python dependency files
from findings import make, write  # noqa: E402

TAG, LEVEL, SOURCE = "dependency-license-copyleft", "[WARNING]", "scanner:licenses"
SKIP = {"node_modules", "vendor", ".git", ".jdi"}
LIMIT = 30  # human lines; --json — all
LICENSE_FILES = ("LICENSE*", "LICENCE*", "COPYING*", "license*", "License*")


def rules() -> tuple[list[tuple[str, str]], dict]:
    """([(format, glob)], policy): the slot of every module, the policy of the module declaring it."""
    import manifest  # noqa: PLC0415 — the one reader of the module manifests
    out, policy = [], {}
    for _, m in sorted(manifest.manifests().items()):
        if "deps.licenses" in (m.get("declares") or {}):
            policy = json.loads((Path(m["_dir"]) / "licenses.json").read_text(encoding="utf-8"))
        for x in m.get("slots", {}).get("deps.licenses") or []:
            fmt, _, glob = str(x).partition(":")
            if (fmt.strip(), glob.strip()) not in out:
                out.append((fmt.strip(), glob.strip()))
    return out, policy


def files(root: Path) -> list[str]:
    out = []
    for cur, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP]
        rel = Path(cur).relative_to(root)
        out += [(rel / n).as_posix() for n in names]
    return out


def match(path: str, glob: str) -> bool:
    if glob.startswith("*/"):
        return fnmatch.fnmatch(path.rsplit("/", 1)[-1], glob[2:])
    return fnmatch.fnmatch(path, glob)


def line_of(text: str, needle: str) -> int:
    i = text.find(needle)
    return text.count("\n", 0, i) + 1 if i >= 0 else 1


def composer(text: str) -> list[dict]:
    data = json.loads(text)
    return [{"name": p.get("name", ""), "version": p.get("version", ""), "license": " OR ".join(p.get("license") or []),
             "dev": key == "packages-dev", "line": line_of(text, f'"name": "{p.get("name", "")}"')}
            for key in ("packages", "packages-dev") for p in data.get(key) or []]


def npm(text: str) -> list[dict]:
    out = []
    for path, p in (json.loads(text).get("packages") or {}).items():
        if not path or "node_modules/" not in path or p.get("link"):
            continue
        lic = p.get("license") or ""
        if isinstance(lic, dict):
            lic = lic.get("type", "")
        out.append({"name": path.rsplit("node_modules/", 1)[1], "version": p.get("version", ""), "license": str(lic),
                    "dev": bool(p.get("dev")), "line": line_of(text, f'"{path}"')})
    return out


REQUIRE = re.compile(r"^\s*(?:require\s+)?([\w.\-~/]+\.[\w.\-~/]+)\s+(v[\w.\-+]+)", re.M)


def gomod(text: str) -> list[dict]:
    out, block = [], False
    for i, raw in enumerate(text.splitlines(), 1):
        x = raw.split("//")[0].strip()
        if x.startswith("require ("):
            block = True
            continue
        if block and x == ")":
            block = False
            continue
        m = REQUIRE.match(x) if block or x.startswith("require ") else None
        if m:
            out.append({"name": m.group(1), "version": m.group(2), "license": None, "dev": False, "line": i})
    return out


PY = {"uv": pylock.uv_lock, "poetry": pylock.poetry_lock, "requirements": pylock.requirements}
PARSE = {"composer": composer, "npm": npm, "go": gomod, **PY}


def modcache() -> Path | None:
    try:
        p = subprocess.run(["go", "env", "GOMODCACHE"], capture_output=True, text=True, timeout=30, check=False)
        got = p.stdout.strip() if p.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        got = ""
    for c in (got, os.environ.get("GOMODCACHE", ""),
              str(Path(os.environ["GOPATH"].split(os.pathsep)[0]) / "pkg" / "mod") if os.environ.get("GOPATH") else "",
              str(Path.home() / "go" / "pkg" / "mod")):
        if c and Path(c).is_dir():
            return Path(c)
    return None


def escaped(path: str) -> str:
    """The module cache's path form: an upper-case letter → `!` and the lower-case one."""
    return re.sub(r"[A-Z]", lambda m: "!" + m.group(0).lower(), path)


def from_text(folder: Path, policy: dict) -> str | None:
    """The license id of a module folder by its license text; no text — None, not recognized — ''."""
    texts = [f for g in LICENSE_FILES for f in sorted(folder.glob(g)) if f.is_file()]
    if not texts:
        return None
    body = " ".join(texts[0].read_text(encoding="utf-8", errors="replace").split())
    for part in (body[:400], body):  # the title first: the GPL text names the Lesser GPL further down
        for needle, spdx in policy.get("texts") or []:
            if needle.lower() in part.lower():
                v = re.search(r"Version (\d)(?:\.\d)?,", body) if spdx in ("GPL", "LGPL") else None
                return f"{spdx}-{v.group(1)}.0" if v else spdx
    return ""


def py_license(dist: Path, policy: dict) -> str:
    """The license of an installed Python package by its `.dist-info`; not recognized — ''."""
    expr, lic, cls = pylock.metadata(dist)
    if expr:
        return expr
    if lic and strong(lic, policy) is not None:
        return lic
    for folder in (dist / "licenses", dist):
        got = from_text(folder, policy) if folder.is_dir() else None
        if got:
            return got
    for c in cls:
        for needle, spdx in policy.get("texts") or []:
            if needle.lower() in c.lower():
                v = re.search(r"\bv(\d)", c) if spdx in ("GPL", "LGPL") else None
                return f"{spdx}-{v.group(1)}.0" if v else spdx
    return lic


SPDX_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+-]*$")


def strong(lic: str, policy: dict) -> bool | None:
    """Strong copyleft per the policy: True, False; no license or not an SPDX expression (`SEE LICENSE IN …`) — None.
    SPDX precedence: `WITH` binds tightest, then `AND`, then `OR`; parentheses group. `OR` — copyleft only when every
    choice is; `AND` — when any part is; `<id> WITH <exception>` — weak."""
    toks = re.findall(r"\(|\)|[^\s()]+", lic.replace("||", " OR ").replace("&&", " AND "))
    if not toks or lic.strip().upper().startswith(("SEE LICENSE", "LICENSE")):
        return None
    pos = 0

    def peek() -> str:
        return toks[pos].upper() if pos < len(toks) else ""

    def atom() -> bool:
        nonlocal pos
        if peek() == "(":
            pos += 1
            v = expr()
            if peek() != ")":
                raise ValueError("unbalanced")
            pos += 1
            return v
        if pos >= len(toks) or not SPDX_ID.match(toks[pos]) or peek() in ("AND", "OR", "WITH"):
            raise ValueError(f"not an id: {toks[pos] if pos < len(toks) else ''}")
        x = toks[pos]
        pos += 1
        if peek() == "WITH":
            pos += 2  # an exception (Classpath, LLVM…) — weak
            return False
        return any(fnmatch.fnmatch(y.lower(), g.lower()) for g in policy.get("copyleft") or [] for y in (x, x + "-"))

    def conj() -> bool:
        nonlocal pos
        v = atom()
        while peek() == "AND":
            pos += 1
            v = atom() or v
        return v

    def expr() -> bool:
        nonlocal pos
        v = conj()
        while peek() == "OR":
            pos += 1
            v = conj() and v
        return v

    try:
        v = expr()
    except (ValueError, IndexError):
        return None
    return v if pos == len(toks) else None


def at_base(root: Path, rev: str, rel: str, fmt: str) -> set[str]:
    p = subprocess.run(["git", "-C", str(root), "show", f"{rev}:{rel}"], capture_output=True, text=True, check=False)
    if p.returncode:
        return set()
    try:
        return {x["name"] for x in PARSE[fmt](p.stdout)}
    except (ValueError, AttributeError):
        return set()


def check(root: Path, base: str) -> tuple[list[dict], list[dict], list[str], int]:
    """(findings, hints, notes, packages checked)."""
    specs, policy = rules()
    all_files = files(root)
    found, hints, notes, count = [], [], [], 0
    cache, missing, total = None, {}, {}
    for fmt, glob in specs:
        if fmt not in PARSE:
            notes.append(f"licenses: unknown format {fmt} — {glob}")
            continue
        for f in [x for x in all_files if match(x, glob)]:
            try:
                pkgs = PARSE[fmt]((root / f).read_text(encoding="utf-8", errors="replace"))
            except (ValueError, AttributeError) as e:
                notes.append(f"licenses: {f} not read: {str(e)[:120]}")
                continue
            old = at_base(root, base, f, fmt) if base else set()
            pkgs = [p for p in pkgs if p["name"] not in old]
            if fmt == "go" and pkgs:
                cache = cache or modcache()
                if cache is None:
                    notes.append("not checked: go — no module cache")
                    continue
            installed = {}
            if fmt in PY and pkgs:
                site = pylock.site_packages((root / f).parent)
                if site is None:
                    notes.append(f"not checked: {fmt} — no virtual environment (.venv) next to {f}")
                    continue
                installed = pylock.dists(site)
            for p in pkgs:
                if fmt == "go" or fmt in PY:
                    total[fmt] = total.get(fmt, 0) + 1
                    folder = (cache / f"{escaped(p['name'])}@{p['version']}" if fmt == "go"
                              else installed.get((pylock.norm(p["name"]), p["version"])))
                    if folder is None or not folder.is_dir():
                        missing[fmt] = missing.get(fmt, 0) + 1
                        continue
                    p["license"] = (from_text(folder, policy) if fmt == "go" else py_license(folder, policy)) or ""
                count += 1
                where = {"file": f, "line": p["line"]}
                pv = f"{p['name']} {p['version']}".strip()
                s = strong(p["license"], policy)
                if s is None:
                    hints.append({"hint": True, **where, "source": SOURCE, "rule": "license-unknown",
                                  "what": f"{pv}: license not stated or not recognized — check it by hand"})
                elif s and p["dev"]:
                    hints.append({"hint": True, **where, "source": SOURCE, "rule": "license-copyleft-dev",
                                  "what": f"{pv}: license {p['license']} — a dev dependency, not shipped; check it is not bundled"})
                elif s:
                    found.append(make(TAG, LEVEL, SOURCE, f"{pv}: license {p['license']} — strong copyleft in a shipped "
                                      "dependency", key=p["name"], project=root, **where))
    for fmt, n in missing.items():
        notes.append(f"partial: go — {n} of {total[fmt]} modules not in the module cache" if fmt == "go" else
                     f"partial: {fmt} — {n} of {total[fmt]} packages not in the virtual environment")
    return found, hints, notes, count


def main() -> int:
    ap = argparse.ArgumentParser(description="Dependency licenses against the copyleft policy (slot deps.licenses).")
    ap.add_argument("project")
    ap.add_argument("--base", default="", help="only packages new against this revision")
    ap.add_argument("--json", action="store_true", help="findings and hint rows as JSONL")
    a = ap.parse_args()
    root = Path(a.project).resolve()
    if not root.is_dir():
        print(f"no folder {root}", file=sys.stderr)
        return 2
    found, hints, notes, count = check(root, a.base)
    notes = list(dict.fromkeys(notes))
    if a.json:
        write(found)
        for h in hints:
            print(json.dumps(h, ensure_ascii=False))
        for n in notes:
            print(n, file=sys.stderr)
        return 0
    lines = [f"{f['file']}:{f['line']}: {f['what']} ({f['tag']})" for f in found]
    lines += [f"{h['file']}:{h['line']}: candidate — verify: {h['what']}" for h in hints]
    for x in lines[:LIMIT]:
        print(x)
    if len(lines) > LIMIT:
        print(f"… and {len(lines) - LIMIT} more (--json — all)")
    for n in notes:
        print(n)
    print(f"licenses: findings {len(found)}; candidates {len(hints)}; packages {count}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
