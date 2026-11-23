#!/usr/bin/env python3
"""How to start a web client for a visual check — slot `ui.app` of the frontend direction (`core/modules.md`).

  app.py <project>   stdout — one JSON line {"start", "cwd", "url", "ready", "timeout"}; a field it cannot tell — left out;
                     cannot pick the client — {"reason": "…"} (the visual check asks for `--url` or `ui_app`)

The client folder — a `package.json` in the root or two levels down (not `node_modules`) that depends on a web framework
or its tool (vite, next, react, vue, svelte, @angular/core, nuxt, astro, solid-js, preact, remix, react-scripts) and has a
start script — `dev`, else `start`, else `serve`. Several such folders — no `start`, the reason names them. The command —
through the folder's package manager (pnpm-lock.yaml — `pnpm run`, yarn.lock — `yarn run`, otherwise `npm run`). The port —
`--port N` / `-p N` or `PORT=N` in the script, else `port` of the `server` block of a Vite config (not `preview` or
`hmr`), else `PORT` / `VITE_PORT` of the folder's `.env*` files (only these keys are read), else the tool's default (vite
5173, next/nuxt/react-scripts/remix 3000, ng 4200, astro 4321); unknown — no `url`. `.jdi/settings.json` `ui_app`
overrides the result (read by the check itself, not here). Exit 0 always.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SCRIPTS = ("dev", "start", "serve")
SKIP = {"node_modules", ".git", "dist", "build", ".jdi", ".next", "vendor"}
MARKERS = {"vite", "next", "react", "react-dom", "vue", "svelte", "@sveltejs/kit", "@angular/core", "nuxt", "astro",
           "solid-js", "preact", "@remix-run/react", "react-scripts"}
PORT_ARG = re.compile(r"(?:--port[=\s]+|(?<![\w-])-p\s+|(?<![\w-])PORT=)(\d{2,5})\b")
ENV_PORT = re.compile(r"^\s*(?:export\s+)?(?:VITE_)?PORT\s*=\s*[\"']?(\d{2,5})[\"']?\s*$", re.M)
DEFAULTS = (  # a tool in the script → its dev server port
    (re.compile(r"(?<![\w-])(?:next|nuxt|nuxi|react-scripts|remix)\b"), 3000),
    (re.compile(r"(?<![\w-])ng\s+serve\b"), 4200),
    (re.compile(r"(?<![\w-])astro\b"), 4321),
    (re.compile(r"(?<![\w-])vite\b"), 5173),
)


def candidates(root: Path) -> list[tuple[Path, dict, str]]:
    """Folders with a web client package.json and a start script: (folder, package, script)."""
    found = [root / "package.json"]
    for depth in ("*/package.json", "*/*/package.json"):
        found += sorted(p for p in root.glob(depth) if not SKIP & set(p.relative_to(root).parts))
    out = []
    for pkg in found:
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {})}
        scripts = data.get("scripts") if isinstance(data.get("scripts"), dict) else {}
        script = next((s for s in SCRIPTS if isinstance(scripts.get(s), str)), None)
        if script and MARKERS & set(deps):
            out.append((pkg.parent, data, script))
    return out


def server_block(text: str) -> str:
    """The top level of the `server: { … }` object of a Vite config, nested objects (`hmr`, `proxy`) blanked."""
    m = re.search(r"\bserver\s*:\s*\{", text)
    if not m:
        return ""
    depth, out = 1, []
    for ch in text[m.end():]:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        out.append(ch if depth == 1 else " ")
    return "".join(out)


def port(folder: Path, body: str) -> int | None:
    m = PORT_ARG.search(body)
    if m:
        return int(m.group(1))
    if re.search(r"(?<![\w-])vite\b", body):
        for cfg in sorted(folder.glob("vite.config.*")):
            try:
                m = re.search(r"\bport\s*:\s*(\d{2,5})\b", server_block(cfg.read_text(encoding="utf-8")))
            except OSError:
                continue
            if m:
                return int(m.group(1))
    for env in sorted(folder.glob(".env*")):
        try:
            m = ENV_PORT.search(env.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if m:
            return int(m.group(1))
    for tool, p in DEFAULTS:
        if tool.search(body):
            return p
    return None


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: app.py <project>", file=sys.stderr)
        return 2
    root = Path(sys.argv[1]).resolve()
    hits = candidates(root)
    if len(hits) > 1:
        names = ", ".join(f.relative_to(root).as_posix() or "." for f, _, _ in hits)
        print(json.dumps({"reason": f"several web clients: {names} — set ui_app (cwd, start, url) in .jdi/settings.json"},
                         ensure_ascii=False))
        return 0
    if not hits:
        print("{}")
        return 0
    folder, data, script = hits[0]
    manager = "pnpm run" if (folder / "pnpm-lock.yaml").is_file() else "yarn run" if (folder / "yarn.lock").is_file() else "npm run"
    out = {"start": f"{manager} {script}", "cwd": folder.relative_to(root).as_posix() or "."}
    p = port(folder, data["scripts"][script])
    if p:
        out["url"] = f"http://localhost:{p}"
        out["ready"] = out["url"]
    out["timeout"] = 120
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
