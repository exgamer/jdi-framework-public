#!/usr/bin/env python3
"""Machine requirements of a project's modules: check each program, offer to install the missing ones.

  doctor.py <project> [--fix] [--yes] [--maintainer]
  doctor.py --table

Tools — field `tools` of the manifests in the chains of the project's modules (`.jdi/modules.json`, else detection; no
runtime in the list — the default one) plus `core/tools.json`; `--maintainer` — also `maintain/tools.json` (repository
only). Field format — `core/modules.md`, «Module». A name in several places — one row: required if any says so, the
highest `min`. Row state: `present`, `missing`, `old` (version below `min`), `not ready` (`ready.check` fails),
`by hand` (no `check`). A problem row prints its install command for this OS (`macos`, `linux`; `JDI_OS` overrides) or
the url; `not ready` — its `fix`.
`--fix` — for a missing or old tool with a command for this OS: in a terminal asks `[y/N]` per tool and runs it on «y»;
`--yes` or stdin not a terminal — never installs, prints the commands. `--table` — the Markdown table of all tools of
all modules (INSTALL.md, «Requirements»; `maintain/tools/check/docs.py` compares).
The wizard (`tools/install/wizard.py`, step «Requirements») calls `rows`, `print_rows` and `fix` for its planned list.
An installed project (`.jdi/framework`) — also the runtime's read-only `check` (slot `runtime.install`): hooks in place,
current and answering; its lines other than ok are printed.
Exit: 0 — every required tool present; 1 — a required one missing, old or not ready, or the runtime check failed; 2 — bad
arguments.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "modules"))
from manifest import chain, manifests, project_modules  # noqa: E402

CORE = ROOT / "core" / "tools.json"
MAINTAINER = ROOT / "maintain" / "tools.json"
PROBLEM = ("missing", "old", "not ready")
TIMEOUT = 20


def os_key() -> str:
    return os.environ.get("JDI_OS") or {"Darwin": "macos", "Linux": "linux"}.get(platform.system(), "")


_MANAGED = []


def pip_managed() -> bool:
    """`python3` on PATH is externally managed (PEP 668: Homebrew, Debian) — a plain `pip install` is refused."""
    if not _MANAGED:
        probe = ("import os, sys, sysconfig; "
                 "print(os.path.exists(os.path.join(sysconfig.get_path('stdlib'), 'EXTERNALLY-MANAGED')), "
                 "sys.prefix != sys.base_prefix)")
        try:
            out = subprocess.run(["python3", "-c", probe], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        _MANAGED.append(managed_from(out))
    return _MANAGED[0]


def managed_from(probe_out: str) -> bool:
    """The probe's «<marker> <venv>»: the marker counts outside a venv only — pip in a venv ignores it and refuses `--user`."""
    return probe_out.split() == ["True", "False"]


PIP = "python3 -m pip install "
PIP_MANAGED_NOTE = "Python is externally managed (PEP 668): pip installs into the user's folder; or use a venv"


def install_cmd(t, managed=None) -> str:
    """Install command of tool `t` for this OS; `python3 -m pip install` under PEP 668 — with `--user --break-system-packages`."""
    cmd = t.get("install", {}).get(os_key(), "")
    if PIP in cmd and (pip_managed() if managed is None else managed):
        cmd = cmd.replace(PIP, PIP + "--user --break-system-packages ")
    return cmd


def tools_of(path: Path) -> list:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("tools", [])
    except (OSError, ValueError):
        return []


def module_names(project, allm) -> list:
    """Project modules with their chains; no runtime among them — the default runtime."""
    names, _ = project_modules(project, allm)
    if not any(allm.get(n, {}).get("kind") == "runtime" for n in names):
        names += [n for n, m in allm.items() if m.get("kind") == "runtime" and m.get("default")]
    return names


def collect(names, allm, maintainer=False) -> list:
    """[(tool, [owners])] merged by name over the core, the chains of `names` and (maintainer) `maintain/tools.json`."""
    sources = [("core", t) for t in tools_of(CORE)]
    for n in dict.fromkeys(x for name in names if name in allm for x in chain(name, allm)):
        sources += [(n, t) for t in allm[n].get("tools", []) if isinstance(t, dict)]
    if maintainer:
        sources += [("maintainer", t) for t in tools_of(MAINTAINER)]
    merged = {}
    for owner, t in sources:
        if t.get("name") not in merged:
            merged[t["name"]] = (dict(t), [owner])
            continue
        have, owners = merged[t["name"]]
        owners.append(owner)
        have["required"] = bool(have.get("required")) or bool(t.get("required"))
        if t.get("min") and (not have.get("min") or vtuple(t["min"]) > vtuple(have["min"])):
            have["min"], have["version"], have["check"] = t["min"], t.get("version", have.get("version")), t.get("check", have.get("check"))
    return list(merged.values())


def vtuple(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def sh(cmd: str):
    try:
        cmd = cmd.replace("{DF}", str(ROOT))  # a framework script as the check
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def state(t: dict):
    """(state, found version or '')."""
    if not t.get("check"):
        return "by hand", ""
    code, out = sh(t["check"])
    if code != 0:
        return "missing", ""
    m = re.search(t["version"], out) if t.get("version") else None
    ver = m.group(1) if m else ""
    if t.get("min") and ver and vtuple(ver) < vtuple(t["min"]):
        return "old", ver
    if t.get("ready", {}).get("check") and sh(t["ready"]["check"])[0] != 0:
        return "not ready", ver
    return "present", ver


def rows(names, allm, maintainer=False) -> list:
    """[{tool, owners, state, version}] for modules `names` (their chains are added)."""
    out = []
    for t, owners in collect(names, allm, maintainer):
        st, ver = state(t)
        out.append({"tool": t, "owners": owners, "state": st, "version": ver})
    return out


def hint(r) -> str:
    t = r["tool"]
    if r["state"] == "not ready":
        return f"fix: {t['ready'].get('fix', '')}"
    cmd = install_cmd(t)
    if cmd:
        return f"install: {cmd}" + (f" ({PIP_MANAGED_NOTE})" if PIP + "--user" in cmd else "")
    url = t.get("install", {}).get("url")
    return f"install by hand: {url}" if url else "install by hand"


def print_rows(rs, say=print):
    w = max([len(r["tool"]["name"]) for r in rs] + [4])
    for r in rs:
        t = r["tool"]
        need = f"≥{t['min']}" if t.get("min") else ""
        ver = r["version"] + (f" (need {need})" if r["state"] == "old" else "")
        say(f"{t['name']:<{w}}  {r['state']:<9}  {'required' if t.get('required') else 'optional':<8}  "
            f"{ver or need or '-':<10}  {', '.join(r['owners'])}: {t.get('why', '')}")
        if r["state"] in PROBLEM or r["state"] == "by hand" and t.get("required"):
            say(f"{'':<{w}}  → {hint(r)}")


def failing(rs) -> list:
    return [r["tool"]["name"] for r in rs if r["tool"].get("required") and r["state"] in PROBLEM]


def fix(rs, ask=None, say=print):
    """Install missing/old tools that have a command for this OS: `ask(question) -> bool`; None — print commands only."""
    for r in rs:
        t = r["tool"]
        cmd = install_cmd(t)
        if r["state"] not in ("missing", "old") or not cmd:
            continue
        if ask is None:
            say(f"not installed (no questions): {cmd}")
            continue
        if not ask(f"install {t['name']}: {cmd}?"):
            say(f"skipped {t['name']}")
            continue
        code = subprocess.run(cmd, shell=True).returncode
        if code != 0:
            say(f"{t['name']}: install failed (code {code})")
            continue
        r["state"], r["version"] = state(t)
        say(f"{t['name']}: " + ("installed" if r["state"] == "present" else f"still {r['state']}"))


def tty_ask(question: str) -> bool:
    sys.stdout.write(f"{question} [y/N] ")
    sys.stdout.flush()
    line = sys.stdin.readline()
    return line.strip().lower() in ("y", "yes")


def table() -> str:
    """Markdown table of all tools of the core and all modules (INSTALL.md, «Requirements»)."""
    allm = manifests()
    seen = {}
    for owner, ts in [("core", tools_of(CORE))] + [(n, m.get("tools", [])) for n, m in sorted(allm.items())] \
            + [("maintainer", tools_of(MAINTAINER))]:
        for t in ts:
            seen.setdefault(t["name"], []).append((owner, t))
    out = ["| Tool | Modules | Required | Why | Install (macOS / URL) |", "|---|---|---|---|---|"]
    for name, items in seen.items():
        owners = ", ".join(o for o, _ in items)
        req = "yes" if any(t.get("required") for _, t in items) else "no"
        mins = [(o, t["min"]) for o, t in items if t.get("min")]
        why = "; ".join(dict.fromkeys(t.get("why", "") for _, t in items)).replace("|", "\\|")
        inst = items[0][1].get("install", {})
        how = (inst.get("macos") or inst.get("url", "")).replace("|", "\\|")
        label = f"`{name}`" + (f" ≥ {mins[0][1]}" if mins else "") \
            + "".join(f" ({o} ≥ {v})" for o, v in mins[1:] if v != mins[0][1])
        out.append(f"| {label} | {owners} | {req} | {why} | `{how}` |".replace("``", ""))
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?")
    ap.add_argument("--fix", action="store_true", help="offer to install missing tools (terminal only)")
    ap.add_argument("--yes", action="store_true", help="no questions: never install, print the commands")
    ap.add_argument("--maintainer", action="store_true", help="also the framework maintainer's tools")
    ap.add_argument("--table", action="store_true", help="Markdown table of all modules' tools")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if a.table:
        print(table())
        return 0
    if not a.project or not Path(a.project).is_dir():
        print(f"doctor: no project folder {a.project or ''}".rstrip(), file=sys.stderr)
        return 2
    allm = manifests()
    try:
        names = module_names(Path(a.project), allm)
        rs = rows(names, allm, a.maintainer)
    except (ValueError, KeyError) as e:
        print(f"doctor: {e}", file=sys.stderr)
        return 2
    print(f"requirements — modules: {', '.join(names) or 'none'}; os: {os_key() or 'unknown'}")
    print_rows(rs)
    if a.fix:
        fix(rs, tty_ask if sys.stdin.isatty() and not a.yes else None)
    bad = failing(rs)
    print(f"required missing: {', '.join(bad)}" if bad else "required: all present")
    broken = runtime_check(Path(a.project))
    return 1 if bad or broken else 0


def runtime_check(project: Path) -> bool:
    """An installed project (`.jdi/framework`): the runtime's `check` (slot `runtime.install`, read-only) — its lines
    other than ok; True — a FAIL."""
    if not (project / ".jdi" / "framework").is_dir():
        return False
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "modules" / "runtime.py"), "check", str(project)],
                       capture_output=True, text=True)
    lines = [ln for ln in (r.stdout + r.stderr).splitlines() if not ln.startswith("ok ")]
    failed = r.returncode == 1
    print("runtime — installed hooks:" + ("" if lines or failed else " ok"))
    for ln in lines or ["FAIL    the check exited 1 without a reason"] * failed:
        print(f"  {ln}")
    return failed


if __name__ == "__main__":
    sys.exit(main())
