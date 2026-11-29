#!/usr/bin/env python3
"""End of support of the project's platforms — language, framework, runtime, base images (`outdated-runtime`,
`approaches/process/review.md#deps-fresh`). No network: the data is a snapshot in the modules.

  eol.py <project> [--json] [--today YYYY-MM-DD]
      the slot `deps.eol` of every framework module (a file `eol.json`: `products` — cycles of a product, `detect` —
      where its version is written). Every module, not only the project's: a version file is the sign itself (a
      `composer.json` or a `FROM postgres:13` says what the project runs; a rule whose file is absent finds nothing).
      Per found version — its cycle (the longest cycle the version starts with; a codename for a Debian-like tag): end of
      support passed — a finding, within 180 days — a finding «ends <date>», a patch behind the cycle's latest — a line;
      a version no cycle matches — a line; one version of a product per folder — the first rule of the module's
      `detect` wins (a lock file or the platform before a constraint), an image — per line. Lines `file:line: product version — …`; `--json` — findings
      (`tools/findings/findings.py`, `outdated-runtime` [WARNING], source `scanner:eol`) on stdout, notes on stderr.
      The snapshot older than 183 days — a note «snapshot of <date>: `eol.py update`». Exit: 0 (not a gate); 2 — bad
      arguments.
  eol.py update [--module NAME]
      the maintainer refreshes the snapshot: the cycles of each product from endoflife.date (`source` — its product id
      there; the only network call, never run by roles; urllib, else `curl`), `snapshot` — today when every product of the module came. Exit: 0; 1 — a product not fetched (the
      old cycles kept).

`eol.json` — {"about", "snapshot": "YYYY-MM-DD", "products": {<name>: {"source", "cycles": [{"cycle", "eol": date |
false, "latest", "codename"?}]}}, "detect": [rule]}; a rule — `product` and one of:
  - `json` + `file`: a key path in a JSON file (`["require", "php"]`); the value — a version or a constraint (`^8.1|^8.2`,
    `>=8.2`, `~8.1.0` — its lowest version);
  - `regex` + `file`: group 1 of a regex on the file (multiline);
  - `lock` + `package`: the installed version from `composer.lock` (`packages`) or `package-lock.json` (`packages` →
    `node_modules/<package>`);
  - `image`: an image name (`postgres`, `library/postgres`) in `FROM` of a Dockerfile and `image:` of a compose, CI or
    Kubernetes YAML; the tag's leading version (`13.4-alpine` → 13.4) or codename (`bookworm`).
`file` — a glob from the project root (`*/` — at any depth); `node_modules`, `vendor`, `.git` never read.
Proof — `maintain/tools/check/lint-proof/eol.py`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "findings"))
sys.path.insert(0, str(DF / "tools" / "modules"))
from findings import make, write  # noqa: E402

SOON = 180  # days before the end of support that already make a finding
STALE = 183  # days after which the snapshot is named as old
SKIP = {"node_modules", "vendor", ".git", ".jdi"}
IMAGE_FILES = ("Dockerfile", "Dockerfile.*", "*.Dockerfile", "*.dockerfile", "*.yml", "*.yaml")
API = "https://endoflife.date/api/{}.json"
VER = re.compile(r"v?(\d+(?:\.\d+){0,2})")


def module_files(only: str = "") -> list[tuple[str, Path]]:
    import manifest  # noqa: PLC0415 — the one reader of the module manifests
    out = []
    for name, m in sorted(manifest.manifests().items()):
        rel = m.get("slots", {}).get("deps.eol")
        if rel and (not only or name == only):
            out.append((name, Path(m["_dir"]) / rel))
    return out


def files(root: Path) -> list[str]:
    out = []
    for cur, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP]
        rel = Path(cur).relative_to(root)
        out += [(rel / n).as_posix() for n in names]
    return out


def match(path: str, glob: str) -> bool:
    """`composer.json` — the root file; `*/composer.json` — at any depth; `Dockerfile*`-like globs without `/` — any depth."""
    name = path.rsplit("/", 1)[-1]
    if glob.startswith("*/"):
        return fnmatch.fnmatch(name, glob[2:])
    if "/" in glob:
        return fnmatch.fnmatch(path, glob)
    return path == glob if not any(ch in glob for ch in "*?[") else fnmatch.fnmatch(name, glob)


def lowest(value: str) -> str | None:
    """The lowest version of a constraint: `^8.1|^8.2` → 8.1, `>=8.2 <9` → 8.2; `*` or no digits — None."""
    found = [m.group(1) for m in VER.finditer(str(value))]
    if not found:
        return None
    return min(found, key=lambda v: [int(x) for x in v.split(".")])


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def read(root: Path, rel: str) -> str:
    try:
        return (root / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def key_line(text: str, key: str) -> int:
    m = re.search(r'"' + re.escape(key) + r'"\s*:', text)
    return line_of(text, m.start()) if m else 1


def found_versions(root: Path, rules: list[dict], all_files: list[str]) -> list[dict]:
    """[{product, version, file, line}] of the rules."""
    out = []
    for r in rules:
        if "image" in r:
            names = {r["image"], f"library/{r['image']}", f"docker.io/{r['image']}", f"docker.io/library/{r['image']}"}
            for f in all_files:
                if not any(match(f, g) for g in IMAGE_FILES):
                    continue
                text = read(root, f)
                for m in re.finditer(r"^\s*(?:FROM\s+(?:--platform=\S+\s+)?|-?\s*image:\s*[\"']?)([^\s\"'#]+)", text, re.M):
                    ref = m.group(1).split("@")[0]
                    if ":" not in ref.rsplit("/", 1)[-1]:
                        continue
                    name, tag = ref.rsplit(":", 1)
                    if name.split("/", 1)[-1] in names or name in names:
                        v = VER.match(tag)
                        out.append({"product": r["product"], "version": v.group(1) if v else tag.split("-")[0],
                                    "file": f, "line": line_of(text, m.start(1)), "image": True})
            continue
        if "lock" in r:
            for f in all_files:
                base = f.rsplit("/", 1)[-1]
                if base not in ("composer.lock", "package-lock.json"):
                    continue
                text = read(root, f)
                try:
                    data = json.loads(text)
                except ValueError:
                    continue
                ver = None
                if base == "composer.lock":
                    ver = next((p.get("version") for p in data.get("packages") or [] if p.get("name") == r["lock"]), None)
                else:
                    ver = (data.get("packages") or {}).get(f"node_modules/{r['lock']}", {}).get("version")
                if ver and (v := VER.match(ver.lstrip("v"))):
                    out.append({"product": r["product"], "version": v.group(1), "file": f, "line": key_line(text, r["lock"])})
            continue
        for f in all_files:
            if not match(f, r.get("file", "")):
                continue
            text = read(root, f)
            if "json" in r:
                try:
                    cur = json.loads(text)
                except ValueError:
                    continue
                for k in r["json"]:
                    cur = cur.get(k) if isinstance(cur, dict) else None
                if isinstance(cur, str) and (v := lowest(cur)):
                    out.append({"product": r["product"], "version": v, "file": f, "line": key_line(text, r["json"][-1])})
            elif "regex" in r:
                for m in re.finditer(r["regex"], text, re.M):
                    v = VER.match(m.group(1))
                    if v:
                        out.append({"product": r["product"], "version": v.group(1), "file": f, "line": line_of(text, m.start(1))})
    return out


def cycle_of(version: str, cycles: list[dict]) -> dict | None:
    best = None
    for c in cycles:
        cyc = str(c.get("cycle", ""))
        if version == cyc or version.startswith(cyc + ".") or version.lower() == str(c.get("codename", "")).lower():
            if best is None or len(cyc) > len(str(best["cycle"])):
                best = c
    return best


def as_date(v) -> dt.date | None:
    try:
        return dt.date.fromisoformat(v) if isinstance(v, str) else None
    except ValueError:
        return None


def newest(cycles: list[dict]) -> str:
    """The newest cycle (endoflife.date lists them newest first)."""
    return str(cycles[0].get("cycle", "?")) if cycles else "?"


def patch_behind(version: str, latest: str | None) -> bool:
    a, b = version.split("."), str(latest or "").split(".")
    return len(a) == 3 and len(b) == 3 and a[:2] == b[:2] and [int(x) for x in a] < [int(x) for x in b if x.isdigit()]


def check(root: Path, today: dt.date) -> tuple[list[dict], list[str], list[str]]:
    """(findings, lines, notes)."""
    products, rules, notes = {}, [], []
    for name, path in module_files():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            notes.append(f"eol: {name} — {path.name} not read: {e}")
            continue
        snap = as_date(data.get("snapshot"))
        if snap and (today - snap).days > STALE:
            notes.append(f"eol: {name} — snapshot of {snap}: `eol.py update`")
        for p, v in (data.get("products") or {}).items():
            products[p] = v.get("cycles") or []
        rules += data.get("detect") or []
    all_files = files(root)
    found, lines, seen = [], [], set()
    for v in found_versions(root, rules, all_files):
        c = cycle_of(v["version"], products.get(v["product"], []))
        folder = v["file"].rsplit("/", 1)[0] if "/" in v["file"] else ""
        # one version of a product per folder — the first rule wins (a lock file or the platform before a constraint,
        # `toolchain` before `go`); an image — per line (stages of one Dockerfile run different versions)
        k = (v["product"], v["file"], v["line"]) if v.get("image") else (v["product"], folder)
        if k in seen:
            continue
        seen.add(k)
        where = f"{v['file']}:{v['line']}: {v['product']} {v['version']}"
        if c is None:
            lines.append(f"{where} — no cycle in the snapshot")
            continue
        end = as_date(c.get("eol"))
        if c.get("eol") is True or (end and end <= today):
            what = f"{v['product']} {v['version']}: support ended {end or ''}".strip()
        elif end and (end - today).days <= SOON:
            what = f"{v['product']} {v['version']}: support ends {end}"
        else:
            if patch_behind(v["version"], c.get("latest")):
                lines.append(f"{where} — behind the cycle's latest patch {c['latest']}")
            continue
        found.append(make("outdated-runtime", "[WARNING]", "scanner:eol", f"{what}; newest cycle — "
                          f"{newest(products[v['product']])}", file=v["file"], line=v["line"],
                          key=f"{v['product']} {v['version']}", project=None))
        reason = what.split(": ", 1)[1]
        lines.append(f"{where} — {reason}")
    return found, lines, notes


def fetch(url: str) -> list:
    """The product's cycles: urllib, then `curl` (a Python without the system's certificates fails TLS where curl does not)."""
    try:
        with urllib.request.urlopen(url, timeout=20) as r:  # noqa: S310 — a fixed https host
            return json.loads(r.read().decode("utf-8"))
    except (OSError, ValueError) as first:
        if not shutil.which("curl"):
            raise first
        p = subprocess.run(["curl", "-fsSL", "--max-time", "20", url], capture_output=True, text=True, check=False)
        if p.returncode:
            raise OSError(f"{first}; curl: {p.stderr.strip()[:120]}") from first
        return json.loads(p.stdout)


def update(only: str) -> int:
    code = 0
    for name, path in module_files(only):
        data = json.loads(path.read_text(encoding="utf-8"))
        ok = True
        for p, v in (data.get("products") or {}).items():
            try:
                rows = fetch(API.format(v.get("source", p)))
            except (OSError, ValueError) as e:
                print(f"eol update: {name}/{p} — not fetched, old cycles kept: {e}", file=sys.stderr)
                code, ok = 1, False
                continue
            v["cycles"] = [{k: x[k] for k in ("cycle", "codename", "eol", "latest") if k in x} for x in rows]
        if ok:
            data["snapshot"] = dt.date.today().isoformat()
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"eol update: {name} — {len(data.get('products') or {})} products")
    return code


def main() -> int:
    argv = sys.argv[1:]
    if argv[:1] == ["update"]:
        ap = argparse.ArgumentParser(prog="eol.py update")
        ap.add_argument("--module", default="")
        return update(ap.parse_args(argv[1:]).module)
    ap = argparse.ArgumentParser(description="End of support of the project's platforms (slot deps.eol).")
    ap.add_argument("project")
    ap.add_argument("--json", action="store_true", help="findings as JSONL (tools/findings/findings.py schema)")
    ap.add_argument("--today", default="", help="the date to check against (tests)")
    a = ap.parse_args(argv)
    root = Path(a.project).resolve()
    if not root.is_dir():
        print(f"no folder {root}", file=sys.stderr)
        return 2
    today = as_date(a.today) or dt.date.today()
    found, lines, notes = check(root, today)
    if a.json:
        write(found)
        for n in notes:
            print(n, file=sys.stderr)
        return 0
    print(f"eol: {len(found)} platform versions out of support or ending within {SOON} days")
    for x in notes + lines[:30]:
        print(f"  {x}")
    if len(lines) > 30:
        print(f"  … and {len(lines) - 30} more")
    return 0


if __name__ == "__main__":
    sys.exit(main())
