#!/usr/bin/env python3
"""Test coverage of a JS/TS repository in Docker — slot `test.coverage.docker` of the frontend module (`/jdi-audit`,
phase `coverage --docker`: only a repository whose code the user let run in a container).

  coverage.py <repository> [--image IMAGE] [--host-deps]
      Projects — the repository root and its subfolders (depth 2, not under `node_modules/`, `.git/`, symlinked
      folders) with `package.json` naming `vitest` or `jest` in its dependencies; per project:
      1. dependencies — in the project's workspace folder (the nearest folder up to the repository root with a lock
         file — a monorepo installs once at its root), by its package manager (pnpm-lock.yaml — pnpm, yarn.lock — yarn,
         else npm; `tools/deps/slot.py` `js_manager`): `npm ci` (no lock — `npm install`), `pnpm install
         --frozen-lockfile`, `yarn install --frozen-lockfile` (yarn classic), always `--ignore-scripts` (no repository
         code runs), pnpm and yarn through `corepack` (an image without it, node 25+ — by `npx`); in the container with network, the repository mounted (`node_modules/` — written into the clone,
         as PHP `vendor/`), the package cache — the user cache folder (`$XDG_CACHE_HOME` or `~/.cache`, `jdi/node`), the
         host's `~/.npmrc` mounted read-only when present (private registries; never printed); `--host-deps` — by the
         host's package manager instead (only on the user's «yes» for this repository);
      2. the tests with coverage in the container (the runner — the project's `node_modules/.bin`, else the workspace
         root's): no network, the repository mounted read-only and copied to
         `/tmp/app` inside (a runner writes its caches), the summary into a temporary folder: vitest — `vitest run
         --coverage.enabled --coverage.reporter=json-summary` (its coverage provider — `@vitest/coverage-v8` or
         `-istanbul` in the dependencies, none — «not measured» with the reason), jest — `jest --ci --coverage
         --coverageReporters=json-summary`.
      Containers — `--init` (a SIGTERM to the client — a caller's timeout — stops the container too), at most `DF_CPUS`
      CPUs (default a quarter of the cores); on Linux as the calling user. Image — `node:<engines.node major>-alpine`
      (`package.json` `engines.node`, else `.nvmrc`, else 22); `--image` — another with node and corepack.
      The last stdout line — the total over the projects, statements-weighted (`coverage-summary.json` `total`):
      «NN.N%», with «; tests failed in: …» when a run failed but wrote its summary, «; not measured: …».
      Exit: 0 — measured; 2 — no project with vitest or jest; 3 — no project measured (stderr — the step and the cause).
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
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "deps"))
from slot import js_manager  # noqa: E402 — the one picker of the JS package manager

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "machine"))
import containers  # noqa: E402 — the run label: one source with the cleanup

SKIP = {"node_modules", ".git"}
RUNNERS = ("vitest", "jest")
PROVIDERS = ("@vitest/coverage-v8", "@vitest/coverage-istanbul")
DEFAULT_NODE = "22"
LOCKS = ("pnpm-lock.yaml", "yarn.lock", "package-lock.json")
# pnpm and yarn through corepack; an image without it (node 25+) — the package manager by npx (the install has network)
INSTALL = {"npm": "npm ci --ignore-scripts --no-audit --no-fund",
           "npm-nolock": "npm install --ignore-scripts --no-audit --no-fund",
           "pnpm": "if command -v corepack >/dev/null; then corepack pnpm {a}; else npx --yes pnpm {a}; fi",
           "yarn": "if command -v corepack >/dev/null; then corepack yarn {a}; else npx --yes yarn {a}; fi"}
ARGS = "install --frozen-lockfile --ignore-scripts"


def cache_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "jdi" / "node"


def cpus() -> str:
    return os.environ.get("DF_CPUS") or str(max(1, (os.cpu_count() or 4) // 4))


def deps(d: Path) -> dict:
    try:
        pkg = json.loads((d / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})} if isinstance(pkg, dict) else {}


def runner(d: Path) -> str | None:
    have = deps(d)
    return next((r for r in RUNNERS if r in have), None)


def projects(root: Path) -> list[Path]:
    found = []
    for d in [root, *root.glob("*"), *root.glob("*/*")]:
        if d.is_dir() and not d.is_symlink() and d.resolve().is_relative_to(root) \
                and not SKIP & set(d.relative_to(root).parts) and (d / "package.json").is_file() and runner(d):
            found.append(d)
    return found


def node_image(d: Path, root: Path) -> str:
    """`node:<major>-alpine` by `engines.node` of the project, else `.nvmrc` (project, then root), else DEFAULT_NODE."""
    try:
        eng = str((json.loads((d / "package.json").read_text(encoding="utf-8")).get("engines") or {}).get("node") or "")
    except (OSError, ValueError, AttributeError):
        eng = ""
    for src in (eng, *((p / ".nvmrc").read_text(encoding="utf-8") for p in (d, root) if (p / ".nvmrc").is_file())):
        m = re.search(r"(\d{2,})", src)
        if m:
            return f"node:{m.group(1)}-alpine"
    return f"node:{DEFAULT_NODE}-alpine"


def docker(image: str, mounts: dict[Path, str], workdir: str, script: str, extra: tuple = ()) -> subprocess.CompletedProcess:
    args = ["docker", "run", "--rm", *containers.run_labels("js-tools"), "--init", "--cpus", cpus(), "--entrypoint", "", *extra, "-w", workdir,
            "-e", "npm_config_cache=/cache/npm", "-e", "COREPACK_HOME=/cache/corepack", "-e", "YARN_CACHE_FOLDER=/cache/yarn",
            "-e", "COREPACK_ENABLE_DOWNLOAD_PROMPT=0", "-e", "CI=1"]
    if sys.platform.startswith("linux"):
        args += ["--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
    for host, inside in mounts.items():
        args += ["-v", f"{host}:{inside}"]
    return subprocess.run([*args, image, "sh", "-c", script], capture_output=True, text=True, check=False)


def workspace(app: Path, root: Path) -> Path:
    """The folder that installs the project: the nearest folder from the project up to the repository root with a lock
    file (a monorepo's workspace root), else the project."""
    for d in [app, *app.parents]:
        if any((d / x).is_file() for x in LOCKS):
            return d
        if d == root:
            break
    return app


def install_cmd(d: Path) -> str:
    m = js_manager(d)
    return INSTALL["npm-nolock" if m == "npm" and not (d / "package-lock.json").is_file() else m].format(a=ARGS)


def manager_cmd(d: Path) -> list[str]:
    """The host form of the install (`--host-deps`): corepack when present, else the package manager itself."""
    m = js_manager(d)
    if m == "npm":
        return shlex.split(install_cmd(d))
    return (["corepack", m] if shutil.which("corepack") else [m]) + shlex.split(ARGS)


def failed(step: str, p: subprocess.CompletedProcess) -> None:
    lines = [x.strip() for x in (p.stderr + p.stdout).splitlines() if x.strip()]
    cause = next((x for x in reversed(lines) if any(w in x.lower() for w in ("err", "failed", "not found", "cannot"))),
                 lines[-1] if lines else "")
    print("\n".join(lines[-15:]), file=sys.stderr)
    print(f"{step}: exit {p.returncode}: {cause[:300]}", file=sys.stderr)  # last: a caller's «not run» reads the last line


def install(root: Path, app: Path, img: str, host: bool, cache: Path) -> subprocess.CompletedProcess:
    """Dependencies of the project's workspace folder (`workspace`)."""
    app = workspace(app, root)
    cmd = install_cmd(app)
    if host:  # the host's registry credentials reach private packages
        return subprocess.run(manager_cmd(app), cwd=app, capture_output=True, text=True, check=False)
    cache.mkdir(parents=True, exist_ok=True)
    mounts = {root: "/repo", cache: "/cache"}
    rc = Path.home() / ".npmrc"
    extra: tuple = ()
    if rc.is_file():
        mounts[rc] = "/cfg/.npmrc:ro"
        extra = ("-e", "NPM_CONFIG_USERCONFIG=/cfg/.npmrc")
    return docker(img, mounts, "/repo/" + app.relative_to(root).as_posix(), cmd, extra)


def runner_bin(app: Path, root: Path, kind: str) -> str | None:
    """The runner's binary from the project folder: its own `node_modules/.bin`, else the workspace root's (hoisted)."""
    for d in dict.fromkeys([app, workspace(app, root)]):
        if (d / "node_modules" / ".bin" / kind).exists():
            return Path(os.path.relpath(d / "node_modules" / ".bin" / kind, app)).as_posix()
    return None


def test_cmd(binary: str, kind: str) -> str:
    if kind == "vitest":
        return f"{binary} run --coverage.enabled --coverage.reporter=json-summary --coverage.reportsDirectory=/out/cov"
    return f"{binary} --ci --coverage --coverageReporters=json-summary --coverageDirectory=/out/cov"


def summary(path: Path) -> tuple[int, int] | None:
    try:
        t = json.loads(path.read_text(encoding="utf-8"))["total"]["statements"]
        return int(t["total"]), int(t["covered"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


installed: dict[Path, subprocess.CompletedProcess] = {}  # workspace folder → its install


def measure(root: Path, app: Path, img: str | None, host: bool, cache: Path) -> tuple[tuple[int, int] | None, bool, str]:
    """((statements, covered) | None, tests failed, why not measured)."""
    kind = runner(app)
    if kind == "vitest" and not any(p in deps(d) for d in (app, workspace(app, root)) for p in PROVIDERS):  # a monorepo keeps it at the root
        return None, False, "vitest without a coverage provider (@vitest/coverage-v8) in the dependencies"
    img = img or node_image(app, root)
    ws = workspace(app, root)
    if ws not in installed:  # a monorepo installs once for all its projects
        p = install(root, app, img, host, cache)
        installed[ws] = p
    p = installed[ws]
    if p.returncode:
        failed(f"{app.name}: {js_manager(ws)} install", p)
        private = any(w in p.stderr + p.stdout for w in ("E401", "E403", "401 Unauthorized", "authentication token"))
        return None, False, "dependencies not installed" + (" — private registry: --host-deps or ~/.npmrc" if private else "")
    binary = runner_bin(app, root, kind)
    if binary is None:
        return None, False, f"no node_modules/.bin/{kind} after the install"
    with tempfile.TemporaryDirectory(prefix="jdi-cov-") as tmp:
        work = shlex.quote("/tmp/app/" + app.relative_to(root).as_posix())  # a folder name is the repository's
        run = f"mkdir -p /tmp/app && cp -a /src/. /tmp/app/ && cd {work} && {test_cmd(shlex.quote(binary), kind)}"
        p = docker(img, {root: "/src:ro", Path(tmp): "/out"}, "/tmp", run, ("--network", "none"))
        got = summary(Path(tmp) / "cov" / "coverage-summary.json")
    if got is None:
        failed(f"{app.name}: {kind}", p)
        return None, bool(p.returncode), f"{kind} wrote no coverage summary"
    return got, bool(p.returncode), ""


def main() -> int:
    ap = argparse.ArgumentParser(description="Test coverage of a JS/TS repository in Docker.")
    ap.add_argument("dir")
    ap.add_argument("--image", help="an image with node and corepack instead of node:<major>-alpine")
    ap.add_argument("--host-deps", action="store_true", help="dependencies by the host's package manager (its registry "
                    "credentials reach private packages) — only on the user's «yes» for this repository")
    a = ap.parse_args()
    root = Path(a.dir).resolve()
    apps = projects(root)
    if not apps:
        print(f"no JS project with vitest or jest in {root}", file=sys.stderr)
        return 2
    cache = cache_dir()
    total = covered = 0
    red, missed = [], []
    for app in apps:
        name = str(app.relative_to(root)) if app != root else "."
        print(f"coverage: {name} — install, then {runner(app)}", file=sys.stderr, flush=True)
        got, bad, why = measure(root, app, a.image, a.host_deps, cache)
        if got is None:
            missed.append(f"{name}: {why}")
            continue
        total, covered = total + got[0], covered + got[1]
        red += [name] if bad else []
    if not total and not covered and missed:
        print("not measured: " + "; ".join(missed), file=sys.stderr)
        return 3
    line = f"{100.0 * covered / total if total else 0.0:.1f}%"
    line += f"; tests failed in: {', '.join(red)}" if red else ""
    line += f"; not measured: {'; '.join(missed)}" if missed else ""
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
