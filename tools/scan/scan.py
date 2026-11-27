#!/usr/bin/env python3
"""External scanners declared by modules (slot `scanners`: a module's `scanners.json`) — one runner for development,
review and an audit; the module owns the tool, its files, its command and its rule → tag map, this file only runs them.

  scan.py <dir> [<module>] [--base REV] [--json] [--allow-run] [--network] [--host-keys] [--cross]
      every module with the slot (a module named — only it); a scanner runs when files of its `files` globs exist
      (with a base — only changed and new ones; none — skipped silently); its program not installed — «not run: <tool> not
      installed» (a line; `--json` — stderr), never a failure. A scanner that runs the repository's code (`runs_code`) —
      only with `--allow-run` (an audit — the user's «yes» to run that repository's code), else «not run: running the
      repository's code not allowed»; one that downloads (`network`) — only with `--network`, else «not run: <its
      `no_network` reason, default «no network permission»>», or offline (`offline`) on a cache already on this machine;
      `--host-keys` — a scanner's `host_args` appended (the user's «yes» to use this machine's tools and
      keys for that repository, e.g. its composer for private packages). Results: a rule in the scanner's `tags` — a finding with the
      catalog tag and level (`tools/findings/catalog.py` `tag_levels`; a configuration fact, as trivy's misconfigurations
      of a module's `scanners.json`); the rest — a candidate (a line «candidate — verify», `--json` — a hint row
      `{"hint": true, file, line, source, rule, what}`). Every text through `tools/guard/leaks.py` `redact`; the matched
      code is never copied. A pair of fragments (code duplication — the parser gives
      `other`): a candidate naming both places and the scanner's `hint`; dropped when both fragments match the slot
      `paths.domain` of the project's modules (repetition in the domain is allowed, `core/style.md`); with a base — kept
      when either fragment is in a changed file, the changed one first; `--cross` — `<dir>` holds several repositories
      (an audit's `repos/`): only scanners with `"cross": true` run, only pairs of two different repositories are kept. Output: lines `file:line: message (tag) 🪪
      <tool>:<rule>` as `tools/lint/greps.py` (the `lint` slot), summary `scan: findings: N; candidates: K; not run: M`;
      `--json` — findings (`tools/findings/findings.py`, source `scanner:<name>`) and hint rows. Exit: 0 — no findings;
      1 — findings (`--json` — always 0); 2 — bad arguments.

`scanners.json` — {"about", "scanners": [{"name", "tool" (the program, its `tools` entry in the module manifest),
"files": [globs, `*/x` — any depth], "cmd": [args; `{files}` — the files, `{dir}` — the root, `{out}` — a temporary
folder, `{DF}` — the framework], "cmd_base"?: [the same with a base — a scanner that walks the whole root otherwise,
given only the changed files], "ok": [exit codes], "format": a parser below, "tags": {rule: tag; a key with `*` — a
glob over the rule}, "timeout"?,
"per_dir"?: true — run once per folder holding a matched file, a file name (`go.mod`) — per nearest folder up holding
it (cwd and `{dir}` — that folder, `{files}` — its files; result paths — from the root; a folder under `testdata/`
— skipped; a folder that failed — a note «partial: <folder>: <cause>», the other folders' rows kept, all failed — «not
run»), "env"?: {variable: value},
"result"?: a file in `{out}` read instead of stdout, "runs_code"?, "network"?, "host_args"?: [args added with `--host-keys`], "cross"?: true — as above, "hint"?: a
text appended to every candidate (« — text»), or {key: text} — to the candidates of that rule or ref («; text»),
"downloads"?: what a `network` scanner downloads (the permission question of an audit's `tools` step),
"no_network"?: the «not run» reason without `--network`,
"offline"?: {"args": [appended without `--network`], "cache": [files, `~` and `$VAR` expanded, a path with an unset
variable skipped]} — without `--network` the scanner runs offline when one of the cache files exists, else «not run»,
"outside"?: true — run from a temporary folder with the root as the target (`{dir}`, `{files}` — absolute paths): the
repository's own config files of the tool are not read,
"notice"?: {a file in the scanned root: a note written when it exists (a repository file the tool honours)},
"always"?: true — without a base the scanner runs on any repository with files (it finds its targets itself), its
`files` gate only a run with a base,
"keys"?: [keys] — a JSON object output without any of them — «not run: no scan result in its output»,
"fail_if_empty"?: [exit codes] — such an exit with an empty output — «not run» with the last stderr line, not 0 findings,
"unconfirmed"?: a level — a [SECURITY] tag of this scanner is written at it with « (a scanner match, not confirmed)»
(a pattern match, `approaches/process/security.md#unconfirmed`)}]}. An exit outside `ok` — «not run» with the last
stderr line. A parser's row — {file, line, rule, what, key?: the finding's key (default `rule`),
label?: the text before `what` (default: a finding — `rule`, a candidate — none; '' — none), refs?: [tag map keys tried before the rule, as CWE ids],
extra?: {fields added to the finding}}, or {note}. Parsers: `hadolint` (`--format json`: a list of {file, line, code,
message}), `checkov` (`--output json`: one report or a list, `results.failed_checks` with {check_id, check_name, file_path,
file_line_range}), `gosec` (`-fmt=json`, never `-quiet`: `Issues` with {rule_id, details, file, line — `12` or
`12-14`}; `Golang errors` — a note «partial»), `jscpd` (`jscpd-report.json`: `duplicates` with {lines, firstFile, secondFile: {name, start,
end}}), `phpstan` (`--error-format=json`: `files` → {path: {messages: [{message, line, identifier}]}}; `errors` — a note
«partial»), `trivy` (`--format json`: `Results` → `Vulnerabilities` — rule the advisory, ref `vulnerability`, of a Go module
(`Type` gomod/gobinary, target go.mod/go.sum) `vulnerability-go`, key `<package> <advisory>`, `db` — the date of the database
next to the `offline` cache; `Misconfigurations` with `Status` FAIL — rule the check id, `AVD-KSV-0017` read as
`KSV017`), `semgrep` (`--json`: `results` — rule the check id, refs its CWE ids), `go-mod-tidy` (`go mod tidy -diff`: a
`require` line of go.mod the diff removes and adds nowhere, not `// indirect` — rule `unused`), `composer-unused`
(a module's wrapper script prints its JSON: `unused-packages` — rule `unused` at the line of `lines`), `knip`
(a module's wrapper script prints knip's JSON: `issues` → `dependencies`, `devDependencies` — rule `unused`; `failed` — a note
«partial»), `bandit` (`-f json`: `results` with {filename, line_number, test_id, issue_text, issue_cwe} — refs its CWE
id; `errors` — a note «partial»). A new format —
a parser here and a case in the proof `maintain/tools/check/lint-proof/scan.py`. Tests: `DF_SCAN_OUTPUT_<NAME>` — a
file with the scanner's output instead of running it (`-` of the name → `_`; the tool, permission and network checks skipped; `keys` checked).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "findings"))
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.insert(0, str(DF / "tools" / "guard"))
from findings import make, write  # noqa: E402
from leaks import redact  # noqa: E402

SKIP = {"node_modules", "vendor", ".git", ".jdi"}
PER_DIR_SKIP = {"testdata"}  # fixtures of tests (Go ignores them): a `per_dir` scanner does not run there
TIMEOUT = 600
WHAT = 240
NO_RUN = "not run: running the repository's code not allowed"
NO_NET = "no network permission"
NO_RESULT = "not run: no scan result in its output"
UNCONFIRMED = " (a scanner match, not confirmed)"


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


def parse_hadolint(out: str, s: dict | None = None) -> list[dict]:
    return [{"file": x.get("file", ""), "line": int(x.get("line") or 0), "rule": x.get("code", ""),
             "what": x.get("message", "")} for x in json.loads(out or "[]")]


def parse_checkov(out: str, s: dict | None = None) -> list[dict]:
    data = json.loads(out or "[]")
    rows = []
    for rep in data if isinstance(data, list) else [data]:
        for c in ((rep or {}).get("results") or {}).get("failed_checks") or []:
            rng = c.get("file_line_range") or [0]
            rows.append({"file": str(c.get("file_path", "")).lstrip("/"), "line": int(rng[0] or 0),
                         "rule": c.get("check_id", ""), "what": c.get("check_name", "")})
    return rows


def parse_gosec(out: str, s: dict | None = None) -> list[dict]:
    data = json.loads(out or "{}")
    rows = [{"file": x.get("file", ""), "line": int(str(x.get("line") or "0").split("-")[0] or 0),
             "rule": x.get("rule_id", ""), "what": x.get("details", "")} for x in data.get("Issues") or []]
    broken = data.get("Golang errors") or {}
    if broken:  # packages gosec could not load: offline, a dependency not in the module cache
        rows.append({"note": f"partial: {len(broken)} files or packages not loaded — dependencies not in the module cache"})
    return rows


def parse_jscpd(out: str, s: dict | None = None) -> list[dict]:
    rows = []
    for d in json.loads(out or "{}").get("duplicates") or []:
        a, b = d.get("firstFile") or {}, d.get("secondFile") or {}

        def frag(x: dict) -> dict:
            return {"file": x.get("name", ""), "line": int((x.get("startLoc") or {}).get("line") or x.get("start") or 0),
                    "end": int((x.get("endLoc") or {}).get("line") or x.get("end") or 0)}
        rows.append({**frag(a), "rule": "duplicate", "what": f"{d.get('lines', '?')} lines", "other": frag(b)})
    return rows


def parse_phpstan(out: str, s: dict | None = None) -> list[dict]:
    data, rows = json.loads(out or "{}"), []
    for f, v in (data.get("files") or {}).items():
        rows += [{"file": f, "line": int(m.get("line") or 0), "rule": m.get("identifier") or "phpstan",
                  "what": m.get("message", "")} for m in (v or {}).get("messages") or []]
    if data.get("errors"):  # general errors: an internal error, a child process failed — part of the code not analysed
        rows.append({"note": f"partial: {len(data['errors'])} general errors: {str(data['errors'][0])[:120]}"})
    return rows


def cache_files(s: dict) -> list[Path]:
    """The `offline` cache files of a scanner: `~` and `$VAR` expanded, a path with an unset variable skipped."""
    out = []
    for x in (s.get("offline") or {}).get("cache") or []:
        x = os.path.expanduser(os.path.expandvars(x))
        if "$" not in x:
            out.append(Path(x))
    return out


def trivy_db_date(s: dict | None) -> str:
    """The date of trivy's vulnerability database (`metadata.json` `UpdatedAt` beside a cache file, YYYY-MM-DD); '' —
    unknown."""
    for f in cache_files(s or {}):
        try:
            return str(json.loads((f.parent / "metadata.json").read_text(encoding="utf-8")).get("UpdatedAt", ""))[:10]
        except (OSError, ValueError, AttributeError):
            continue
    return ""


def check_id(m: dict) -> str:
    """`KSV017` of a trivy check (`ID` `KSV017` or `AVDID` `AVD-KSV-0017`)."""
    for raw in (m.get("ID"), m.get("AVDID")):
        mm = re.fullmatch(r"(?:AVD-)?([A-Z]+)-?0*(\d+)", str(raw or ""))
        if mm:
            return f"{mm.group(1)}{int(mm.group(2)):03d}"
    return str(m.get("ID") or m.get("AVDID") or "")


GO_TYPES, GO_FILES = ("gomod", "gobinary"), ("go.mod", "go.sum")  # trivy's Go module results


def parse_trivy(out: str, s: dict | None = None) -> list[dict]:
    data, rows = json.loads(out or "{}"), []
    db = trivy_db_date(s)  # the database date — next to each advisory (the report: «trivy, база от …»)
    for res in data.get("Results") or []:
        if not isinstance(res, dict):
            continue
        target = str(res.get("Target") or "")
        go = str(res.get("Type", "")) in GO_TYPES or target.rsplit("/", 1)[-1] in GO_FILES
        for v in res.get("Vulnerabilities") or []:
            what = (f"{v.get('PkgName', '?')} {v.get('InstalledVersion', '')}: {v.get('VulnerabilityID', '?')} "
                    f"({v.get('Severity', '?')}) {v.get('Title', '')}"
                    + (f"; fixed in {v['FixedVersion']}" if v.get("FixedVersion") else ""))
            rows.append({"file": target, "line": 0, "rule": str(v.get("VulnerabilityID", "")),
                         "refs": ["vulnerability-go" if go else "vulnerability"],
                         "key": f"{v.get('PkgName', '')} {v.get('VulnerabilityID', '')}", "label": "", "what": what,
                         "extra": {"db": db} if db else {}})
        for m in res.get("Misconfigurations") or []:
            if not isinstance(m, dict) or m.get("Status", "FAIL") != "FAIL":
                continue
            rows.append({"file": target, "line": int(((m.get("CauseMetadata") or {}).get("StartLine")) or 0),
                         "rule": check_id(m), "what": f"{m.get('Title', '')} — {m.get('Message', '')}"})
    return rows


def parse_semgrep(out: str, s: dict | None = None) -> list[dict]:
    rows = []
    for r in json.loads(out or "{}").get("results") or []:
        if not isinstance(r, dict):
            continue
        rule = str(r.get("check_id") or "")
        extra = r.get("extra") if isinstance(r.get("extra"), dict) else {}
        meta = extra.get("metadata") if isinstance(extra.get("metadata"), dict) else {}
        cwe = meta.get("cwe") if isinstance(meta.get("cwe"), list) else [meta.get("cwe") or ""]
        rows.append({"file": str(r.get("path") or ""), "line": int((r.get("start") or {}).get("line") or 0), "rule": rule,
                     "label": rule.rsplit(".", 1)[-1], "refs": re.findall(r"CWE-\d+", " ".join(map(str, cwe))),
                     "what": str(extra.get("message", ""))})  # `extra.lines` — the matched code: never copied
    return rows


REQUIRE = re.compile(r"^(?:require\s+)?([^\s()]+)\s+(v\S+)(\s*//.*)?$")


def parse_go_mod_tidy(out: str, s: dict | None = None) -> list[dict]:
    """`go mod tidy -diff`: a go.mod `require` line removed and added nowhere (a version change, a move to `// indirect`
    — still needed), not `// indirect` — `unused` at its old line."""
    removed, added, file, line = {}, set(), "", 0
    for x in (out or "").splitlines():
        if x.startswith("--- ") or x.startswith("+++ "):
            name = x[4:].split("\t")[0].strip()
            file = name if name != "/dev/null" and x.startswith("--- ") else file
            continue
        hunk = re.match(r"^@@ -(\d+)", x)
        if hunk:
            line = int(hunk.group(1))
            continue
        if not file.endswith("go.mod"):
            continue
        m = REQUIRE.match(x[1:].strip()) if x[:1] in "+-" else None
        if x.startswith("-"):
            if m and "indirect" not in (m.group(3) or ""):
                removed.setdefault(m.group(1), (line, m.group(2)))
            line += 1
        elif x.startswith("+"):
            if m:
                added.add(m.group(1))
        else:
            line += 1
    return [{"file": "go.mod", "line": ln, "rule": "unused", "key": mod,
             "what": f"{mod} {ver} — no package of the module imports it: `go mod tidy` removes it"}
            for mod, (ln, ver) in removed.items() if mod not in added]


def parse_composer_unused(out: str, s: dict | None = None) -> list[dict]:
    """composer-unused JSON (a module's wrapper script): `unused-packages` — `unused` at the package's line of composer.json;
    used, ignored, zombie exclusions — not findings."""
    data = json.loads(out or "{}")
    at = data.get("lines") or {}
    return [{"file": "composer.json", "line": int(at.get(n) or 0), "rule": "unused", "key": str(n),
             "what": f"{n} — no PHP file of the project uses its symbols: composer-unused"}
            for n in data.get("unused-packages") or []]


def parse_knip(out: str, s: dict | None = None) -> list[dict]:
    """knip JSON (a module's wrapper script): `issues` → `dependencies`, `devDependencies` — `unused` at the package's
    line of its package.json; `failed` — a note «partial»."""
    data, rows = json.loads(out or "{}"), []
    for row in data.get("issues") or []:
        for kind in ("dependencies", "devDependencies"):
            rows += [{"file": str(row.get("file", "")), "line": int(x.get("line") or 0), "rule": "unused",
                      "key": str(x.get("name", "")), "what": f"{x.get('name', '?')} ({kind}) — no file of the project "
                      "imports it: knip"} for x in row.get(kind) or [] if isinstance(x, dict)]
    if data.get("failed"):
        rows.append({"note": f"partial: {len(data['failed'])} workspaces not analysed: {str(data['failed'][0])[:120]}"})
    return rows


def parse_bandit(out: str, s: dict | None = None) -> list[dict]:
    """bandit `-f json`: `results` with {filename, line_number, test_id, issue_text, issue_cwe}; `errors` — a note
    «partial» (a file bandit could not parse)."""
    data = json.loads(out or "{}")
    rows = [{"file": str(x.get("filename", "")).removeprefix("./"), "line": int(x.get("line_number") or 0),
             "rule": x.get("test_id", ""), "what": x.get("issue_text", ""),
             "refs": [f"CWE-{(x.get('issue_cwe') or {}).get('id')}"] if (x.get("issue_cwe") or {}).get("id") else []}
            for x in data.get("results") or []]
    if data.get("errors"):
        rows.append({"note": f"partial: {len(data['errors'])} files not parsed: {str(data['errors'][0].get('filename', ''))[:120]}"})
    return rows


PARSE = {"hadolint": parse_hadolint, "checkov": parse_checkov, "gosec": parse_gosec, "jscpd": parse_jscpd,
         "phpstan": parse_phpstan, "trivy": parse_trivy, "semgrep": parse_semgrep, "go-mod-tidy": parse_go_mod_tidy,
         "composer-unused": parse_composer_unused, "knip": parse_knip, "bandit": parse_bandit}


def parsed(s: dict, text: str) -> tuple[list[dict] | None, str]:
    """The parser's rows; an output without the scanner's `keys` — None and the reason."""
    if s.get("keys"):
        try:
            data = json.loads(text) if text.strip() else None
        except ValueError:
            data = None
        if not isinstance(data, dict) or not any(k in data for k in s["keys"]):
            return None, NO_RESULT
    return PARSE[s["format"]](text, s), ""


def last_line(text: str) -> str:
    return redact(" ".join(((text or "").strip().splitlines() or [""])[-1].split()))[0][:160]


def folders(s: dict, root: Path, files: list[str]) -> dict[str, list[str]]:
    """{folder from the root ('' — the root): its files}: one run for a scanner without `per_dir`; with it — files
    under PER_DIR_SKIP folders left out."""
    per = s.get("per_dir")
    if not per:
        return {"": files}
    out: dict[str, list[str]] = {}
    for f in files:
        if PER_DIR_SKIP & set(f.split("/")[:-1]):  # a test fixture module: not a project of the repository
            continue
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
    fake = os.environ.get(f"DF_SCAN_OUTPUT_{s['name'].upper().replace('-', '_')}")
    if fake is not None:
        return parsed(s, Path(fake).read_text(encoding="utf-8"))
    if s.get("runs_code") and not allow_run:
        return None, NO_RUN
    if not shutil.which(s["tool"]):
        return None, f"not run: {s['tool']} not installed"
    extra: list[str] = []
    if s.get("network") and not network:
        if not s.get("offline") or not any(f.is_file() for f in cache_files(s)):
            return None, f"not run: {s.get('no_network') or NO_NET}"
        extra = list(s["offline"].get("args") or [])
    rows: list[dict] = []
    failed: list[tuple[str, str]] = []  # (folder, the reason) of a per-folder run that did not run
    dirs = folders(s, root, files)
    for d, mine in dirs.items():
        got, why = run_dir(root, s, d, mine, base, extra, host_keys)
        if got is None:
            failed.append((d or ".", why.removeprefix("not run: ")))
            continue
        rows += got
    if dirs and len(failed) == len(dirs):  # nothing ran: not 0 findings
        return None, (f"not run: {failed[0][1]}" if len(dirs) == 1
                      else f"not run: {len(failed)} folders failed — {failed[0][0]}: {failed[0][1]}")
    rows += [{"note": f"partial: {d}: {why}"} for d, why in failed]
    return rows, ""


def run_dir(root: Path, s: dict, d: str, mine: list[str], base: str, extra: list[str],
            host_keys: bool) -> tuple[list[dict] | None, str]:
    """One run of a scanner in the folder `d` from the root ('' — the root): (rows with paths from the root, or None and
    the «not run» reason)."""
    target = root / d if d else root
    rows: list[dict] = [{"note": n} for f, n in (s.get("notice") or {}).items() if (target / f).is_file()]
    with tempfile.TemporaryDirectory(prefix="jdi-scan-") as out:
        cwd = Path(out) if s.get("outside") else target
        cmd = []
        for a in s.get("cmd_base") if base and s.get("cmd_base") else s["cmd"]:
            cmd += ([str(target / f) for f in mine] if s.get("outside") else mine) if a == "{files}" else [
                a.replace("{dir}", str(target)).replace("{out}", out).replace("{DF}", str(DF))]
        cmd += extra + (s.get("host_args") or [] if host_keys else [])
        try:
            p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=s.get("timeout", TIMEOUT),
                               check=False, env={**os.environ, **(s.get("env") or {})})
        except subprocess.TimeoutExpired:
            return None, f"not run: {s['name']} — over {s.get('timeout', TIMEOUT)} s"
        if p.returncode not in s.get("ok", [0, 1]) or (p.returncode in s.get("fail_if_empty", [])
                                                       and not p.stdout.strip()):
            last = last_line(p.stderr)
            return None, f"not run: {s['name']} — exit {p.returncode}" + (f": {last}" if last else "")
        try:
            text = (Path(out) / s["result"]).read_text(encoding="utf-8") if s.get("result") else p.stdout
        except OSError:
            text = ""  # no report file — nothing found
        try:
            got, why = parsed(s, text)
        except (ValueError, AttributeError, TypeError) as e:
            return None, f"not run: {s['name']} — output not parsed: {redact(str(e))[0][:120]}"
        if got is None:
            last = last_line(p.stderr)
            return None, why + (f" ({last})" if last else "")
    for r in got:
        for x in (r, r.get("other")):
            if x and x.get("file") and d:
                x["file"] = os.path.normpath(os.path.join(target, x["file"]))  # relative to the run's folder
    return rows + got, ""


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
    what = f"{text(r['what'])} duplicated with {b['file']}:{b['line']}-{b['end']} (here {a['line']}-{a['end']})"
    return {"file": a["file"], "line": a["line"], "rule": r["rule"], "what": what + hint_of(s, [r["rule"]])}


def hint_of(s: dict, keys: list[str]) -> str:
    """The scanner's `hint` for a candidate: a text — « — text» for every one, {key: text} — «; text» for a candidate
    whose refs or rule is that key."""
    h = s.get("hint")
    if isinstance(h, dict):
        return next((f"; {h[k]}" for k in keys if h.get(k)), "")
    return f" — {h}" if h else ""


def text(x) -> str:
    """A scanner's text for people: one line, secret values masked, bounded."""
    return redact(" ".join(str(x or "").split()))[0][:WHAT]


def tag_of(s: dict, r: dict) -> str | None:
    """The catalog tag of a row: its `refs`, then the rule, then a glob key (`*`) of the scanner's `tags`."""
    tags = s.get("tags") or {}
    for k in [*(r.get("refs") or []), r["rule"]]:
        if tags.get(k):
            return tags[k]
    return next((t for k, t in tags.items() if "*" in k and fnmatch.fnmatchcase(r["rule"], k)), None)


def scan(root: Path, only: str, base: str, allow_run: bool = False, network: bool = False,
         cross: bool = False, host_keys: bool = False) -> tuple[list[dict], list[dict], list[str]]:
    """(findings, hints, notes)."""
    from catalog import tag_levels  # noqa: PLC0415 — the catalog levels
    levels = tag_levels(DF)
    files = all_files(root, base, walk=cross)
    found, hints, notes = [], [], []
    domain = None
    for _, s in scanners(only):
        if cross and not s.get("cross"):
            continue
        mine = [f for f in files if any(match(f, g) for g in s.get("files") or [])]
        if not mine and s.get("always") and not base and not cross:
            mine = files  # a scanner of the whole root: its `files` gate only a run with a base
        if not mine:
            continue
        rows, why = run_one(root, s, mine, base, allow_run, network, host_keys)
        if rows is None:
            notes.append(f"{s['name']}: {why}")
            continue
        keep = set(mine)
        for r in rows:
            if "note" in r:
                notes.append(f"{s['name']}: {text(r['note'])}")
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
            tag, what = tag_of(s, r), text(r["what"])
            label = r.get("label", r["rule"] if tag in levels else "")  # a candidate names its rule in its own field
            what = f"{label}: {what}" if label else what
            if tag in levels:
                level = levels[tag]
                if level == "[SECURITY]" and s.get("unconfirmed"):
                    level, what = s["unconfirmed"], what + UNCONFIRMED
                found.append({**make(tag, level, f"scanner:{s['name']}", what, file=f, line=r["line"],
                                     key=r.get("key") or r["rule"], project=root), **(r.get("extra") or {})})
            else:
                hints.append({"hint": True, "file": f, "line": r["line"], "source": f"scanner:{s['name']}",
                              "rule": r["rule"], "what": what + hint_of(s, [*(r.get("refs") or []), r["rule"]])})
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
