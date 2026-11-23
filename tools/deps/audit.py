#!/usr/bin/env python3
"""Known vulnerabilities of the project's dependencies (`approaches/process/review.md#deps-audit`, tag `dependency-risk`) —
the same form as `outdated.py`: modules give the command in slot `deps.audit`, this tool runs and parses it.

  audit.py <project> [--sub DIR] [--json] [--limit N]
      runs the commands of slot `deps.audit` of the project modules in the project root (or DIR); prints the vulnerable
      packages (advisory, package and version, fixed version when known) — or with `--json` the findings as JSONL in the
      schema of `tools/findings/findings.py` (source `scanner:<format>`). No tool, no network, an error, no manifest —
      «not run: <reason>», not a failure. Exit: 0 (not a gate); 2 — bad arguments.
  audit.py probe <format> -- <command…>
      the slot form: runs the command when its manifest is in the current folder and the tool exists, parses its output and
      prints one JSON line {"format", "status": "ok" | "not run" | "skip", "reason", "vulns": [{"package", "version",
      "id", "title", "fixed", "severity"}]}; formats: `govulncheck` (`govulncheck -json ./...`; go.mod — only vulnerabilities
      the code reaches), `composer` (`composer audit --locked --format=json`; composer.json), `npm` (`npm audit --json`;
      package.json). Tests: `DF_AUDIT_OUTPUT` — a file with the command's output, `DF_AUDIT_EXIT` — its exit code.
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "findings"))
from findings import make, write  # noqa: E402
from slot import command_output, slot_results  # noqa: E402 — the one slot runner of the dependency tools

TIMEOUT = 300
LIMIT = 30
MANIFEST = {"govulncheck": "go.mod", "composer": "composer.json", "npm": "package.json"}
EXIT_OK = {"govulncheck": (0, 3), "composer": (0, 1, 2, 3, 4, 5, 6, 7), "npm": (0, 1)}  # «found» is not a failure


def parse_govulncheck(out: str) -> list[dict]:
    """A stream of JSON objects: `osv` entries (id, summary, fixed versions) and `finding`s; reached — a finding whose
    trace names a function."""
    dec, i, objs = json.JSONDecoder(), 0, []
    while i < len(out):
        while i < len(out) and out[i].isspace():
            i += 1
        if i >= len(out):
            break
        obj, i = dec.raw_decode(out, i)
        objs.append(obj)
    osv = {o["osv"]["id"]: o["osv"] for o in objs if isinstance(o.get("osv"), dict)}
    seen, vulns = set(), []
    for o in objs:
        f = o.get("finding")
        if not isinstance(f, dict) or not any(t.get("function") for t in f.get("trace") or []):
            continue
        top = (f.get("trace") or [{}])[0]
        key = (f.get("osv"), top.get("module"))
        if key in seen:
            continue
        seen.add(key)
        info = osv.get(f.get("osv"), {})
        vulns.append({"package": top.get("module", "?"), "version": top.get("version", ""), "id": f.get("osv", "?"),
                      "title": info.get("summary", ""), "fixed": f.get("fixed_version", ""), "severity": ""})
    return vulns


def parse_composer(out: str) -> list[dict]:
    if not out.strip():
        raise ValueError("composer audit gave no output (no lock file?)")
    data = json.loads(out)
    vulns = []
    for pkg, items in (data.get("advisories") or {}).items():
        for a in items if isinstance(items, list) else items.values():
            vulns.append({"package": pkg, "version": a.get("affectedVersions", ""), "id": a.get("cve") or a.get("advisoryId", "?"),
                          "title": a.get("title", ""), "fixed": "", "severity": a.get("severity") or ""})
    return vulns


def parse_npm(out: str) -> list[dict]:
    data = json.loads(out or "{}")
    if "error" in data and "vulnerabilities" not in data:
        raise ValueError(f"npm: {str(data['error'].get('summary') if isinstance(data['error'], dict) else data['error'])[:120]}")
    vulns = []
    for name, v in (data.get("vulnerabilities") or {}).items():
        fix = v.get("fixAvailable")
        fixed = fix.get("version", "") if isinstance(fix, dict) and fix.get("name") == name else ""
        for a in [x for x in v.get("via") or [] if isinstance(x, dict)]:  # only «via» another package — it carries them
            vulns.append({"package": name, "version": v.get("range", ""), "id": str(a.get("source") or a.get("url") or "?"),
                          "title": a.get("title", ""), "fixed": fixed, "severity": a.get("severity") or v.get("severity", "")})
    return vulns


PARSE = {"govulncheck": parse_govulncheck, "composer": parse_composer, "npm": parse_npm}


def probe(fmt: str, cmd: list[str]) -> dict:
    root = Path.cwd()
    res = {"format": fmt, "status": "ok", "reason": "", "vulns": []}
    if not (root / MANIFEST[fmt]).is_file():
        return {**res, "status": "skip", "reason": f"no {MANIFEST[fmt]}"}
    try:
        out, why = command_output(cmd, root, EXIT_OK[fmt], "DF_AUDIT_OUTPUT", "DF_AUDIT_EXIT", TIMEOUT)
        if out is None:
            return {**res, "status": "not run", "reason": why}
        res["vulns"] = PARSE[fmt](out)
    except (OSError, ValueError, AttributeError, TypeError) as e:
        return {**res, "status": "not run", "reason": f"output not parsed: {str(e)[:120]}"}
    return res


def findings_of(res: dict, project: Path, sub: str) -> list[dict]:
    fmt = res.get("format", "?")
    manifest = str(Path(sub) / MANIFEST.get(fmt, "")) if sub else MANIFEST.get(fmt, "")
    out = []
    for v in res.get("vulns") or []:
        fix = f"; fixed in {v['fixed']}" if v.get("fixed") else ""
        sev = f" ({v['severity']})" if v.get("severity") else ""
        out.append(make("dependency-risk", "[WARNING]", f"scanner:{fmt}", f"{v['package']} {v['version']}: {v['id']}{sev} "
                        f"{v['title']}{fix}".strip(), file=manifest, key=f"{v['package']} {v['id']}", project=None))
    return out


def run(project: Path, sub: str, as_json: bool, limit: int) -> int:
    results, notes = slot_results(project, sub, "deps.audit", MANIFEST, TIMEOUT)
    found = []
    for res in results or []:
        if res.get("status") != "ok":
            notes.append(f"not run: {res.get('format', '?')} — {res.get('reason', '')}")
        else:
            found += findings_of(res, project, sub)
    if as_json:  # findings on stdout for tools; «not run» on stderr — the caller writes «Not checked»
        write(found)
        for n in notes:
            print(f"deps audit: {n}", file=sys.stderr)
        return 0
    print(f"deps audit: {len(found)} known vulnerabilities" if results is not None else f"deps audit: {notes.pop(0)}")
    for n in notes:
        print(f"  {n}")
    for f in found[:limit]:
        print(f"  {f['source'].split(':', 1)[1]:<12} {f['what']}")
    if len(found) > limit:
        print(f"  … and {len(found) - limit} more (--limit)")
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
    ap = argparse.ArgumentParser(description="Known vulnerabilities of dependencies (slot deps.audit).")
    ap.add_argument("project")
    ap.add_argument("--sub", default="", help="folder under the project holding the manifest")
    ap.add_argument("--json", action="store_true", help="findings as JSONL (tools/findings/findings.py schema)")
    ap.add_argument("--limit", type=int, default=LIMIT)
    a = ap.parse_args(argv)
    p = Path(a.project).resolve()
    if not p.is_dir() or (a.sub and not (p / a.sub).is_dir()):
        print(f"no folder {shlex.quote(str(p / a.sub))}", file=sys.stderr)
        return 2
    return run(p, a.sub.strip("/"), a.json, max(1, a.limit))


if __name__ == "__main__":
    sys.exit(main())
