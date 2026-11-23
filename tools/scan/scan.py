#!/usr/bin/env python3
"""External scanners declared by modules (slot `scanners`: a module's `scanners.json`) — one runner for development,
review and an audit; the module owns the tool, its files, its command and its rule → tag map, this file only runs them.

  scan.py <dir> [<module>] [--base REV] [--json] [--allow-run] [--network] [--host-keys] [--cross]
      every module with the slot (a module named — only it); a scanner runs when files of its `files` globs exist
      (with a base — only changed and new ones; none — skipped silently); its program not installed — «not run: <tool> not
      installed» (a line; `--json` — stderr), never a failure. A scanner that runs the repository's code (`runs_code`) —
      only with `--allow-run` (an audit — the user's «yes» to run that repository's code), else «not run: running the
      repository's code not allowed»; one that downloads (`network`) — only with `--network`, else «not run: no network
      permission»; `--host-keys` — a scanner's `host_args` appended (the user's «yes» to use this machine's tools and
      keys for that repository, e.g. its composer for private packages). Results: a rule in the scanner's `tags` — a finding with the
      catalog tag and level (`tools/audit/score.py` `tag_levels`; a configuration fact, as trivy's misconfigurations in
      `tools/audit/scanner-tags.json`); the rest — a candidate (a line «candidate — verify», `--json` — a hint row
      `{"hint": true, file, line, source, rule, what}`). A pair of fragments (code duplication — the parser gives
      `other`): a candidate naming both places and the scanner's `hint`; dropped when both fragments match the slot
      `paths.domain` of the project's modules (repetition in the domain is allowed, `core/style.md`); with a base — kept
      when either fragment is in a changed file, the changed one first; `--cross` — `<dir>` holds several repositories
      (an audit's `repos/`): only scanners with `"cross": true` run, only pairs of two different repositories are kept. Output: lines `file:line: message (tag) 🪪
      <tool>:<rule>` as `tools/lint/greps.py` (the `lint` slot), summary `scan: findings: N; candidates: K; not run: M`;
      `--json` — findings (`tools/findings/findings.py`, source `scanner:<tool>`) and hint rows. Exit: 0 — no findings;
      1 — findings (`--json` — always 0); 2 — bad arguments.

`scanners.json` — {"about", "scanners": [{"name", "tool" (the program, its `tools` entry in the module manifest),
"files": [globs, `*/x` — any depth], "cmd": [args; `{files}` — the files, `{dir}` — the root, `{out}` — a temporary
folder, `{DF}` — the framework], "cmd_base"?: [the same with a base — a scanner that walks the whole root otherwise,
given only the changed files], "ok": [exit codes], "format": a parser below, "tags": {rule: tag}, "timeout"?,
"per_dir"?: true — run once per folder holding a matched file, a file name (`go.mod`) — per nearest folder up holding
it (cwd and `{dir}` — that folder, `{files}` — its files; result paths — from the root), "env"?: {variable: value},
"result"?: a file in `{out}` read instead of stdout, "runs_code"?, "network"?, "host_args"?: [args added with `--host-keys`], "cross"?: true — as above, "hint"?: a
text appended to every candidate}]}. Parsers: `hadolint` (`--format json`: a list of {file, line, code, message}),
`checkov` (`--output json`: one report or a list, `results.failed_checks` with {check_id, check_name, file_path,
file_line_range}), `gosec` (`-fmt=json`, never `-quiet`: `Issues` with {rule_id, details, file, line — `12` or
`12-14`}; `Golang errors` — a note «partial»), `jscpd` (`jscpd-report.json`: `duplicates` with {lines, firstFile, secondFile: {name, start,
end}}), `phpstan` (`--error-format=json`: `files` → {path: {messages: [{message, line, identifier}]}}; `errors` — a note
«partial»). A new format —
a parser here and a case in the proof `maintain/tools/check/lint-proof/scan.py`. Tests: `DF_SCAN_OUTPUT_<NAME>` — a
file with the scanner's output instead of running it (the tool, permission and network checks skipped).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "findings"))
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.append(str(DF / "tools" / "audit"))  # after tools/modules: tools/audit has its own manifest.py
from findings import make, write  # noqa: E402

SKIP = {"node_modules", "vendor", ".git", ".jdi"}
TIMEOUT = 600
WHAT = 240
NO_RUN = "not run: running the repository's code not allowed"
NO_NET = "not run: no network permission"


def scanners(only: str) -> list[tuple[str, dict]]:
    import manifest  # noqa: PLC0415 — the one reader of the module manifests
    out = []
    for name, m in sorted(manifest.manifests().items()):
        rel = m.get("slots", {}).get("scanners")
        if not rel or (only and name != only):
            continue
        data = json.loads((Path(m["_dir"]) / rel).read_text(encoding="utf-8"))
        out += [(name, s) for s in data.get("scanners") or []]
    return out


def all_files(root: Path, base: str, walk: bool = False) -> list[str]:
    """Files from the root: with a base — changed and new; else tracked and untracked not ignored; outside git or `walk`
    (a folder of several clones) — every file but SKIP folders."""
    if base:
        p = subprocess.run(["git", "-C", str(root), "diff", "--name-only", "--diff-filter=ACMR", base], capture_output=True,
                           text=True, check=False)
        new = subprocess.run(["git", "-C", str(root), "ls-files", "--others", "--exclude-standard"], capture_output=True,
                             text=True, check=False)
        return sorted({x for x in (p.stdout + new.stdout).splitlines() if x and (root / x).is_file()})
    tracked = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard"],
                             capture_output=True, text=True, check=False)
    if tracked.returncode == 0 and not walk:
        return sorted(x for x in tracked.stdout.splitlines() if x and not set(x.split("/")) & SKIP and (root / x).is_file())
    out = []
    for cur, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP]
        out += [(Path(cur).relative_to(root) / n).as_posix() for n in names]
    return out


def match(path: str, glob: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    if glob.startswith("*/"):
        # at the root or under any folder: `*/k8s/*.yaml` — `k8s/a.yaml` and `deploy/k8s/a.yaml`
        return fnmatch.fnmatch(name, glob[2:]) or fnmatch.fnmatch(path, glob[2:]) or fnmatch.fnmatch(path, glob)
    return fnmatch.fnmatch(path, glob)


def parse_hadolint(out: str) -> list[dict]:
    return [{"file": x.get("file", ""), "line": int(x.get("line") or 0), "rule": x.get("code", ""),
             "what": x.get("message", "")} for x in json.loads(out or "[]")]


def parse_checkov(out: str) -> list[dict]:
    data = json.loads(out or "[]")
    rows = []
    for rep in data if isinstance(data, list) else [data]:
        for c in ((rep or {}).get("results") or {}).get("failed_checks") or []:
            rng = c.get("file_line_range") or [0]
            rows.append({"file": str(c.get("file_path", "")).lstrip("/"), "line": int(rng[0] or 0),
                         "rule": c.get("check_id", ""), "what": c.get("check_name", "")})
    return rows


def parse_gosec(out: str) -> list[dict]:
    data = json.loads(out or "{}")
    rows = [{"file": x.get("file", ""), "line": int(str(x.get("line") or "0").split("-")[0] or 0),
             "rule": x.get("rule_id", ""), "what": x.get("details", "")} for x in data.get("Issues") or []]
    broken = data.get("Golang errors") or {}
    if broken:  # packages gosec could not load: offline, a dependency not in the module cache
        rows.append({"note": f"partial: {len(broken)} files or packages not loaded — dependencies not in the module cache"})
    return rows


def parse_jscpd(out: str) -> list[dict]:
    rows = []
    for d in json.loads(out or "{}").get("duplicates") or []:
        a, b = d.get("firstFile") or {}, d.get("secondFile") or {}

        def frag(x: dict) -> dict:
            return {"file": x.get("name", ""), "line": int((x.get("startLoc") or {}).get("line") or x.get("start") or 0),
                    "end": int((x.get("endLoc") or {}).get("line") or x.get("end") or 0)}
        rows.append({**frag(a), "rule": "duplicate", "what": f"{d.get('lines', '?')} lines", "other": frag(b)})
    return rows


def parse_phpstan(out: str) -> list[dict]:
    data, rows = json.loads(out or "{}"), []
    for f, v in (data.get("files") or {}).items():
        rows += [{"file": f, "line": int(m.get("line") or 0), "rule": m.get("identifier") or "phpstan",
                  "what": m.get("message", "")} for m in (v or {}).get("messages") or []]
    if data.get("errors"):  # general errors: an internal error, a child process failed — part of the code not analysed
        rows.append({"note": f"partial: {len(data['errors'])} general errors: {str(data['errors'][0])[:120]}"})
    return rows


PARSE = {"hadolint": parse_hadolint, "checkov": parse_checkov, "gosec": parse_gosec, "jscpd": parse_jscpd,
         "phpstan": parse_phpstan}


def folders(s: dict, root: Path, files: list[str]) -> dict[str, list[str]]:
    """{folder from the root ('' — the root): its files}: one run for a scanner without `per_dir`."""
    per = s.get("per_dir")
    if not per:
        return {"": files}
    out: dict[str, list[str]] = {}
    for f in files:
        d = f.rsplit("/", 1)[0] if "/" in f else ""
        if isinstance(per, str):  # the nearest folder up holding the marker file
            while d and not (root / d / per).is_file():
                d = d.rsplit("/", 1)[0] if "/" in d else ""
            if not (root / d / per).is_file():
                continue
        out.setdefault(d, []).append(f[len(d) + 1:] if d else f)
    return out


def run_one(root: Path, s: dict, files: list[str], base: str = "", allow_run: bool = False,
            network: bool = False, host_keys: bool = False) -> tuple[list[dict] | None, str]:
    fake = os.environ.get(f"DF_SCAN_OUTPUT_{s['name'].upper()}")
    if fake is not None:
        return PARSE[s["format"]](Path(fake).read_text(encoding="utf-8")), ""
    if s.get("runs_code") and not allow_run:
        return None, NO_RUN
    if s.get("network") and not network:
        return None, NO_NET
    if not shutil.which(s["tool"]):
        return None, f"not run: {s['tool']} not installed"
    rows: list[dict] = []
    for d, mine in folders(s, root, files).items():
        cwd = root / d if d else root
        with tempfile.TemporaryDirectory(prefix="jdi-scan-") as out:
            cmd = []
            for a in s.get("cmd_base") if base and s.get("cmd_base") else s["cmd"]:
                cmd += mine if a == "{files}" else [a.replace("{dir}", str(cwd)).replace("{out}", out)
                                                    .replace("{DF}", str(DF))]
            cmd += s.get("host_args") or [] if host_keys else []
            try:
                p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=s.get("timeout", TIMEOUT),
                                   check=False, env={**os.environ, **(s.get("env") or {})})
            except subprocess.TimeoutExpired:
                return None, f"not run: {s['name']} — over {s.get('timeout', TIMEOUT)} s"
            if p.returncode not in s.get("ok", [0, 1]):
                return None, f"not run: {s['name']} — exit {p.returncode}: {(p.stderr.strip().splitlines() or [''])[0][:160]}"
            try:
                text = (Path(out) / s["result"]).read_text(encoding="utf-8") if s.get("result") else p.stdout
            except OSError:
                text = ""  # no report file — nothing found
            try:
                got = PARSE[s["format"]](text)
            except (ValueError, AttributeError, TypeError) as e:
                return None, f"not run: {s['name']} — output not parsed: {str(e)[:120]}"
        for r in got:
            for x in (r, r.get("other")):
                if x and x.get("file") and d:
                    x["file"] = os.path.normpath(os.path.join(cwd, x["file"]))  # relative to the run's folder
        rows += got
    return rows, ""


def rel(root: Path, f: str) -> str:
    return os.path.relpath(f, root) if os.path.isabs(f) else f.removeprefix("./")


def domain_globs(root: Path, cross: bool) -> list[str]:
    """Slot `paths.domain` of the project's modules; `--cross` — of every repository under the root."""
    from manifest import project_slot  # noqa: PLC0415 — the one reader of the project's modules
    out: list[str] = []
    for p in [x for x in sorted(root.iterdir()) if x.is_dir()] if cross else [root]:
        try:
            out += [g for g in project_slot(p, "paths.domain") if g not in out]
        except Exception:  # noqa: BLE001 — a broken module list: no domain filter, every pair stays
            continue
    return out


def pair(r: dict, s: dict, keep: set, base: str, cross: bool, domain: list[str]) -> dict | None:
    """A pair of fragments → the row of the candidate (the changed fragment first), or None — dropped."""
    a, b = r, r["other"]
    if cross and a["file"].split("/", 1)[0] == b["file"].split("/", 1)[0]:
        return None
    if domain and all(any(match(x["file"], g) for g in domain) for x in (a, b)):
        return None
    if base:
        if a["file"] not in keep and b["file"] not in keep:
            return None
        if a["file"] not in keep:
            a, b = b, a
    what = f"{r['what']} duplicated with {b['file']}:{b['line']}-{b['end']} (here {a['line']}-{a['end']})"
    return {"file": a["file"], "line": a["line"], "rule": r["rule"], "what": what + (f" — {s['hint']}" if s.get("hint") else "")}


def scan(root: Path, only: str, base: str, allow_run: bool = False, network: bool = False,
         cross: bool = False, host_keys: bool = False) -> tuple[list[dict], list[dict], list[str]]:
    """(findings, hints, notes)."""
    import score  # noqa: PLC0415 — the catalog levels
    levels = score.tag_levels(DF)
    files = all_files(root, base, walk=cross)
    found, hints, notes = [], [], []
    domain = None
    for _, s in scanners(only):
        if cross and not s.get("cross"):
            continue
        mine = [f for f in files if any(match(f, g) for g in s.get("files") or [])]
        if not mine:
            continue
        rows, why = run_one(root, s, mine, base, allow_run, network, host_keys)
        if rows is None:
            notes.append(f"{s['name']}: {why}")
            continue
        keep = set(mine)
        for r in rows:
            if "note" in r:
                notes.append(f"{s['name']}: {r['note']}")
                continue
            r["file"] = rel(root, r["file"])
            if r.get("other"):
                r["other"]["file"] = rel(root, r["other"]["file"])
                domain = domain_globs(root, cross) if domain is None else domain
                p = pair(r, s, keep, base, cross, domain)
                if p:
                    hints.append({"hint": True, "file": p["file"], "line": p["line"], "source": f"scanner:{s['name']}",
                                  "rule": p["rule"], "what": p["what"]})
                continue
            f = r["file"]
            if base and f not in keep:
                continue
            tag, what = s.get("tags", {}).get(r["rule"]), " ".join(str(r["what"]).split())[:WHAT]
            if tag in levels:
                found.append(make(tag, levels[tag], f"scanner:{s['name']}", f"{r['rule']}: {what}", file=f, line=r["line"],
                                  key=r["rule"], project=root))
            else:
                hints.append({"hint": True, "file": f, "line": r["line"], "source": f"scanner:{s['name']}",
                              "rule": r["rule"], "what": what + (f" — {s['hint']}" if s.get("hint") else "")})
    return found, hints, notes


def main() -> int:
    ap = argparse.ArgumentParser(description="External scanners of the modules (slot scanners).")
    ap.add_argument("dir")
    ap.add_argument("module", nargs="?", default="")
    ap.add_argument("--base", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-run", action="store_true", help="scanners that run the repository's code (runs_code)")
    ap.add_argument("--network", action="store_true", help="scanners that download (network)")
    ap.add_argument("--host-keys", action="store_true", help="scanners' host_args: this machine's tools and keys")
    ap.add_argument("--cross", action="store_true", help="<dir> holds repositories: only pairs of two different ones")
    a = ap.parse_args()
    root = Path(a.dir).resolve()
    if not root.is_dir():
        print(f"no folder {root}", file=sys.stderr)
        return 2
    found, hints, notes = scan(root, a.module, a.base, a.allow_run, a.network, a.cross, a.host_keys)
    if a.json:
        write(found)
        for h in hints:
            print(json.dumps(h, ensure_ascii=False))
        for n in notes:
            print(n, file=sys.stderr)
        return 0
    for f in found:
        print(f"{f['file']}:{f['line']}: {f['what']} ({f['tag']}) 🪪 {f['source'].split(':', 1)[1]}:{f['key']}")
    for h in hints:
        print(f"{h['file']}:{h['line']}: candidate — verify: {h['rule']} {h['what']} 🪪 {h['source'].split(':', 1)[1]}")
    for n in notes:
        print(n)
    print(f"scan: findings: {len(found)}; candidates: {len(hints)}; not run: {len(notes)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
