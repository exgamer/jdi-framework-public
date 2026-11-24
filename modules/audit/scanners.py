"""External scanners of the system audit — trivy and semgrep, both optional (a library of `audit.py scan`).

Both download data from the network (`DOWNLOADS`) — trivy its vulnerability database, semgrep its rules: with the
permission asked after pin (`audit.py scan --scanners-network`) they do; without it trivy runs offline on a database already in its cache
(`--skip-db-update --skip-java-db-update --skip-check-update --offline-scan`, the built-in misconfiguration checks) or
is «not run: no permission to download the vulnerability database», semgrep is «not run: no permission to fetch rules».
Not installed — «not installed»; the user declined to install it (`audit.py tools --declined`) — `audit.py scan` writes
«not installed — the user's refusal».
- trivy — `trivy fs --scanners vuln,misconfig` (vulnerable packages and misconfigurations of Dockerfiles, Kubernetes,
  Helm, Terraform; secrets — off: they are `tools/guard/leaks.py`'s), JSON; run from the run's `scan/` folder with the
  clone as the target — a `trivy.yaml` or `.trivyignore` of the repository is not read; inline `trivy:ignore` comments
  of the repository's files are honoured by trivy (no flag turns them off);
- semgrep — `semgrep scan --config p/default --metrics off --disable-nosem` (`nosemgrep` comments of the repository do
  not hide results), JSON, from the run's `scan/` folder with the clone as the target; a `.semgrepignore` of the
  repository — no reliable flag ignores it: when the clone has one, a «Not checked» line names it.
Not installed, a timeout, an error exit, an unreadable output — a «not run» note, never a failure. Results → catalog tags
by `scanner-tags.json` next to this file (the only place of the mapping; level — the catalog's, `score.py` `tag_levels`):
a mapped result — a finding (`tools/findings`, source `scanner:trivy|semgrep`), the rest — a hint `{file, line, source,
rule, what}` for the agents; a trivy vulnerability of a Go module — a hint (`vulnerability_hint_types`: the Go slot
`deps.audit`, govulncheck, finds only the vulnerabilities the code reaches — the catalog's `dependency-risk`). Texts go
through `leaks.redact`; the matched code is never copied.
Library: `run_trivy`, `run_semgrep`, `from_trivy`, `from_semgrep`, `table`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "findings"))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "guard"))
from findings import make  # noqa: E402
from leaks import redact  # noqa: E402

TIMEOUT = 900
WHAT = 240  # characters of a finding's or a hint's text
TRIVY = ["trivy", "fs", "--scanners", "vuln,misconfig", "--format", "json", "--quiet"]
TRIVY_OFFLINE = ["--skip-db-update", "--skip-java-db-update", "--skip-check-update", "--offline-scan"]
SEMGREP = ["semgrep", "scan", "--config", "p/default", "--json", "--quiet", "--metrics", "off", "--disable-version-check",
           "--disable-nosem"]
FLAG = "`audit.py scan --scanners-network`"
NO_DB = f"not run: no permission to download the vulnerability database ({FLAG})"
NO_RULES = f"not run: no permission to fetch rules ({FLAG})"
DOWNLOADS = {"trivy": "its vulnerability database", "semgrep": "its rules from the registry"}  # asked with the install


def table() -> dict:
    return json.loads((HERE / "scanner-tags.json").read_text(encoding="utf-8"))


def text(s) -> str:
    return redact(re.sub(r"\s+", " ", str(s or "")).strip())[0][:WHAT]


OK_EXIT = {"trivy": (0,), "semgrep": (0, 1)}  # trivy without `--exit-code`: 1 — an error; semgrep: 1 — findings
KEYS = {"trivy": ("SchemaVersion", "Results"), "semgrep": ("results",)}  # an output without them — not a scan result


def _run(cmd: list[str], cwd: Path, name: str, rid: str, notes: list[str]) -> dict | None:
    """The tool's JSON; an exit outside OK_EXIT, an empty output or one without KEYS — a «not run» note with the last
    stderr line (masked, bounded), None."""
    exe = shutil.which(cmd[0])
    if not exe:
        notes.append(f"{rid}: {name} — not installed")
        return None
    try:
        p = subprocess.run([exe, *cmd[1:]], cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        notes.append(f"{rid}: {name} — not run: over {TIMEOUT} s")
        return None
    except OSError as e:
        notes.append(f"{rid}: {name} — not run: {text(e)}")
        return None
    last = text((p.stderr.strip().splitlines() or [""])[-1])
    if p.returncode not in OK_EXIT.get(name, (0,)):
        notes.append(f"{rid}: {name} — not run (exit {p.returncode}): {last}")
        return None
    try:
        data = json.loads(p.stdout) if p.stdout.strip() else None
    except ValueError:
        data = None
    if not isinstance(data, dict) or not any(k in data for k in KEYS.get(name, ())):
        notes.append(f"{rid}: {name} — not run: no scan result in its output" + (f" ({last})" if last else ""))
        return None
    return data


def trivy_dirs() -> list[Path]:
    """trivy's cache folders: `TRIVY_CACHE_DIR`, the user cache folder, `~/.cache`."""
    home = Path.home()
    dirs = [os.environ.get("TRIVY_CACHE_DIR", ""), str(home / "Library" / "Caches" / "trivy"),
            os.path.join(os.environ.get("XDG_CACHE_HOME", ""), "trivy") if os.environ.get("XDG_CACHE_HOME") else "",
            str(home / ".cache" / "trivy")]
    return [Path(d) for d in dirs if d]


def trivy_db() -> bool:
    """A vulnerability database in trivy's cache."""
    return any((d / "db" / "trivy.db").is_file() for d in trivy_dirs())


def trivy_db_date() -> str:
    """The date of trivy's vulnerability database (`db/metadata.json` `UpdatedAt`, YYYY-MM-DD); '' — unknown."""
    for d in trivy_dirs():
        try:
            return str(json.loads((d / "db" / "metadata.json").read_text(encoding="utf-8")).get("UpdatedAt", ""))[:10]
        except (OSError, ValueError, AttributeError):
            continue
    return ""


def installed(name: str, rid: str, notes: list[str]) -> bool:
    if shutil.which(name):
        return True
    notes.append(f"{rid}: {name} — not installed")
    return False


def run_trivy(clone: Path, rid: str, notes: list[str], cwd: Path, network: bool) -> dict | None:
    if not installed("trivy", rid, notes):
        return None
    if not network and not trivy_db():
        notes.append(f"{rid}: trivy — {NO_DB}")
        return None
    return _run([*TRIVY, *([] if network else TRIVY_OFFLINE), str(clone)], cwd, "trivy", rid, notes)


def run_semgrep(clone: Path, rid: str, notes: list[str], cwd: Path, network: bool) -> dict | None:
    if not installed("semgrep", rid, notes):
        return None
    if not network:
        notes.append(f"{rid}: semgrep — {NO_RULES}")
        return None
    if (clone / ".semgrepignore").is_file():
        notes.append(f"{rid}: semgrep — the repository's .semgrepignore is honoured: the files it names are not scanned")
    return _run([*SEMGREP, str(clone)], cwd, "semgrep", rid, notes)


def rel(path, clone: Path) -> str:
    p = str(path or "")
    root = str(clone).rstrip("/") + "/"
    if p.startswith(root):
        p = p[len(root):]
    return p[2:] if p.startswith("./") else p


def check_id(m: dict) -> str:
    """`KSV017` of a trivy check (`ID` `KSV017` or `AVDID` `AVD-KSV-0017`)."""
    for raw in (m.get("ID"), m.get("AVDID")):
        mm = re.fullmatch(r"(?:AVD-)?([A-Z]+)-?0*(\d+)", str(raw or ""))
        if mm:
            return f"{mm.group(1)}{int(mm.group(2)):03d}"
    return str(m.get("ID") or m.get("AVDID") or "")


def from_trivy(data: dict, clone: Path, tab: dict, levels: dict) -> tuple[list[dict], list[dict]]:
    found, hints = [], []
    conf = tab.get("trivy", {})
    db = trivy_db_date()  # the database date — next to each advisory (the report: «trivy, база от …»)
    for res in data.get("Results") or []:
        if not isinstance(res, dict):
            continue
        target = rel(res.get("Target"), clone)
        go = str(res.get("Type", "")) in conf.get("vulnerability_hint_types", []) \
            or Path(target).name in conf.get("vulnerability_hint_files", [])
        for v in res.get("Vulnerabilities") or []:
            tag = None if go else conf.get("vulnerability")
            what = (f"{v.get('PkgName', '?')} {v.get('InstalledVersion', '')}: {v.get('VulnerabilityID', '?')} "
                    f"({v.get('Severity', '?')}) {v.get('Title', '')}"
                    + (f"; fixed in {v['FixedVersion']}" if v.get("FixedVersion") else ""))
            if tag in levels:
                found.append({**make(tag, levels[tag], "scanner:trivy", text(what), file=target,
                                     key=f"{v.get('PkgName', '')} {v.get('VulnerabilityID', '')}", project=clone),
                              **({"db": db} if db else {})})
            else:
                hints.append({"file": target, "line": 0, "source": "scanner:trivy", "rule": v.get("VulnerabilityID", ""),
                              "what": text(what + ("; Go — reached or not: govulncheck (slot deps.audit)" if go else ""))})
        for m in res.get("Misconfigurations") or []:
            if not isinstance(m, dict) or m.get("Status", "FAIL") != "FAIL":
                continue
            cid = check_id(m)
            line = int(((m.get("CauseMetadata") or {}).get("StartLine")) or 0)
            what = f"{cid}: {m.get('Title', '')} — {m.get('Message', '')}"
            tag = conf.get("misconfig", {}).get(cid)
            if tag in levels:
                found.append(make(tag, levels[tag], "scanner:trivy", text(what), file=target, line=line, key=cid,
                                  project=clone))
            else:
                hints.append({"file": target, "line": line, "source": "scanner:trivy", "rule": cid, "what": text(what)})
    return found, hints


def from_semgrep(data: dict, clone: Path, tab: dict, levels: dict) -> tuple[list[dict], list[dict]]:
    found, hints = [], []
    conf = tab.get("semgrep", {})
    for r in data.get("results") or []:
        if not isinstance(r, dict):
            continue
        rule = str(r.get("check_id") or "")
        extra = r.get("extra") if isinstance(r.get("extra"), dict) else {}
        meta = extra.get("metadata") if isinstance(extra.get("metadata"), dict) else {}
        cwes = re.findall(r"CWE-\d+", " ".join(map(str, meta.get("cwe") if isinstance(meta.get("cwe"), list)
                                                   else [meta.get("cwe") or ""])))
        tag = next((conf.get("cwe", {})[c] for c in cwes if c in conf.get("cwe", {})), None)
        tag = tag or next((t for k, t in conf.get("rules", {}).items() if k in rule), None)
        file = rel(r.get("path"), clone)
        line = int((r.get("start") or {}).get("line") or 0)
        what = f"{rule.rsplit('.', 1)[-1]}: {extra.get('message', '')}"
        if tag in levels:
            level = levels[tag]
            if level == "[SECURITY]":
                level = conf.get("unconfirmed_level", "[WARNING]")
                what = f"{what} (a scanner match, not confirmed)"
            found.append(make(tag, level, "scanner:semgrep", text(what), file=file, line=line, key=rule, project=clone))
        else:
            hints.append({"file": file, "line": line, "source": "scanner:semgrep", "rule": rule, "what": text(what)})
    return found, hints
