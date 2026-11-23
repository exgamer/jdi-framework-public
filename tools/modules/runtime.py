#!/usr/bin/env python3
"""Install the runtime into a project — `runtime.install` slot of the runtime module (core/modules.md, «Slots»): hooks,
stops before action, permissions. Called by `install.sh`; the core does not know the runtime module's path.

  runtime.py install <project>     — slot commands with <action> = install
  runtime.py uninstall <project>   — same with uninstall
  runtime.py check <project>       — same with check: read-only, the installed runtime is in place and its hooks answer

Also a library: `request(project)` — slot `runtime.request` of the project runtimes (`tools/models/models.py`,
`tools/context/pack.py`).
Runtime module — kind=runtime from the project list (`.jdi/modules.json`), without a list — the one with `default: true`.
Exit code: 0; 1 — a command failed (check: a FAIL line); 2 — the runtime has no runtime.install slot (printed: nothing to install).
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifest import ROOT, manifests, project_modules  # noqa: E402
from terms import forms  # noqa: E402


def project_runtimes(project, allm=None) -> list[str]:
    """Runtime modules of the project list; no list — the one with `default: true`."""
    allm = allm or manifests()
    names, _ = project_modules(project, allm)
    return [n for n in names if allm.get(n, {}).get("kind") == "runtime"] or \
        [n for n, m in allm.items() if m.get("kind") == "runtime" and m.get("default")]


def fill(cmd: str, project, action: str = "") -> str:
    """A slot command with `{DF}`, `<action>` and `<project root>` filled in."""
    c = cmd.split("  #")[0].strip().replace("{DF}", shlex.quote(str(ROOT)))
    for f in forms("placeholder.action"):
        c = c.replace(f, action)
    for f in forms("placeholder.project"):
        c = c.replace(f, shlex.quote(str(Path(project).resolve())))
    return c


def request(project) -> list[dict]:
    """Slot `runtime.request` of each project runtime: [{"runtime", "base", "tools", "mcp", "skills", "other", "load",
    "server_models", "address"}]; a runtime without the slot or a failed command — not in the list."""
    allm = manifests()
    out = []
    for n in project_runtimes(project, allm):
        for c in allm[n].get("slots", {}).get("runtime.request", [])[:1]:
            try:
                r = subprocess.run(["sh", "-c", fill(c, project)], capture_output=True, text=True, timeout=60)
                d = json.loads(r.stdout.strip().split("\n")[-1]) if r.returncode == 0 else None
            except (ValueError, subprocess.TimeoutExpired):
                d = None
            if isinstance(d, dict):
                out.append({"runtime": n, **d})
    return out


MCP_CHARS = 20000  # tool schemas of an MCP server without `schema_chars` in its module (one server ~ 10–75 tools)
MCP_TOOLS = 30  # tools of an MCP server without `tools` in its module


def mcp_data(names) -> dict[str, dict]:
    """{server: {"schema_chars", "tools", "instructions_chars"}} for server names, from slot `mcp.servers` of all modules;
    absent — MCP_CHARS, MCP_TOOLS, 0."""
    known = {}
    for m in manifests().values():
        rel = m.get("slots", {}).get("mcp.servers")
        try:
            servers = json.loads((m["_dir"] / rel).read_text(encoding="utf-8")) if isinstance(rel, str) else {}
        except (OSError, ValueError):
            servers = {}
        for name, srv in (servers.items() if isinstance(servers, dict) else []):
            if isinstance(srv, dict):
                known[name] = srv
    default = {"schema_chars": MCP_CHARS, "tools": MCP_TOOLS, "instructions_chars": 0}
    return {n: {k: v if isinstance(v := known.get(n, {}).get(k), int) and not isinstance(v, bool) else d
                for k, d in default.items()} for n in names}


def mcp_chars(names) -> dict[str, int]:
    """{server: tool schema characters} for server names (`mcp_data`)."""
    return {n: d["schema_chars"] for n, d in mcp_data(names).items()}


FIXED_KEYS = ("base", "tools", "mcp", "skills", "other", "load")  # `runtime.request` parts counted in every request


def fixed_tokens(d: dict, server: bool = False) -> int:
    """Fixed tokens of one `runtime.request` answer; `server` — for a server model: `mcp_upfront` in place of `mcp` when
    the runtime gives it (it defers MCP tool schemas only for its own models)."""
    up = d.get("mcp_upfront") if server else None
    return sum(v for k in FIXED_KEYS if isinstance(v := (up if k == "mcp" and isinstance(up, int) else d.get(k)), int))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=("install", "uninstall", "check"))
    ap.add_argument("project")
    a = ap.parse_args()
    allm = manifests()
    runtimes = project_runtimes(a.project, allm)
    code = 0
    for n in runtimes:
        cmds = allm[n].get("slots", {}).get("runtime.install", [])
        if not cmds:
            print(f"runtime {n}: no runtime.install slot — nothing to install")
            code = code or 2
        for c in cmds:
            code = subprocess.run(["sh", "-c", fill(c, a.project, a.action)]).returncode and 1 or code
    return code


if __name__ == "__main__":
    sys.exit(main())
