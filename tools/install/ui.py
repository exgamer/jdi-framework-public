#!/usr/bin/env python3
"""Installer front end: a local web page over `install.sh` — called by `install.sh --ui`.

    python3 tools/install/ui.py [--port N] [--no-open] [<project>]   — a project: opened on the page at once

A server of the standard library on 127.0.0.1 (the port busy — any free one); opens the browser at the page with the
launch token. The page (`tools/install/ui/index.html`) sets up projects: the wizard's steps as one form
(`wizard.py --describe` — the options, current values, detection), module packs (folder or git URL), the shared
statistics folder; runs `install.sh` with the flags the form shows (install, `--update`, `--doctor`, `--remove`) and
streams its output; `git pull` of the clone (a fresh framework version). Stops by itself: the page pings every
`PING` seconds — no page for `IDLE` seconds and no job running (the tab closed), or no page opened within `FIRST`
seconds — the server exits. The project list uses the local JDI registry and browser bookmarks.
Nothing of the installer is duplicated: the form maps onto `install.sh` flags (`FLAGS` — the proof
`lint-proof/ui.py` checks each is a flag of `install.sh`).

API (JSON; every `/api/` call needs header `X-JDI-Token` — the launch token; Host — 127.0.0.1 or localhost only):
  POST /api/ping                  — the page is open (keeps the server alive)
  GET  /api/framework[?fetch=1]   — clone: path, version, branch, contract; with fetch — commits behind / ahead of upstream
  GET  /api/projects              — local JDI project registry
  POST /api/framework/pull        — `git pull --ff-only` of the clone
  POST /api/describe              — {project, packs: [source]} → wizard description + fetched packs (`pack.json`)
  POST /api/run                   — {project, action: install|update|doctor|remove, settings[, dry]} → {job} (dry — {command})
  GET  /api/job?id=&from=N        — {lines, done, code}
  GET  /api/browse?path=          — subfolders (folder picker); markers of a project and of a JDI install
  POST /api/models                — {url} → models of an Ollama / OpenAI-compatible server (wizard.server_info)
  POST /api/pack/pull             — {source}: `git pull --ff-only` in a local pack folder
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

SRC = Path(__file__).resolve().parents[2]
PAGE = Path(__file__).resolve().parent / "ui" / "index.html"
sys.path.insert(0, str(SRC / "tools" / "modules"))
sys.path.insert(0, str(SRC / "tools" / "install"))
from manifest import compatible, contract, pack_info  # noqa: E402
from registry import list_projects  # noqa: E402

DEFAULT_PORT = 8765
ACTIONS = {"install": ["--yes"], "update": ["--update"], "doctor": ["--doctor", "--yes"], "remove": ["--remove"]}
# form field → install.sh flag (list fields — comma-joined; bool — flag alone)
FLAGS = {"lang": "--lang", "runtimes": "--runtime", "dirs": "--directions", "stacks": "--stack", "extras": "--extras",
         "org": "--org", "stats": "--stats-dir", "packs": "--pack", "model": "--model", "url": "--model-url",
         "hybrid": "--hybrid", "local_roles": "--local-roles", "cloud": "--cloud-model", "pick": "--pick",
         "role_models": "--role-models", "default_model": "--default-model", "ladder": "--ladder",
         "cloud_only": "--cloud", "session_model": "--session-model", "force": "--force", "drop_packs": "--drop-pack", "link": "--link", "maintainer": "--maintainer", "warn_line": "--warn-line"}
MARKERS = (".git", "go.mod", "composer.json", "package.json", "pyproject.toml", ".jdi", "pack.json")
JOBS: dict[str, dict] = {}
PING, IDLE, FIRST = 10, 180, 600  # seconds: the page's ping period; exit after IDLE without a page, FIRST before the first one
SEEN = {"last": None}  # time of the last page ping


def git(*args, cwd=SRC, timeout=60):
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()


def framework(fetch: bool) -> dict:
    code, head = git("rev-parse", "--short", "HEAD")
    _, branch = git("rev-parse", "--abbrev-ref", "HEAD")
    _, dirty = git("status", "--porcelain", "--untracked-files=no")
    out = {"clone": str(SRC), "version": head if code == 0 else None, "branch": branch if code == 0 else None,
           "dirty": bool(dirty), "contract": contract()[0]}
    if fetch and code == 0:
        f, msg = git("fetch", "-q", timeout=120)
        c, counts = git("rev-list", "--left-right", "--count", "HEAD...@{upstream}")
        if f == 0 and c == 0:
            ahead, behind = (int(x) for x in counts.split())
            out.update(ahead=ahead, behind=behind)
        else:
            out["fetch_error"] = msg or counts
    return out


def fetch_packs(project: Path, sources: list[str], tmp: str) -> tuple[dict, str | None]:
    r = subprocess.run([sys.executable, str(SRC / "tools" / "install" / "packs.py"), "fetch", str(project), tmp, *sources],
                       capture_output=True, text=True, timeout=300)
    if r.returncode:
        return {}, r.stderr.strip() or r.stdout.strip()
    return json.loads(r.stdout or "{}"), None


def describe(body: dict) -> tuple[int, dict]:
    project = Path(os.path.expanduser(str(body.get("project", "")))).resolve()
    if not project.is_dir():
        return 400, {"error": f"no folder {project}"}
    if project == Path.home():
        return 400, {"error": "the project folder cannot be the home folder"}
    with tempfile.TemporaryDirectory(prefix="jdi-ui-") as tmp:
        packs, err = fetch_packs(project, [str(s) for s in body.get("packs", []) if str(s).strip()], tmp)
        if err:
            return 400, {"error": err}
        core = contract()[0]
        info = {}
        for name, spec in packs.items():
            p = pack_info(spec["dir"])
            info[name] = {"source": spec["source"], "version": p.get("version"), "contract": p.get("contract"),
                          "modules": [{k: m.get(k) for k in ("name", "kind", "requires", "description")}
                                      for m in p.get("modules", []) if isinstance(m, dict) and m.get("name")],
                          "problem": compatible(p.get("contract"), core)}
        env = dict(os.environ, JDI_PACKS=json.dumps(packs), TERM="dumb")
        r = subprocess.run([sys.executable, str(SRC / "tools" / "install" / "wizard.py"), str(project), "--describe"],
                           capture_output=True, text=True, env=env, timeout=120, stdin=subprocess.DEVNULL)
    if r.returncode:
        return 400, {"error": (r.stderr or r.stdout).strip()}
    data = json.loads(r.stdout)
    data["packs"] = info
    return 200, data


def run_args(action: str, settings: dict) -> list[str]:
    """install.sh arguments of an action and the form values (`FLAGS`); unknown fields — ignored."""
    args = list(ACTIONS[action])
    if action in ("doctor", "remove"):
        return args
    for field, flag in FLAGS.items():
        v = settings.get(field)
        if v is None or v is False:
            continue
        if field == "force" and action != "update":
            continue
        if v is True:
            args.append(flag)
        elif field in ("packs", "drop_packs"):
            args += [x for s in v if str(s).strip() for x in (flag, str(s))]
        elif isinstance(v, list):
            args += [flag, ",".join(str(x) for x in v)]
        else:
            args += [flag, str(v)]
    return args


def start(body: dict) -> tuple[int, dict]:
    action = body.get("action")
    if action not in ACTIONS:
        return 400, {"error": f"action: one of {', '.join(ACTIONS)}"}
    project = Path(os.path.expanduser(str(body.get("project", "")))).resolve()
    if not project.is_dir() or project == Path.home():
        return 400, {"error": f"no project folder {project}"}
    cmd = ["bash", str(SRC / "install.sh"), *run_args(action, body.get("settings") or {}), str(project)]
    if body.get("dry"):  # the command preview: built here, the page does not repeat the mapping
        return 200, {"command": cmd[1:]}
    job = secrets.token_hex(6)
    JOBS[job] = {"lines": [f"$ {' '.join(cmd[1:])}"], "done": False, "code": None}

    def work():
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                             env=dict(os.environ, TERM="dumb"), cwd=SRC)
        for line in p.stdout:
            JOBS[job]["lines"].append(line.rstrip("\n"))
        JOBS[job].update(done=True, code=p.wait())
    threading.Thread(target=work, daemon=True).start()
    return 200, {"job": job, "command": cmd[1:]}


def browse(path: str) -> tuple[int, dict]:
    p = Path(os.path.expanduser(path or "~")).resolve()
    if not p.is_dir():
        return 400, {"error": f"no folder {p}"}
    try:
        dirs = sorted((d for d in p.iterdir() if d.is_dir() and not d.name.startswith(".")), key=lambda d: d.name.lower())
    except OSError as e:
        return 400, {"error": str(e)}
    mark = lambda d: [m for m in MARKERS if (d / m).exists()]  # noqa: E731
    return 200, {"path": str(p), "parent": str(p.parent) if p.parent != p else None, "markers": mark(p),
                 "dirs": [{"name": d.name, "markers": mark(d)} for d in dirs[:500]]}


def server_models(body: dict) -> tuple[int, dict]:
    import wizard
    try:
        kind, url, found = wizard.server_info(str(body.get("url", "")))
    except (OSError, ValueError) as e:
        return 400, {"error": f"server not reachable: {e}"}
    return 200, {"kind": kind, "url": url, "models": found}


def pack_pull(body: dict) -> tuple[int, dict]:
    folder = Path(os.path.expanduser(str(body.get("source", "")))).resolve()
    if not (folder / ".git").exists():
        return 400, {"error": f"{folder}: not a local git folder (a git URL source is fetched fresh on every run)"}
    code, out = git("pull", "--ff-only", cwd=folder, timeout=120)
    return (200 if code == 0 else 400), {"output": out, "code": code}


class Handler(BaseHTTPRequestHandler):
    token = ""
    port = 0

    def log_message(self, *_):  # quiet: the page shows what matters
        pass

    def reply(self, code: int, data, kind="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self) -> bool:
        host = self.headers.get("Host", "")
        if host not in (f"127.0.0.1:{self.port}", f"localhost:{self.port}"):  # DNS rebinding
            self.reply(403, {"error": "host"})
            return False
        if self.path.startswith("/api/") and not secrets.compare_digest(self.headers.get("X-JDI-Token", ""), self.token):
            self.reply(403, {"error": "token — open the address install.sh --ui printed"})
            return False
        return True

    def body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def do_GET(self):
        if not self.allowed():
            return
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path in ("/", "/index.html"):
            return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if url.path == "/api/framework":
            return self.reply(200, framework(q.get("fetch") == "1"))
        if url.path == "/api/projects":
            try:
                return self.reply(200, list_projects())
            except (OSError, ValueError) as exc:
                return self.reply(500, {"error": str(exc)})
        if url.path == "/api/job":
            j = JOBS.get(q.get("id", ""))
            if not j:
                return self.reply(404, {"error": "no such job"})
            start_at = int(q.get("from", 0) or 0)
            return self.reply(200, {"lines": j["lines"][start_at:], "done": j["done"], "code": j["code"]})
        if url.path == "/api/browse":
            return self.reply(*browse(q.get("path", "")))
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        if not self.allowed():
            return
        routes = {"/api/ping": lambda _: (SEEN.update(last=time.monotonic()), (200, {"ok": True}))[1],
                  "/api/describe": describe, "/api/run": start, "/api/models": server_models, "/api/pack/pull": pack_pull,
                  "/api/framework/pull": lambda _: ((lambda c, o: (200 if c == 0 else 400, {"output": o, "code": c}))
                                                    (*git("pull", "--ff-only", timeout=120)))}
        fn = routes.get(urlparse(self.path).path)
        if not fn:
            return self.reply(404, {"error": "not found"})
        try:
            self.reply(*fn(self.body()))
        except Exception as e:  # noqa: BLE001 — the page shows the error instead of a dropped connection
            self.reply(500, {"error": f"{type(e).__name__}: {e}"})


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--no-open", action="store_true", help="do not open the browser")
    ap.add_argument("project", nargs="?", help="a project folder to open at once")
    a = ap.parse_args(argv)
    if not shutil.which("git"):
        print("ui: git is required", file=sys.stderr)
        return 2
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    except OSError:
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Handler.token, Handler.port = secrets.token_urlsafe(18), srv.server_address[1]
    url = f"http://127.0.0.1:{Handler.port}/?t={Handler.token}"
    if a.project:
        url += "&project=" + quote(str(Path(a.project).expanduser().resolve()))
    print(f"JDI installer: {url}\n(Ctrl+C — stop)", flush=True)
    if not a.no_open:
        webbrowser.open(url)
    threading.Thread(target=watch, args=(srv,), daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def watch(srv, now=time.monotonic):
    """Stop the server when the page is gone: no ping for IDLE (FIRST before the first one) and no job running."""
    start = now()
    while True:
        time.sleep(2)
        busy = any(not j["done"] for j in JOBS.values())
        last = SEEN["last"]
        gone = (now() - last > IDLE) if last is not None else (now() - start > FIRST)
        if gone and not busy:
            print("JDI installer: the page is closed — stopped", flush=True)
            srv.shutdown()
            return


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
