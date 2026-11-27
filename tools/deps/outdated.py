#!/usr/bin/env python3
"""Freshness of the project's direct dependencies (`approaches/process/review.md#deps-fresh`, `dependency-outdated`).

  outdated.py <project> [--sub DIR] [--limit N] [--add MODULE …]
      runs the commands of slot `deps.outdated` of the project modules (`tools/modules/manifest.py`, `project_slot`;
      `--add` — and these: an audit component's direction by its role) in
      the project root (or DIR under it), each up to 300 s. Per package manager: direct dependencies behind the latest
      version — lag (major / minor / patch; a pre-release behind its release — patch), current → latest; an SDK package
      of a module reference (slot `sdk.reference`: the first line of a reference file `# <package> <version>`) the
      project has at a lower version — `sdk`, current → the reference version, the latest too when higher (no network
      needed: current — from the manifest and lock file). Modules under a go.mod `replace` — skipped, counted. Rows:
      `sdk` first, then major, minor, patch; up to N (30), the rest — a count. No tool, no network, an error, the
      manifest not in the folder — «not run: <reason>» (a manifest found deeper — named with `--sub`), not a failure.
      `--json` — findings (`tools/findings/findings.py`) for an audit, folded: per package manager with a major lag one
      `dependency-outdated` [INFO] «M behind by a major version (major M, minor K, patch P)» with up to 3 major examples
      (patch or minor only — no finding), per SDK package behind
      the reference one [INFO] (whether the versions between carry security or bug fixes — the SDK changelog, read by
      the agent: then [WARNING], `approaches/process/review.md#deps-fresh`); «not run» on stderr.
      Exit: 0 (not a gate); 2 — bad arguments.
  outdated.py probe <format> -- <command…>
      the slot form: runs the command when its manifest is in the current folder and the tool exists, parses its output
      by format and prints one JSON line {"format", "status": "ok" | "not run" | "skip", "reason", "partial",
      "replaced", "deps": [{"name", "current", "latest"}]}; formats: `go-list` (`go list -m -u -json all`; go.mod),
      `composer` (`composer outdated --direct --locked --format=json`; composer.json), `npm` (`npm outdated --json`; package.json),
      `pnpm` (`pnpm outdated --format json` — npm's shape), `yarn` (yarn classic `yarn outdated --json`) — a JS probe
      only for the folder's own package manager (`slot.py` `js_skip`); `pip-json` (`uv pip list --outdated --format
      json --python .venv`, pip's `pip list --outdated --format json` shape; pyproject.toml) — the environment lists
      every installed package: kept only the direct ones of pyproject.toml (`pylock.py` `direct`), current versions
      offline — from uv.lock or poetry.lock.
      Only direct dependencies. «not run»: the command failed (a non-zero exit; npm — exit 1 with JSON is its normal
      «outdated» answer), its output not parsed; Go — also `GOPROXY=off` (environment or `go env`), `-mod=vendor` in
      `GOFLAGS`, every module with `Error`; some with `Error` — `partial` (their count and the first error). The command
      did not run — `deps` from the manifest and lock file, `latest` null. Tests: `DF_OUTDATED_OUTPUT` — a file with the
      command's output instead of running it (the tool check and `go env` are skipped), `DF_OUTDATED_EXIT` — its exit code.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from slot import command_output, js_skip, modules_api, run_cmd, slot_results  # noqa: E402 — the one slot runner
sys.path.insert(0, str(DF / "tools" / "findings"))
from findings import make, write  # noqa: E402
import pylock  # noqa: E402 — the one reader of Python dependency files
LIMIT = 30
TIMEOUT = 300
LEVELS = ("sdk", "major", "minor", "patch", "other")
MANIFEST = {"go-list": "go.mod", "composer": "composer.json", "npm": "package.json", "pnpm": "package.json",
            "yarn": "package.json", "pip-json": "pyproject.toml"}


def version(v: str | None):
    """'v1.2.3' → (1, 2, 3, 1); a pre-release 'v1.2.3-rc.1' → (1, 2, 3, 0); not a version ('dev-main') — None."""
    m = re.match(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(-[0-9A-Za-z.-]+)?", (v or "").strip())
    if not m:
        return None
    return tuple(int(x or 0) for x in m.groups()[:3]) + (0 if m[4] else 1,)


def lag(current: str | None, latest: str | None) -> str | None:
    """Lag level of current behind latest; not behind or unknown — None."""
    if not current or not latest or current == latest:
        return None
    a, b = version(current), version(latest)
    if a is None or b is None:
        return "other"
    if b <= a:
        return None
    return "major" if b[0] != a[0] else "minor" if b[1] != a[1] else "patch"


# ---- local readers: current versions without network --------------------------------------------------------------

def go_mod(root: Path):
    """(direct requires [{name, current, latest}], replaced module paths) of go.mod."""
    text = (root / "go.mod").read_text(encoding="utf-8", errors="replace")
    out, replaced, block = [], set(), ""
    for line in text.splitlines():
        s = line.split("//", 1)[0].strip() if not line.strip().startswith("//") else ""
        indirect = "// indirect" in line
        if not s:
            continue
        for kw in ("require", "replace"):
            if s.startswith(kw + " (") or s == kw + "(":
                block = kw
                s = ""
                break
            if s.startswith(kw + " "):
                s = s[len(kw) + 1:]
                if kw == "replace":
                    replaced.add(s.split()[0])
                elif not indirect and len(s.split()) >= 2:
                    out.append({"name": s.split()[0], "current": s.split()[1], "latest": None})
                s = ""
                break
        if not s:
            continue
        if s == ")":
            block = ""
        elif block == "replace":
            replaced.add(s.split()[0])
        elif block == "require" and not indirect and len(s.split()) >= 2:
            out.append({"name": s.split()[0], "current": s.split()[1], "latest": None})
    return out, replaced


def local_go(root: Path) -> list[dict]:
    return go_mod(root)[0]


def local_composer(root: Path) -> list[dict]:
    want = json.loads((root / "composer.json").read_text(encoding="utf-8"))
    names = [n for sec in ("require", "require-dev") for n in (want.get(sec) or {})
             if n != "php" and not n.startswith(("ext-", "lib-"))]
    have = {}
    try:
        lock = json.loads((root / "composer.lock").read_text(encoding="utf-8"))
        have = {p["name"]: p.get("version") for sec in ("packages", "packages-dev") for p in lock.get(sec) or []}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return [{"name": n, "current": have.get(n), "latest": None} for n in names if have.get(n)]


def local_npm(root: Path) -> list[dict]:
    want = json.loads((root / "package.json").read_text(encoding="utf-8"))
    names = [n for sec in ("dependencies", "devDependencies") for n in (want.get(sec) or {})]
    have = {}
    try:
        lock = json.loads((root / "package-lock.json").read_text(encoding="utf-8"))
        have = {k.removeprefix("node_modules/"): v.get("version") for k, v in (lock.get("packages") or {}).items()
                if k.startswith("node_modules/") and "/node_modules/" not in k}
    except (OSError, ValueError, AttributeError):
        pass
    return [{"name": n, "current": have.get(n), "latest": None} for n in names if have.get(n)]


def local_python(root: Path) -> list[dict]:
    have = pylock.locked(root)
    return [{"name": n, "current": have[n], "latest": None} for n in sorted(pylock.direct(root)) if n in have]


# ---- command output parsers: (deps, modules with an error, first error) -------------------------------------------

def parse_go(out: str):
    """Concatenated JSON objects of `go list -m -u -json all`: not Main, not Indirect, not replaced; latest —
    Update.Version. A major update is a new module path (`/v2`): `go list -u` does not show it."""
    deps, errs, dec, i = [], [], json.JSONDecoder(), 0
    while True:
        while i < len(out) and out[i].isspace():
            i += 1
        if i >= len(out):
            break
        m, i = dec.raw_decode(out, i)
        if m.get("Main") or m.get("Indirect"):
            continue
        if m.get("Error"):
            errs.append(str((m["Error"] or {}).get("Err") if isinstance(m["Error"], dict) else m["Error"])[:160])
            continue
        deps.append({"name": m.get("Path"), "current": m.get("Version"), "replace": bool(m.get("Replace")),
                     "latest": (m.get("Update") or {}).get("Version") or m.get("Version")})
    return deps, errs


def parse_composer(out: str):
    data = json.loads(out or "{}")
    return [{"name": p.get("name"), "current": p.get("version"),
             "latest": p.get("version") if p.get("latest-status") == "up-to-date" else p.get("latest")}
            for p in (data.get("installed") or data.get("locked") or [] if isinstance(data, dict) else [])
            if p.get("direct-dependency", True)], []


def parse_npm(out: str):
    data = json.loads(out or "{}")
    if not isinstance(data, dict) or "error" in data:
        raise ValueError((data.get("error") or {}).get("summary", "npm error") if isinstance(data, dict) else "not JSON")
    return [{"name": n, "current": v.get("current"), "latest": v.get("latest")} for n, v in data.items()
            if isinstance(v, dict)], []


def parse_yarn(out: str):
    """yarn classic `outdated --json` — JSON lines, the `table` row: head (Package, Current, Wanted, Latest…), body."""
    for x in out.splitlines():
        row = json.loads(x) if x.strip().startswith("{") else {}
        if row.get("type") == "table":
            head = [h.lower() for h in row["data"]["head"]]
            return [{"name": b[head.index("package")], "current": b[head.index("current")],
                     "latest": b[head.index("latest")]} for b in row["data"]["body"]], []
    if not out.strip():
        return [], []  # nothing behind: yarn prints no table
    raise ValueError("yarn outdated: no table row (yarn 2+ is not supported)")


def parse_pip(out: str):
    """`[{"name", "version", "latest_version"}]` — every installed package behind; direct ones kept by `probe`."""
    data = json.loads(out or "[]")
    if not isinstance(data, list):
        raise ValueError("not a JSON list")
    return [{"name": pylock.norm(p.get("name", "")), "current": p.get("version"), "latest": p.get("latest_version")}
            for p in data if isinstance(p, dict)], []


PARSE = {"go-list": parse_go, "composer": parse_composer, "npm": parse_npm, "pnpm": parse_npm, "yarn": parse_yarn,
         "pip-json": parse_pip}
LOCAL = {"go-list": local_go, "composer": local_composer, "npm": local_npm, "pnpm": local_npm, "yarn": local_npm,
         "pip-json": local_python}
DIRECT = {"pip-json": pylock.direct}  # the command lists more than the direct dependencies
EXIT_OK = {"npm": (0, 1), "pnpm": (0, 1), "yarn": (0, 1)}  # exit 1 — outdated packages found


def go_offline(fake: bool) -> str:
    """Why `go list -u` cannot see updates here, or ''."""
    proxy = os.environ.get("GOPROXY")
    if proxy is None and not fake and shutil.which("go"):
        try:
            proxy = run_cmd(["go", "env", "GOPROXY"], Path.cwd(), 30)[1].strip()
        except (OSError, subprocess.SubprocessError):
            proxy = None
    if proxy and proxy.split(",")[0].split("|")[0].strip() == "off":
        return "GOPROXY=off — updates not visible"
    if re.search(r"(^|\s)-mod=vendor\b", os.environ.get("GOFLAGS", "")):
        return "GOFLAGS -mod=vendor — updates not visible"
    return ""


def probe(fmt: str, cmd: list[str]) -> dict:
    root = Path.cwd()
    res = {"format": fmt, "status": "ok", "reason": "", "partial": "", "replaced": 0, "deps": []}
    if (quiet := js_skip(fmt, root)) is not None:
        return {**res, **quiet}
    if not (root / MANIFEST[fmt]).is_file():
        return {**res, "status": "skip", "reason": f"no {MANIFEST[fmt]}"}
    replaced = set()
    try:
        local = LOCAL[fmt](root)
        if fmt == "go-list":
            replaced = go_mod(root)[1]
    except (OSError, ValueError, AttributeError):
        local = []
    local = [d for d in local if d["name"] not in replaced]
    res["replaced"] = len(replaced)
    fake = os.environ.get("DF_OUTDATED_OUTPUT")
    if fmt == "go-list" and (why := go_offline(fake is not None)):
        return {**res, "status": "not run", "reason": why, "deps": local}
    try:
        out, why = command_output(cmd, root, EXIT_OK.get(fmt, (0,)), "DF_OUTDATED_OUTPUT", "DF_OUTDATED_EXIT", TIMEOUT)
        if out is None:
            return {**res, "status": "not run", "reason": why, "deps": local}
        deps, errs = PARSE[fmt](out)
    except (OSError, ValueError, AttributeError, TypeError) as e:
        return {**res, "status": "not run", "reason": f"output not parsed: {str(e)[:120]}", "deps": local}
    if fmt in DIRECT:
        try:
            keep = DIRECT[fmt](root)
        except (OSError, ValueError) as e:
            return {**res, "status": "not run", "reason": f"{MANIFEST[fmt]} not read: {str(e)[:120]}", "deps": local}
        deps = [d for d in deps if d["name"] in keep]
    res["replaced"] += sum(1 for d in deps if d.pop("replace", False) and d["name"] not in replaced)
    deps = [d for d in deps if d["name"] not in replaced and not d.get("replace")]
    known = {d["name"] for d in deps}
    if errs and not deps:
        return {**res, "status": "not run", "reason": f"every module with Error: {errs[0]}", "deps": local}
    if errs:
        res["partial"] = f"{len(errs)} modules with Error: {errs[0]}"
    return {**res, "deps": deps + [d for d in local if d["name"] not in known]}


# ---- project mode -------------------------------------------------------------------------------------------------

def reference_versions(project: Path, manifest) -> dict[str, str]:
    """{package: the highest version} from the first lines of the project modules' SDK reference files."""
    allm = manifest.manifests()
    names, _ = manifest.project_modules(project, allm)
    seen, out = set(), {}
    for n in names:
        try:
            ch = manifest.chain(n, allm)
        except ValueError:
            continue
        for m in ch:
            if m in seen:
                continue
            seen.add(m)
            refs = allm[m].get("slots", {}).get("sdk.reference") or []
            for ref in refs if isinstance(refs, list) else [refs]:
                folder = Path(allm[m]["_dir"]) / manifest.split_ref(ref)[0]
                for f in sorted(folder.rglob("*.md")) if folder.is_dir() else []:
                    try:
                        first = f.read_text(encoding="utf-8").split("\n", 1)[0]
                    except OSError:
                        continue
                    hit = re.match(r"^#\s+(\S+)\s+(v?\d+\.\d+\.\d+\S*)\s*$", first)
                    if hit and (hit[1] not in out or version(hit[2]) > version(out[hit[1]])):
                        out[hit[1]] = hit[2]
    return out


def folded(rows: list[tuple], sub: str) -> list[dict]:
    """The audit's findings of the rows: one per package manager (the lag counts, up to 3 examples), one per SDK row."""
    out, by = [], {}
    for lv, fmt, name, cur, new in rows:
        file = str(Path(sub) / MANIFEST.get(fmt, "")) if sub else MANIFEST.get(fmt, "")
        if lv == "sdk":
            out.append(make("dependency-outdated", "[INFO]", f"scanner:{fmt}", f"SDK {name} {cur} behind {new}: check "
                            "its changelog for security or bug fixes", file=file, key=f"sdk {name}", project=None))
        else:
            by.setdefault((fmt, file), []).append((lv, name, cur, new))
    for (fmt, file), items in by.items():
        counts = {lv: sum(1 for x in items if x[0] == lv) for lv in LEVELS[1:4]}
        if not counts["major"]:  # patch or minor only — not a finding (`review.md#deps-fresh`)
            continue
        eg = "; ".join(f"{n} {c} → {w}" for lv, n, c, w in items if lv == "major")
        eg = "; ".join(eg.split("; ")[:3])
        out.append(make("dependency-outdated", "[INFO]", f"scanner:{fmt}", f"{counts['major']} direct dependencies "
                        "behind by a major version (" + ", ".join(f"{k} {v}" for k, v in counts.items() if v)
                        + f"), e.g. {eg}", file=file, key=f"outdated {fmt}", project=None))
    return out


def run(project: Path, sub: str, limit: int, as_json: bool = False, add: tuple = ()) -> int:
    manifest, _ = modules_api()
    results, notes = slot_results(project, sub, "deps.outdated", MANIFEST, TIMEOUT, tuple(add))
    if results is None:
        if as_json:
            print(f"deps outdated: {notes[0]}", file=sys.stderr)
            return 0
        print(f"deps outdated: {notes[0]}")
        return 0
    refs = reference_versions(project, manifest)
    rows = []
    for res in results:
        fmt = res.get("format", "?")
        if res.get("status") != "ok":
            notes.append(f"not run: {fmt} — {res.get('reason', '')}")
        if res.get("partial"):
            notes.append(f"partial: {fmt} — {res['partial']}")
        if res.get("replaced"):
            notes.append(f"{fmt}: {res['replaced']} modules under replace — skipped")
        counts = dict.fromkeys(LEVELS[1:], 0)
        for d in res.get("deps") or []:
            ref, cur, new = refs.get(d.get("name") or ""), d.get("current"), d.get("latest")
            lv = lag(cur, new)
            if lv:
                counts[lv] += 1
            if ref and lag(cur, ref):
                tail = f"; latest {new}" if new and lag(ref, new) else ""
                rows.append(("sdk", fmt, d["name"], cur, f"{ref} (framework reference){tail}"))
            elif lv:
                rows.append((lv, fmt, d["name"], cur, new))
        if res.get("status") == "ok":
            notes.insert(0, f"{fmt}: behind — " + ", ".join(f"{k} {v}" for k, v in counts.items() if v or k != "other"))
    rows.sort(key=lambda x: (LEVELS.index(x[0]), x[1], x[2]))
    if as_json:  # findings on stdout; «not run» on stderr — the caller writes «Not checked»
        write(folded(rows, sub))
        for n in notes:
            if n.startswith(("not run", "partial")):
                print(f"deps outdated: {n}", file=sys.stderr)
        return 0
    print(f"deps outdated: {len(rows)} direct dependencies behind")
    for n in notes:
        print(f"  {n}")
    for lv, fmt, name, cur, new in rows[:limit]:
        print(f"  {lv:<6} {fmt:<8} {name}  {cur} → {new}")
    if len(rows) > limit:
        print(f"  … and {len(rows) - limit} more (--limit)")
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if argv[:1] == ["probe"]:
        if len(argv) < 2 or argv[1] not in PARSE:
            print(f"probe: format — one of {', '.join(PARSE)}", file=sys.stderr)
            return 2
        cmd = argv[2:]
        if cmd[:1] == ["--"]:
            cmd = cmd[1:]
        print(json.dumps(probe(argv[1], cmd), ensure_ascii=False))
        return 0
    ap = argparse.ArgumentParser(description="Freshness of direct dependencies (slot deps.outdated).")
    ap.add_argument("project")
    ap.add_argument("--sub", default="", help="folder under the project holding the manifest (web, services/api)")
    ap.add_argument("--limit", type=int, default=LIMIT)
    ap.add_argument("--json", action="store_true", help="folded findings as JSONL for an audit")
    ap.add_argument("--add", action="append", default=[], metavar="MODULE",
                    help="a module beyond the project's (an audit component's direction by its role)")
    a = ap.parse_args(argv)
    p = Path(a.project).resolve()
    if not p.is_dir() or (a.sub and not (p / a.sub).is_dir()):
        print(f"no folder {shlex.quote(str(p / a.sub))}", file=sys.stderr)
        return 2
    return run(p, a.sub.strip("/"), max(1, a.limit), a.json, tuple(a.add))


if __name__ == "__main__":
    sys.exit(main())
