#!/usr/bin/env python3
"""How to start a web client for a visual check — slot `ui.app` of the frontend direction (`core/modules.md`).

  app.py <project>   stdout — one JSON line {"start", "cwd", "url", "ready", "timeout"}; a field it cannot tell — left out;
                     cannot pick the client — {"reason": "…"} (the visual check asks for `--url` or `ui_app`)
  app.py <project> --production   the same for a production build (`done.md`, «Production build»): Nuxt — the `build`
                     script, then `node .output/server/index.mjs` with `PORT`; another client with `build` and `preview`
                     scripts — both (Vite preview port — 4173 or `preview.port` of the Vite config); otherwise {"reason"}

The client folder — a `package.json` in the root or two levels down (not `node_modules`) that depends on a web framework
or its tool (vite, next, react, vue, svelte, @angular/core, nuxt, astro, solid-js, preact, remix, react-scripts) and has a
start script — `dev`, else `start`, else `serve`. Several such folders — no `start`, the reason names them. The command —
through the folder's package manager (pnpm-lock.yaml — `pnpm run`, yarn.lock — `yarn run`, otherwise `npm run`). The port —
`--port N` / `-p N` or `PORT=N` in the script, else `port` of the `server` block of a Vite config (not `preview` or
`hmr`), else `port` of the `devServer` block of a Nuxt config, else `PORT` / `VITE_PORT` / `NUXT_PORT` / `NITRO_PORT` of the
folder's `.env*` files (only these keys are read), else the tool's default (vite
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
ENV_PORT = re.compile(r"^\s*(?:export\s+)?(?:VITE_|NUXT_|NITRO_)?PORT\s*=\s*[\"']?(\d{2,5})[\"']?\s*$", re.M)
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


def server_block(text: str, key: str = "server") -> str:
    """The top level of the `<key>: { … }` object of a config (Vite `server`/`preview`, Nuxt `devServer`), nested objects
    (`hmr`, `proxy`) blanked."""
    m = re.search(rf"\b{key}\s*:\s*\{{", text)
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
    if re.search(r"(?<![\w-])(?:nuxt|nuxi)\b", body):
        for cfg in sorted(folder.glob("nuxt.config.*")):
            try:
                m = re.search(r"\bport\s*:\s*(\d{2,5})\b", server_block(cfg.read_text(encoding="utf-8"), "devServer"))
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


def production(folder: Path, data: dict, manager: str) -> dict:
    """Start of a production build: (start, port) fields or {"reason"}."""
    scripts = data.get("scripts") if isinstance(data.get("scripts"), dict) else {}
    deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {})}
    if "build" not in scripts:
        return {"reason": "no build script — production build cannot start"}
    if "nuxt" in deps:
        p = port(folder, scripts.get("dev") or "nuxt dev") or 3000
        return {"start": f"{manager} build && PORT={p} node .output/server/index.mjs", "port": p}
    if "preview" in scripts:
        p, m = 4173, PORT_ARG.search(scripts["preview"])
        if m:
            p = int(m.group(1))
        else:
            for cfg in sorted(folder.glob("vite.config.*")):
                try:
                    found = re.search(r"\bport\s*:\s*(\d{2,5})\b", server_block(cfg.read_text(encoding="utf-8"), "preview"))
                except OSError:
                    continue
                p = int(found.group(1)) if found else p
        return {"start": f"{manager} build && {manager} preview", "port": p}
    return {"reason": "no production preview: a build script without a preview script — set ui_app in .jdi/settings.json"}


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--production"]
    if len(args) != 1:
        print("usage: app.py <project> [--production]", file=sys.stderr)
        return 2
    root = Path(args[0]).resolve()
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
    if "--production" in sys.argv[1:]:
        prod = production(folder, data, manager)
        if "reason" in prod:
            print(json.dumps(prod, ensure_ascii=False))
            return 0
        out["start"], p = prod["start"], prod["port"]
    if p:
        out["url"] = f"http://localhost:{p}"
        out["ready"] = out["url"]
    out["timeout"] = 300 if "--production" in sys.argv[1:] else 120  # a production build takes longer
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
